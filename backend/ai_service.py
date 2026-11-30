"""Backend-only Groq boundary for the existing injectable NFA assistant."""
import os
from itertools import product
from typing import Any

from fastapi import HTTPException

from nfa.core import NFA
from nfa.llm import GenerationError, explain_nfa, explain_trace, generate_nfa


def _require_backend_key() -> None:
    # Check before entering the legacy helper, whose Streamlit fallback is retained
    # for the existing Streamlit application during migration.
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail="AI assistance is unavailable. Configure GROQ_API_KEY on the backend.")


def generate_verified(description: str) -> dict[str, Any]:
    _require_backend_key()
    try:
        result = generate_nfa(description)
    except GenerationError as exc:
        raise HTTPException(status_code=502, detail={"message": "NFA generation did not pass verification.", "attempts": exc.attempt_log}) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="NFA generation is unavailable. Check the backend Groq configuration.") from exc
    return {"automaton": result.nfa.to_dict(), "explanation": result.explanation,
            "accepted_examples": result.accepted_examples, "rejected_examples": result.rejected_examples,
            "verification_passed": result.verification_passed, "attempt_log": result.attempt_log,
            "smallest_accepted_string": result.smallest_accepted_string, "intuition": result.intuition,
            "state_roles": result.state_roles, "nondeterminism_explanation": result.nondeterminism_explanation}


def explain_automaton(nfa: NFA) -> dict[str, str]:
    _require_backend_key()
    try:
        return {"explanation": explain_nfa(nfa)}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="NFA explanation is unavailable. Check the backend Groq configuration.") from exc


def explain_run(nfa: NFA, word: str) -> dict[str, str]:
    _require_backend_key()
    try:
        return {"explanation": explain_trace(nfa.simulate(word))}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Trace explanation is unavailable. Check the backend Groq configuration.") from exc


def suggest_improvements(nfa: NFA, goal: str) -> dict[str, Any]:
    """Build a non-destructive, sample-checked NFA proposal; never claim equivalence."""
    _require_backend_key()
    samples = [""]
    for length in range(1, 5):
        for symbols in product(sorted(nfa.alphabet), repeat=length):
            samples.append("".join(symbols))
            if len(samples) >= 512:
                break
        if len(samples) >= 512:
            break
    description = (
        "Suggest a clearer or smaller construction for the same NFA language. "
        f"User goal: {goal}. Current NFA: {nfa.to_dict()}. "
        f"Examples that must keep their current acceptance labels: "
        f"{[(word, nfa.simulate(word, include_path=False).accepted) for word in samples[:128]]}. "
        "Return a candidate only; it will be reviewed before use."
    )
    try:
        result = generate_nfa(description)
    except GenerationError as exc:
        raise HTTPException(status_code=502, detail={"message": "No candidate passed the generator's sample checks.", "attempts": exc.attempt_log}) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Improvement suggestions are unavailable. Check the backend Groq configuration.") from exc

    candidate = result.nfa
    verification = compare_sample_languages(nfa, candidate)
    return {"automaton": candidate.to_dict(), "explanation": result.explanation,
            "generator_verification_passed": result.verification_passed,
            "sample_verification": verification, "approval_required": True}


def compare_sample_languages(nfa: NFA, candidate: NFA) -> dict[str, Any]:
    """Compare both NFAs on a bounded deterministic sample; this is not equivalence proof."""
    samples = [""]
    for length in range(1, 5):
        for symbols in product(sorted(nfa.alphabet), repeat=length):
            samples.append("".join(symbols))
            if len(samples) >= 512:
                break
        if len(samples) >= 512:
            break
    mismatches = []
    mismatch_count = 0
    for word in samples:
        expected = nfa.simulate(word, include_path=False).accepted
        actual = candidate.simulate(word, include_path=False).accepted if set(word) <= candidate.alphabet else False
        if expected != actual:
            mismatch_count += 1
            if len(mismatches) < 10:
                mismatches.append({"input": word, "current_accepts": expected, "proposal_accepts": actual})
    return {"tested": len(samples), "passed": mismatch_count == 0, "mismatch_count": mismatch_count,
            "mismatches": mismatches, "formal_equivalence_proven": False}
