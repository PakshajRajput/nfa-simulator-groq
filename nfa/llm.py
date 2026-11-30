"""Groq-powered natural-language NFA generation with example verification."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from typing import Any

from dotenv import load_dotenv

from .core import NFA, AutomatonError
from .regex import regex_to_nfa
from .convert import is_deterministic, language_sample
from .compact import compact_nfa
from itertools import product

load_dotenv()

MAX_ATTEMPTS = 3
NFA_REQUEST = (
    "The automaton is correct but fully deterministic: no state has two destinations on the same "
    "symbol and there are no epsilon-transitions, so it is really a DFA. The user wants a genuine "
    "NFA. Redesign it for the SAME language using nondeterministic branching and/or "
    "epsilon-transitions with fewer states, and keep all examples valid. For example, 'ends with 01' "
    "needs only 3 states: q0 loops on 0 and 1 and also goes to q1 on 0; q1 goes to q2 on 1."
)
TOOL_NAME = "submit_nfa"
SYSTEM_PROMPT = """You construct NFAs/epsilon-NFAs for formal-language descriptions.
Return the requested tool input exactly in the schema.
The automaton format is states (array of names), alphabet (array of one-character symbols),
transitions (object: source -> symbol -> array of destination states), start_state, accept_states.
Use the literal "ε" for epsilon transitions; epsilon is not part of alphabet.
Teaching principles to follow:
1. Start with the smallest possible accepted string.
2. Introduce nondeterministic guesses where useful (e.g. for substrings, state p0 loops on all symbols and additionally branches on 'a' guessing the substring starts).
3. Use self-loops for arbitrary prefix or suffix absorption; do not create duplicate states.
4. Missing transitions are completely valid in an NFA (do NOT add dead states).
Prefer a compact NFA that uses nondeterministic branching (several destinations for one
state and symbol) and epsilon-transitions where natural, rather than a fully deterministic
DFA. Use as few states as possible. If the language is inherently deterministic (for example
parity counting), a deterministic machine is acceptable.
Treat 'X followed later by Y' as non-overlapping occurrences (Y starts after X has ended).
Use one start state. Include 4 to 6 accepted_examples and 4 to 6 rejected_examples,
all strings over the declared alphabet, and a one-line explanation.
Accepted examples must be accepted by your automaton; rejected examples must be rejected.
If you receive validation errors or failing strings, fix the automaton and examples rather
than repeating the same answer. The Python verifier is authoritative for the supplied examples.
For parity/counting languages (e.g. 'even 0s and even 1s', 'divisible by 3'), model each remainder/parity combination as a state (e.g. 4 states for (even/odd 0s, even/odd 1s)).
For 'starts and ends with X' (e.g. 'starts and ends with 1'), remember that the single-symbol string '1' starts AND ends with '1'.
If possible, also provide a regular-expression field describing the same language; it will be checked independently against your NFA for all strings up to length 6.
"""


@dataclass
class GenerationResult:
    """Generated NFA and transparent verification history."""

    nfa: NFA
    explanation: str
    accepted_examples: list[str]
    rejected_examples: list[str]
    attempt_log: list[dict[str, Any]] = field(default_factory=list)
    verification_passed: bool = True
    regex_verification_status: str = "not_run"
    regex: str | None = None
    audit_warnings: list[str] = field(default_factory=list)
    smallest_accepted_string: str = ""
    intuition: str = ""
    state_roles: dict[str, str] = field(default_factory=dict)
    nondeterminism_explanation: str = ""


class GenerationError(RuntimeError):
    """Raised after the generation/verification retry budget is exhausted."""

    def __init__(self, message: str, attempt_log: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.attempt_log = attempt_log or []


TOOL_SCHEMA: dict[str, Any] = {
    "name": TOOL_NAME,
    "description": "Submit an NFA and examples to verify against the language description.",
    "parameters": {
        "type": "object",
        "properties": {
            "states": {"type": "array", "items": {"type": "string"}},
            "alphabet": {"type": "array", "items": {"type": "string"}},
            "transitions": {
                "type": "object",
                "additionalProperties": {
                    "type": "object",
                    "additionalProperties": {
                        "type": "array", "items": {"type": "string"}
                    },
                },
            },
            "start_state": {"type": "string"},
            "accept_states": {"type": "array", "items": {"type": "string"}},
            "accepted_examples": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Representative strings that must be accepted by the automaton.",
            },
            "rejected_examples": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Representative strings that must be rejected by the automaton.",
            },
            "explanation": {"type": "string"},
            "regex": {"type": "string", "description": "Optional regular expression for the same language, using |, *, +, ?, parentheses, and concatenation."},
            "smallest_accepted_string": {"type": "string", "description": "Smallest accepted string in the language."},
            "intuition": {"type": "string", "description": "Core construction strategy and intuition."},
            "state_roles": {"type": "object", "additionalProperties": {"type": "string"}, "description": "State-by-state roles."},
            "nondeterminism_explanation": {"type": "string", "description": "Explanation of nondeterministic branching points."},
        },
        "required": [
            "states", "alphabet", "transitions", "start_state", "accept_states",
            "accepted_examples", "rejected_examples", "explanation",
        ],
        "additionalProperties": False,
    },
}


def _api_key() -> str | None:
    """Read the Groq API key from the backend environment."""
    return os.getenv("GROQ_API_KEY")


def _make_client() -> Any:
    key = _api_key()
    if not key:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Set it in the backend environment; "
            "the rest of the simulator works without it."
        )
    try:
        from groq import Groq
    except ImportError as exc:
        raise RuntimeError("Groq SDK is not installed. Run: python -m pip install groq") from exc
    return Groq(api_key=key)


def _extract_tool_input(response: Any, tool_name: str = TOOL_NAME) -> tuple[dict[str, Any], Any, Any]:
    """Extract the submit_nfa function arguments from a Groq chat completion."""
    choices = getattr(response, "choices", None)
    if choices is None and isinstance(response, dict):
        choices = response.get("choices", [])
    if not choices:
        raise ValueError("Groq response contained no choices.")
    message = getattr(choices[0], "message", None)
    if message is None and isinstance(choices[0], dict):
        message = choices[0].get("message", {})
    calls = getattr(message, "tool_calls", None)
    if calls is None and isinstance(message, dict):
        calls = message.get("tool_calls", [])
    for call in calls or []:
        fn = getattr(call, "function", None)
        if fn is None and isinstance(call, dict):
            fn = call.get("function", {})
        name = getattr(fn, "name", None) if not isinstance(fn, dict) else fn.get("name")
        args = getattr(fn, "arguments", None) if not isinstance(fn, dict) else fn.get("arguments")
        if name == tool_name and args is not None:
            return (json.loads(args) if isinstance(args, str) else args), message, call
    raise ValueError("Groq response did not contain the required submit_nfa tool call.")


def _validate_examples(nfa: NFA, data: dict[str, Any]) -> tuple[list[str], list[dict[str, Any]]]:
    errors: list[str] = []
    checks: list[dict[str, Any]] = []
    for key, expected in (("accepted_examples", True), ("rejected_examples", False)):
        examples = data.get(key)
        if not isinstance(examples, list) or not 4 <= len(examples) <= 6:
            errors.append(f"{key} must contain 4 to 6 strings.")
            continue
        if len(set(examples)) != len(examples):
            errors.append(f"{key} contains duplicate strings.")
        for word in examples:
            if not isinstance(word, str):
                errors.append(f"{key} contains a non-string example: {word!r}.")
                checks.append({"example": repr(word), "expected": expected, "actual": "invalid", "passed": False})
                continue
            try:
                actual = nfa.simulate(word, include_path=False).accepted
            except Exception as exc:
                errors.append(f"{key} example {word!r} could not be simulated: {exc}")
                checks.append({"example": word, "expected": expected, "actual": str(exc), "passed": False})
                continue
            passed = actual == expected
            checks.append({"example": word, "expected": expected, "actual": actual, "passed": passed})
            if not passed:
                label = "accepted" if expected else "rejected"
                actual_label = "accepted" if actual else "rejected"
                errors.append(
                    f"Example {word!r} was listed in {key} (expected {label}) "
                    f"but the NFA {actual_label} it."
                )
    overlap = set(data.get("accepted_examples", [])) & set(data.get("rejected_examples", []))
    if overlap:
        errors.append(f"Examples appear in both lists: {sorted(overlap)!r}.")
    return errors, checks



def _verify_regex_equivalence(nfa: NFA, pattern: str, max_length: int = 6) -> tuple[list[str], str]:
    """Compare a generated NFA with an independently compiled regex on bounded strings."""
    try:
        regex_nfa = regex_to_nfa(pattern)
    except Exception as exc:
        return [f"The supplied regex {pattern!r} could not be compiled: {exc}"], "failed"
    alphabet = sorted(nfa.alphabet | regex_nfa.alphabet)
    # A skipped exhaustive check is a warning, not evidence that the automaton is wrong.
    if len(alphabet) > 5:
        return [], f"skipped: combined alphabet has {len(alphabet)} symbols; exhaustive checking supports at most 5"
    errors: list[str] = []
    for length in range(max_length + 1):
        for chars in product(alphabet, repeat=length):
            word = "".join(chars)
            try:
                nfa_accepts = nfa.simulate(word, include_path=False).accepted
                regex_accepts = regex_nfa.simulate(word, include_path=False).accepted
            except Exception as exc:
                errors.append(f"Regex equivalence check failed on {word!r}: {exc}")
                return errors, "failed"
            if nfa_accepts != regex_accepts:
                errors.append(
                    f"Regex/NFA mismatch on {word!r}: NFA={'accepts' if nfa_accepts else 'rejects'}, "
                    f"regex={'accepts' if regex_accepts else 'rejects'} (checked all strings up to length {max_length})."
                )
                # Return a few counterexamples rather than flooding the retry prompt.
                if len(errors) >= 8:
                    return errors, "failed"
    return errors, f"passed: all strings over the combined alphabet up to length {max_length}"


def generate_nfa(description: str, client: Any = None) -> GenerationResult:
    """Generate and verify an NFA with Groq; accepts an injectable Groq-compatible client."""
    if not isinstance(description, str) or not description.strip():
        raise ValueError("Please describe the language you want the NFA to recognize.")
    client = client or _make_client()
    attempt_log: list[dict[str, Any]] = []
    messages: list[dict[str, Any]] = [{
        "role": "user",
        "content": f"Construct an NFA for this language description:\n{description.strip()}",
    }]
    last_errors: list[str] = []
    final_regex_status = "not_run"
    fallback: GenerationResult | None = None
    asked_nondet = False

    for attempt in range(1, MAX_ATTEMPTS + 1):
        regex_status = "not_run"
        try:
            response = client.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
                max_tokens=3500,
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, *messages],
                tools=[{"type": "function", "function": TOOL_SCHEMA}],
                tool_choice={"type": "function", "function": {"name": TOOL_NAME}},
            )
            data, response_content, tool_call = _extract_tool_input(response)
            try:
                nfa_data = {
                    "states": data["states"],
                    "alphabet": data["alphabet"],
                    "transitions": data["transitions"],
                    "start_state": data["start_state"],
                    "accept_states": data["accept_states"],
                }
                nfa = NFA.from_dict(nfa_data)
                # Explicitly call validate as requested, even though the constructor validates.
                nfa.validate()
                errors, example_checks = _validate_examples(nfa, data)
                regex_pattern = data.get("regex")
                regex_status = "not_run: model did not provide a regex"
                if isinstance(regex_pattern, str) and regex_pattern.strip():
                    regex_errors, regex_status = _verify_regex_equivalence(nfa, regex_pattern)
                    errors.extend(regex_errors)
                final_regex_status = regex_status
            except Exception as exc:
                nfa = None
                example_checks = []
                errors = [f"Automaton validation failed: {type(exc).__name__}: {exc}"]

            attempt_log.append({
                "attempt": attempt,
                "status": "passed" if not errors else "failed",
                "errors": errors.copy(),
                "accepted_examples": data.get("accepted_examples", []),
                "rejected_examples": data.get("rejected_examples", []),
                "example_checks": example_checks,
                "regex_verification": regex_status,
            })
            if not errors and nfa is not None and is_deterministic(nfa) and not asked_nondet:
                # Correct but a DFA: keep it as a fallback and ask once for a genuine NFA.
                asked_nondet = True
                fallback = GenerationResult(
                    nfa=nfa,
                    explanation=str(data.get("explanation", "")).strip(),
                    accepted_examples=list(data["accepted_examples"]),
                    rejected_examples=list(data["rejected_examples"]),
                    attempt_log=attempt_log,
                    verification_passed=True,
                    regex_verification_status=final_regex_status,
                )
                errors = [NFA_REQUEST]
                attempt_log[-1]["status"] = "retry: deterministic (DFA-style)"
                attempt_log[-1]["errors"] = errors.copy()
            if not errors and nfa is not None:
                return GenerationResult(
                    nfa=nfa,
                    explanation=str(data.get("explanation", "")).strip(),
                    accepted_examples=list(data["accepted_examples"]),
                    rejected_examples=list(data["rejected_examples"]),
                    attempt_log=attempt_log,
                    verification_passed=True,
                    regex_verification_status=final_regex_status,
                )

            last_errors = errors
            # Use the actual tool-call protocol: assistant announces the call, then a
            # tool message with the matching tool_call_id returns verifier feedback.
            tool_id = getattr(tool_call, "id", None)
            if tool_id is None and isinstance(tool_call, dict):
                tool_id = tool_call.get("id")
            function = getattr(tool_call, "function", None)
            function_name = getattr(function, "name", None) if function is not None else None
            function_args = getattr(function, "arguments", None) if function is not None else None
            if isinstance(tool_call, dict):
                function = tool_call.get("function", {})
                function_name = function.get("name", TOOL_NAME)
                function_args = function.get("arguments", json.dumps(data, ensure_ascii=False))
            tool_id = tool_id or f"submit_nfa_attempt_{attempt}"
            function_args = function_args or json.dumps(data, ensure_ascii=False)
            messages.append({
                "role": "assistant",
                "content": None,
                "tool_calls": [{"id": tool_id, "type": "function", "function": {
                    "name": function_name or TOOL_NAME, "arguments": function_args
                }}],
            })
            messages.append({
                "role": "tool",
                "tool_call_id": tool_id,
                "content": "Verification failed. Exact verifier feedback:\n- " + "\n- ".join(errors),
            })
            messages.append({
                "role": "user",
                "content": "Correct the NFA and examples using the verifier feedback, then return a corrected submit_nfa tool call.",
            })
        except Exception as exc:
            last_errors = [f"Groq API/response error: {type(exc).__name__}: {exc}"]
            attempt_log.append({"attempt": attempt, "status": "error", "errors": last_errors.copy()})
            if attempt < MAX_ATTEMPTS:
                messages.append({
                    "role": "assistant",
                    "content": "The previous generation request failed.",
                })
                messages.append({
                    "role": "user",
                    "content": "Please retry the tool call. Previous error: " + last_errors[0],
                })

    if fallback is not None:
        # The retries for a true NFA failed verification; the deterministic answer was verified.
        return fallback
    summary = "; ".join(last_errors) if last_errors else "No valid generation was returned."
    raise GenerationError(
        f"Could not generate a verified NFA after {MAX_ATTEMPTS} attempts. {summary}",
        attempt_log=attempt_log,
    )


REGEX_TOOL_NAME = "submit_regex"
REGEX_SYSTEM_PROMPT = """You convert formal-language descriptions into regular expressions.
Supported syntax ONLY: literal symbols (one character each), grouping with ( ), union |,
concatenation (write symbols next to each other), and the postfix operators *, + and ?.
NOT supported: '.', character classes like [01], counts like {2}, anchors, \\d, or an empty group.
Spell alphabets out as unions, e.g. every binary string is (0|1)*. For an optional part use ?.
Example: binary strings ending in 01 -> (0|1)*01. Strings containing 101 -> (0|1)*101(0|1)*.
Classic complex patterns:
- Even 0s and even 1s -> ((00|11)|(01|10)(00|11)*(01|10))*
- Starts and ends with 1 (including single '1') -> 1|1(0|1)*1
- Starts and ends with same symbol -> 0|1|0(0|1)*0|1(0|1)*1
- No consecutive 1s -> (0|10)*1?
Every symbol used in your examples must appear somewhere in the regex.
Read 'X followed later by Y' as non-overlapping occurrences: Y must start after X has ended.
There is NO negation or complement operator. For 'not' conditions (e.g. does not end with 01),
write the allowed shapes out positively and include the short cases (empty string, length 1).
Before answering, check every example against your regex character by character, and choose
short examples (length 5 or less) that you are certain about.
Return 4 to 6 accepted_examples that the regex matches completely and 4 to 6 rejected_examples
that it does not match, plus a one-line explanation. If you receive verifier feedback, fix whichever of the regex or the example labels is actually wrong.
"""
REGEX_TOOL_SCHEMA: dict[str, Any] = {
    "name": REGEX_TOOL_NAME,
    "description": "Submit a regular expression and examples to verify against the language description.",
    "parameters": {
        "type": "object",
        "properties": {
            "regex": {"type": "string", "description": "Regex using only literals, ( ), |, *, +, ? and concatenation."},
            "accepted_examples": {"type": "array", "items": {"type": "string"}},
            "rejected_examples": {"type": "array", "items": {"type": "string"}},
            "explanation": {"type": "string"},
        },
        "required": ["regex", "accepted_examples", "rejected_examples", "explanation"],
        "additionalProperties": False,
    },
}


AUDIT_TOOL_NAME = "submit_audit"
AUDIT_SYSTEM_PROMPT = """You audit a finite automaton against a language description.
You get the description and a table of EVERY short string with the label (ACCEPT/REJECT) the automaton gives it.
Judge each string yourself from the description alone; do not assume the automaton is right.
Read 'X followed later by Y' as non-overlapping occurrences (Y starts after X has ended).
Return ONLY the strings whose label contradicts the description. If every label is correct, return an empty list.
"""
AUDIT_TOOL_SCHEMA: dict[str, Any] = {
    "name": AUDIT_TOOL_NAME,
    "description": "Report strings whose automaton label contradicts the language description.",
    "parameters": {
        "type": "object",
        "properties": {
            "mislabeled": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "string": {"type": "string"},
                        "correct_label": {"type": "string", "enum": ["accept", "reject"]},
                        "reason": {"type": "string"},
                    },
                    "required": ["string", "correct_label", "reason"],
                },
            },
        },
        "required": ["mislabeled"],
        "additionalProperties": False,
    },
}


def audit_nfa(description: str, nfa: NFA, client: Any) -> list[str]:
    """Second opinion: the LLM judges every short string's label against the description.

    Easier and more reliable than generating examples. Flags are filtered in code: only strings that
    are really in the table and whose claimed correct label differs from the NFA's actual label count.
    """
    rows = language_sample(nfa)
    actual = dict(rows)
    table = "\n".join(f"{word!r} -> {'ACCEPT' if ok else 'REJECT'}" for word, ok in rows)
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        max_tokens=4000,
        messages=[
            {"role": "system", "content": AUDIT_SYSTEM_PROMPT},
            {"role": "user", "content": (
                f"Language description:\n{description.strip()}\n\n"
                f"Automaton labels (alphabet {sorted(nfa.alphabet)}; '' is the empty string):\n{table}"
            )},
        ],
        tools=[{"type": "function", "function": AUDIT_TOOL_SCHEMA}],
        tool_choice={"type": "function", "function": {"name": AUDIT_TOOL_NAME}},
        **_reasoning_kwargs("medium"),
    )
    data, _message, _call = _extract_tool_input(response, AUDIT_TOOL_NAME)
    issues: list[str] = []
    for item in data.get("mislabeled") or []:
        if not isinstance(item, dict) or not isinstance(item.get("string"), str):
            continue
        word = item["string"]
        if len(word) >= 2 and word[0] == word[-1] and word[0] in "'\"":
            word = word[1:-1]
        label = str(item.get("correct_label", "")).strip().lower()
        if word not in actual or label not in ("accept", "reject"):
            continue
        if actual[word] == (label == "accept"):
            continue
        reason = str(item.get("reason", "")).strip()
        issues.append(
            f"The NFA {'accepts' if actual[word] else 'rejects'} {word!r} but the description says it "
            f"should {label} it" + (f" ({reason})" if reason else "") + "."
        )
        if len(issues) >= 6:
            break
    return issues


def generate_nfa_from_regex(
    description: str, client: Any = None, compact: bool = True, audit: bool = False
) -> GenerationResult:
    """Textbook route: the LLM only writes a regex; Thompson's construction builds the NFA.

    The NFA is produced by deterministic code (epsilon-transitions and branching included), so it
    is always a genuine NFA. The model's examples are verified against it, with retries.
    """
    if not isinstance(description, str) or not description.strip():
        raise ValueError("Please describe the language you want the NFA to recognize.")
    client = client or _make_client()
    attempt_log: list[dict[str, Any]] = []
    messages: list[dict[str, Any]] = [{
        "role": "user",
        "content": f"Write a regular expression for this language description:\n{description.strip()}",
    }]
    last_errors: list[str] = []
    best_unverified: tuple[NFA, dict[str, Any], str, list[str]] | None = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
                max_tokens=6000,
                messages=[{"role": "system", "content": REGEX_SYSTEM_PROMPT}, *messages],
                tools=[{"type": "function", "function": REGEX_TOOL_SCHEMA}],
                tool_choice={"type": "function", "function": {"name": REGEX_TOOL_NAME}},
                **_reasoning_kwargs("medium"),
            )
            data, _message, tool_call = _extract_tool_input(response, REGEX_TOOL_NAME)
            pattern = data.get("regex")
            nfa = None
            example_checks: list[dict[str, Any]] = []
            try:
                if not isinstance(pattern, str) or not pattern.strip():
                    raise ValueError("The regex field is missing or empty.")
                pattern = pattern.strip()
                nfa = regex_to_nfa(pattern)
                if compact:
                    nfa = compact_nfa(nfa)  # epsilon-free, equivalent states merged
                errors, example_checks = _validate_examples(nfa, data)
            except Exception as exc:
                nfa = None
                errors = [f"Regex error: {exc}"]
            if nfa is not None and errors:
                # Built from the regex but the model's own examples disagree: remember it, so a final
                # failure still returns an NFA (clearly flagged) instead of nothing.
                best_unverified = (nfa, data, pattern, errors.copy())
            audit_issues: list[str] = []
            audit_result: Any = None   # None = not run, list = ran, str = skipped with a reason
            if audit and not errors and nfa is not None:
                try:
                    audit_issues = audit_nfa(description, nfa, client)
                    audit_result = audit_issues.copy()
                except Exception as exc:
                    audit_result = f"Independent review skipped: {type(exc).__name__}: {exc}"
                if audit_issues and attempt < MAX_ATTEMPTS:
                    errors = ["An exhaustive review of every short string found labels that contradict the description:"] + audit_issues
            attempt_log.append({
                "attempt": attempt,
                "status": "passed" if not errors else "failed",
                "errors": errors.copy(),
                "regex": pattern,
                "audit": audit_result,
                "accepted_examples": data.get("accepted_examples", []),
                "rejected_examples": data.get("rejected_examples", []),
                "example_checks": example_checks,
            })
            if not errors and nfa is not None:
                return GenerationResult(
                    nfa=nfa,
                    explanation=str(data.get("explanation", "")).strip(),
                    accepted_examples=list(data["accepted_examples"]),
                    rejected_examples=list(data["rejected_examples"]),
                    attempt_log=attempt_log,
                    verification_passed=True,
                    regex_verification_status=(
                        "constructed: Thompson's construction, then simplified (epsilon-moves removed, equivalent states merged)"
                        if compact else "constructed: NFA built from the regex with Thompson's construction"
                    ),
                    regex=pattern,
                    audit_warnings=audit_issues,
                )
            last_errors = errors
            if isinstance(tool_call, dict):
                tool_id = tool_call.get("id")
                args = (tool_call.get("function") or {}).get("arguments")
            else:
                tool_id = getattr(tool_call, "id", None)
                args = getattr(getattr(tool_call, "function", None), "arguments", None)
            tool_id = tool_id or f"submit_regex_attempt_{attempt}"
            args = args or json.dumps(data, ensure_ascii=False)
            messages.append({
                "role": "assistant", "content": None,
                "tool_calls": [{"id": tool_id, "type": "function",
                                "function": {"name": REGEX_TOOL_NAME, "arguments": args}}],
            })
            messages.append({
                "role": "tool", "tool_call_id": tool_id,
                "content": "Verification failed. Exact verifier feedback:\n- " + "\n- ".join(errors),
            })
            messages.append({
                "role": "user",
                "content": (
                    "Re-read the ORIGINAL description. Either the regular expression or an example label is wrong "
                    "(the verifier is correct about what the regex matches). Decide which one is wrong from the "
                    "description, fix only that, then call submit_regex again."
                ),
            })
        except Exception as exc:
            last_errors = [f"Groq API/response error: {type(exc).__name__}: {exc}"]
            attempt_log.append({"attempt": attempt, "status": "error", "errors": last_errors.copy()})
            if attempt < MAX_ATTEMPTS:
                messages.append({"role": "assistant", "content": "The previous generation request failed."})
                messages.append({"role": "user",
                                 "content": "Please retry the tool call. Previous error: " + last_errors[0]})

    if best_unverified is not None:
        built, built_data, built_pattern, built_errors = best_unverified
        rows = language_sample(built)
        return GenerationResult(
            nfa=built,
            explanation=str(built_data.get("explanation", "")).strip(),
            # Engine-derived examples, so what is displayed is always true for this NFA.
            accepted_examples=[w for w, ok in rows if ok][:5],
            rejected_examples=[w for w, ok in rows if not ok][:5],
            attempt_log=attempt_log,
            verification_passed=False,
            regex_verification_status="unverified: NFA built from the regex, but the model's own examples disagreed with it",
            regex=built_pattern,
            audit_warnings=built_errors,
        )
    summary = "; ".join(last_errors) if last_errors else "No valid generation was returned."
    tried = [entry["regex"] for entry in attempt_log if entry.get("regex")]
    raise GenerationError(
        f"Could not build a verified NFA from a regex after {MAX_ATTEMPTS} attempts. {summary}"
        + (f" Regexes tried: {tried}." if tried else ""),
        attempt_log=attempt_log,
    )


def explain_nfa(nfa: NFA, client: Any = None) -> str:
    """Ask the LLM for a plain-English description of an already-built NFA."""
    client = client or _make_client()
    data = json.dumps(nfa.to_dict(), ensure_ascii=False)
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"), max_tokens=2500, **_reasoning_kwargs(),
        messages=[
            {"role": "system", "content": "Explain automata theory in plain English, accurately and concisely. Do not invent a formal proof."},
            {"role": "user", "content": f"Explain the likely language recognized by this NFA JSON:\n{data}"},
        ],
    )
    return _text_response(response)


def explain_trace(result: Any, client: Any = None) -> str:
    """Narrate a deterministic simulation trace in beginner-friendly language."""
    client = client or _make_client()
    payload = {
        "accepted": bool(result.accepted),
        "final_states": sorted(result.final_states),
        "trace": result.trace,
    }
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"), max_tokens=2000, **_reasoning_kwargs(),
        messages=[
            {"role": "system", "content": "Narrate this NFA simulation trace in 2-4 short plain-English sentences. Only state what the trace supports."},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    )
    return _text_response(response)


def _reasoning_kwargs(effort: str = "low") -> dict[str, Any]:
    """gpt-oss models spend max_tokens on hidden reasoning; low for explanations, medium for generation."""
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    return {"extra_body": {"reasoning_effort": effort}} if model.startswith("openai/gpt-oss") else {}


def _text_response(response: Any) -> str:
    choices = getattr(response, "choices", None)
    if choices is None and isinstance(response, dict):
        choices = response.get("choices", [])
    if not choices:
        raise RuntimeError("Groq returned no choices.")
    message = getattr(choices[0], "message", None)
    if message is None and isinstance(choices[0], dict):
        message = choices[0].get("message", {})
    content = getattr(message, "content", None) if not isinstance(message, dict) else message.get("content")
    if not content:
        raise RuntimeError("Groq returned no text response.")
    return str(content).strip()
