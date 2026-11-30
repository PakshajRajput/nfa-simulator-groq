import itertools
import json
import re
import json
from types import SimpleNamespace

import pytest

from nfa.core import NFA, AutomatonError
from nfa.convert import nfa_to_dfa, dfa_accepts, is_deterministic, automaton_kind, language_sample
from nfa.llm import generate_nfa, generate_nfa_from_regex, GenerationError
from nfa.regex import regex_to_nfa
from nfa.compact import compact_nfa
from nfa.anim import build_frames
from nfa.viz import nfa_to_dot


def make_ends_with_01():
    return NFA(
        {"q0", "q1", "q2"}, {"0", "1"},
        {"q0": {"0": {"q0", "q1"}, "1": {"q0"}}, "q1": {"1": {"q2"}}},
        "q0", {"q2"}
    )


def make_epsilon_abb():
    return NFA(
        {"q0", "q1", "q2", "q3", "q4"}, {"a", "b"},
        {"q0": {"a": {"q0"}, "b": {"q0"}, "ε": {"q1"}},
         "q1": {"a": {"q2"}}, "q2": {"b": {"q3"}}, "q3": {"b": {"q4"}}},
        "q0", {"q4"}
    )


def words(alphabet, max_length):
    yield ""
    for length in range(1, max_length + 1):
        yield from map("".join, itertools.product(sorted(alphabet), repeat=length))


def test_epsilon_closure_and_epsilon_loop_terminates():
    nfa = NFA({"q0", "q1"}, {"a"}, {"q0": {"ε": {"q1"}}, "q1": {"ε": {"q0"}}}, "q0", {"q1"})
    assert nfa.epsilon_closure({"q0"}) == {"q0", "q1"}


def test_empty_string_acceptance_with_epsilon():
    nfa = NFA({"s", "f"}, {"a"}, {"s": {"ε": {"f"}}}, "s", {"f"})
    assert nfa.simulate("").accepted


def test_ends_with_01_examples():
    nfa = make_ends_with_01()
    assert nfa.simulate("01").accepted
    assert nfa.simulate("1101").accepted
    assert not nfa.simulate("10").accepted
    assert not nfa.simulate("").accepted


def test_contains_101_example():
    nfa = NFA(
        {"q0", "q1", "q2", "q3"}, {"0", "1"},
        {"q0": {"0": {"q0"}, "1": {"q0", "q1"}}, "q1": {"0": {"q2"}},
         "q2": {"1": {"q3"}}, "q3": {"0": {"q3"}, "1": {"q3"}}},
        "q0", {"q3"}
    )
    assert nfa.simulate("00101").accepted
    assert not nfa.simulate("0000").accepted


def test_epsilon_abb_examples():
    nfa = make_epsilon_abb()
    assert nfa.simulate("abb").accepted
    assert nfa.simulate("aabb").accepted
    assert nfa.simulate("babb").accepted
    assert not nfa.simulate("aba").accepted
    assert not nfa.simulate("").accepted


def test_invalid_symbol_and_state_validation():
    nfa = make_ends_with_01()
    with pytest.raises(AutomatonError, match="outside the alphabet"):
        nfa.simulate("012")
    with pytest.raises(AutomatonError, match="Start state"):
        NFA({"q0"}, {"a"}, {}, "q9", set())


def test_trace_and_accepting_path_returned():
    result = make_ends_with_01().simulate("01")
    assert result.trace[-1]["symbol"] == "1"
    assert result.accepted
    assert result.accepting_path is not None


@pytest.mark.parametrize("factory", [make_ends_with_01, make_epsilon_abb])
def test_dfa_subset_construction_equivalent_for_all_words_through_length_6(factory):
    nfa = factory()
    dfa = nfa_to_dfa(nfa)
    for word in words(nfa.alphabet, 6):
        assert nfa.simulate(word, include_path=False).accepted == dfa_accepts(dfa, word), word


def test_json_round_trip():
    original = make_ends_with_01()
    restored = NFA.from_dict(original.to_dict())
    for word in words(original.alphabet, 3):
        assert original.simulate(word).accepted == restored.simulate(word).accepted


def _payload(automaton=None, accepted=None, rejected=None):
    automaton = automaton or {
        "states": ["q0", "q1", "q2"], "alphabet": ["a", "b"],
        "start_state": "q0", "accept_states": ["q2"],
        "transitions": {"q0": {"a": ["q0", "q1"], "b": ["q0"]},
                        "q1": {"b": ["q2"]}},
    }
    return {
        **automaton,
        "accepted_examples": accepted or ["ab", "aab", "bab", "aaab"],
        "rejected_examples": rejected or ["", "a", "b", "ba"],
        "explanation": "Accepts strings ending with ab.",
    }


class FakeGroqClient:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if not self.payloads:
            raise AssertionError("Fake client ran out of responses")
        payload = self.payloads.pop(0)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=[SimpleNamespace(function=SimpleNamespace(name="submit_nfa", arguments=json.dumps(payload)))], content=None))])


def test_fake_client_valid_nfa_passes_first_attempt():
    client = FakeGroqClient([_payload()])
    result = generate_nfa("strings ending in ab", client=client)
    assert result.verification_passed
    assert result.nfa.simulate("bab").accepted
    assert result.attempt_log[0]["status"] == "passed"
    assert len(client.calls) == 1


def test_invalid_nfa_then_valid_retries():
    invalid = _payload({
        "states": ["q0"], "alphabet": ["a"], "start_state": "missing",
        "accept_states": [], "transitions": {}
    }, ["a", "aa", "aaa", "aaaa"], ["", "b", "bb", "bbb"])
    client = FakeGroqClient([invalid, _payload()])
    result = generate_nfa("strings ending in ab", client=client)
    assert result.verification_passed
    assert len(result.attempt_log) == 2
    assert result.attempt_log[0]["status"] == "failed"
    assert "Start state" in " ".join(result.attempt_log[0]["errors"])
    retry_messages = client.calls[1]["messages"]
    assert any(m.get("role") == "tool" and "Verification failed" in m.get("content", "") for m in retry_messages)
    assert any(m.get("role") == "assistant" and m.get("tool_calls") for m in retry_messages)


def test_wrong_nfa_examples_sent_back_then_retry_works():
    wrong = _payload(accepted=["a", "aa", "aaa", "aaaa"])
    client = FakeGroqClient([wrong, _payload()])
    result = generate_nfa("strings ending in ab", client=client)
    assert result.verification_passed
    feedback = next(m["content"] for m in client.calls[1]["messages"] if m.get("role") == "tool")
    assert "Example 'a'" in feedback
    assert "expected accepted" in feedback
    assert len(result.attempt_log) == 2


def test_generation_fails_cleanly_after_three_attempts():
    wrong = _payload(accepted=["a", "aa", "aaa", "aaaa"])
    client = FakeGroqClient([wrong, wrong, wrong])
    with pytest.raises(GenerationError, match="after 3 attempts"):
        generate_nfa("strings ending in ab", client=client)
    assert len(client.calls) == 3


@pytest.mark.parametrize("pattern", [
    "a", "a|b", "ab", "a*", "a+", "a?", "(a|b)*abb", "a(b|c)+",
    "(ab)?c", "a(b|a)*", r"a\|b"
])
def test_thompson_regex_matches_python_re_up_to_length_6(pattern):
    nfa = regex_to_nfa(pattern)
    alphabet = nfa.alphabet
    for word in words(alphabet, 6):
        expected = re.fullmatch(pattern, word) is not None
        actual = nfa.simulate(word, include_path=False).accepted
        assert actual == expected, (pattern, word, expected, actual)


def test_empty_regex_matches_empty_string():
    nfa = regex_to_nfa("")
    assert nfa.simulate("").accepted


@pytest.mark.parametrize("pattern", ["(", "a|", "*a", "a)", "\\"])
def test_invalid_regex_raises_clear_error(pattern):
    with pytest.raises(ValueError, match="Invalid regular expression"):
        regex_to_nfa(pattern)


def test_optional_regex_verification_rejects_mismatch_and_retries():
    mismatched = _payload()
    mismatched["regex"] = "a*"
    client = FakeGroqClient([mismatched, _payload()])
    result = generate_nfa("strings ending in ab", client=client)
    assert result.verification_passed
    assert result.attempt_log[0]["status"] == "failed"
    assert any("Regex/NFA mismatch" in e for e in result.attempt_log[0]["errors"])
    tool_feedback = next(m["content"] for m in client.calls[1]["messages"] if m.get("role") == "tool")
    assert "Regex/NFA mismatch" in tool_feedback


def test_optional_regex_verification_passes_when_equivalent():
    payload = _payload()
    payload["regex"] = "(a|b)*ab"
    result = generate_nfa("strings ending in ab", client=FakeGroqClient([payload]))
    assert result.verification_passed


def test_large_alphabet_skips_regex_check_without_retry():
    payload = _payload()
    payload["alphabet"] = ["a", "b", "c", "d", "e", "f"]
    payload["regex"] = "(a|b)*ab"
    client = FakeGroqClient([payload])
    result = generate_nfa("strings ending in ab", client=client)
    assert result.verification_passed
    assert len(client.calls) == 1
    assert result.regex_verification_status.startswith("skipped:")
    assert not result.attempt_log[0]["errors"]


def test_blank_regex_is_treated_as_not_provided():
    payload = _payload()
    payload["regex"] = "   "
    result = generate_nfa("strings ending in ab", client=FakeGroqClient([payload]))
    assert result.verification_passed
    assert result.regex_verification_status == "not_run: model did not provide a regex"


def test_missing_regex_is_visible_in_verification_status():
    result = generate_nfa("strings ending in ab", client=FakeGroqClient([_payload()]))
    assert result.verification_passed
    assert result.regex_verification_status == "not_run: model did not provide a regex"
    assert result.attempt_log[0]["regex_verification"] == "not_run: model did not provide a regex"


def test_deterministic_detection():
    dfa_like = NFA(
        {"q0", "q1"}, {"0", "1"},
        {"q0": {"0": {"q1"}, "1": {"q0"}}, "q1": {"0": {"q1"}, "1": {"q0"}}},
        "q0", {"q1"},
    )
    assert is_deterministic(dfa_like)
    assert not is_deterministic(make_ends_with_01())      # q0 on 0 -> {q0, q1}
    assert not is_deterministic(make_epsilon_abb())       # has epsilon moves


def test_automaton_kind_labels():
    det, label = automaton_kind(make_ends_with_01())
    assert not det
    assert label.startswith("Nondeterministic NFA: 3 states")
    assert "subset construction" in label
    det, label = automaton_kind(NFA({"s"}, {"a"}, {"s": {"a": {"s"}}}, "s", {"s"}))
    assert det
    assert label.startswith("Deterministic (DFA-style)")


def test_system_prompt_prefers_nondeterminism():
    from nfa.llm import SYSTEM_PROMPT
    assert "nondeterministic branching" in SYSTEM_PROMPT
    assert "as few states as possible" in SYSTEM_PROMPT.lower()


def _dfa_payload():
    return _payload({
        "states": ["q0", "q1", "q2"], "alphabet": ["a", "b"],
        "start_state": "q0", "accept_states": ["q2"],
        "transitions": {"q0": {"a": ["q1"], "b": ["q0"]},
                        "q1": {"a": ["q1"], "b": ["q2"]},
                        "q2": {"a": ["q1"], "b": ["q0"]}},
    })


def test_dfa_answer_triggers_retry_and_true_nfa_is_returned():
    client = FakeGroqClient([_dfa_payload(), _payload()])
    result = generate_nfa("strings ending in ab", client=client)
    assert len(client.calls) == 2
    assert not is_deterministic(result.nfa)
    assert result.attempt_log[0]["status"].startswith("retry: deterministic")
    feedback = next(m["content"] for m in client.calls[1]["messages"] if m.get("role") == "tool")
    assert "fully deterministic" in feedback


def test_dfa_accepted_if_model_repeats_it_after_one_request():
    client = FakeGroqClient([_dfa_payload(), _dfa_payload()])
    result = generate_nfa("strings ending in ab", client=client)
    assert len(client.calls) == 2
    assert result.verification_passed
    assert is_deterministic(result.nfa)


def test_verified_dfa_is_fallback_when_nfa_retries_fail():
    wrong = _payload(accepted=["a", "aa", "aaa", "aaaa"])
    client = FakeGroqClient([_dfa_payload(), wrong, wrong])
    result = generate_nfa("strings ending in ab", client=client)
    assert len(client.calls) == 3
    assert result.verification_passed
    assert is_deterministic(result.nfa)


class FakeRegexClient(FakeGroqClient):
    def create(self, **kwargs):
        self.calls.append(kwargs)
        payload = self.payloads.pop(0)
        call = SimpleNamespace(id="t1", function=SimpleNamespace(name="submit_regex", arguments=json.dumps(payload)))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=[call], content=None))])


def _regex_payload(regex="(a|b)*ab", accepted=None, rejected=None):
    return {
        "regex": regex,
        "accepted_examples": accepted or ["ab", "aab", "bab", "aaab"],
        "rejected_examples": rejected or ["", "a", "b", "ba"],
        "explanation": "Strings ending with ab.",
    }


def test_regex_route_builds_true_nfa_with_thompson_construction():
    client = FakeRegexClient([_regex_payload()])
    result = generate_nfa_from_regex("strings ending in ab", client=client)
    assert len(client.calls) == 1
    assert result.verification_passed and result.regex == "(a|b)*ab"
    assert result.regex_verification_status.startswith("constructed:")
    assert not is_deterministic(result.nfa)          # always has epsilon-moves/branching
    assert result.nfa.simulate("bab").accepted
    assert not result.nfa.simulate("ba").accepted


def test_regex_route_ends_with_010_is_equivalent_to_python_re():
    result = generate_nfa_from_regex(
        "binary strings ending in 010",
        client=FakeRegexClient([_regex_payload("(0|1)*010", ["010", "0010", "1010", "11010"], ["", "0", "01", "0101"])]),
    )
    assert not is_deterministic(result.nfa)
    for word in words({"0", "1"}, 6):
        assert result.nfa.simulate(word, include_path=False).accepted == (re.fullmatch("(0|1)*010", word) is not None)


def test_regex_route_invalid_regex_then_valid_retries():
    client = FakeRegexClient([_regex_payload("(a|b"), _regex_payload()])
    result = generate_nfa_from_regex("strings ending in ab", client=client)
    assert len(client.calls) == 2
    feedback = next(m["content"] for m in client.calls[1]["messages"] if m.get("role") == "tool")
    assert "Regex error" in feedback
    assert result.attempt_log[0]["status"] == "failed"


def test_regex_route_wrong_examples_return_flagged_unverified_nfa_after_three_attempts():
    wrong = _regex_payload("a*")
    client = FakeRegexClient([wrong, wrong, wrong])
    result = generate_nfa_from_regex("strings ending in ab", client=client)
    assert len(client.calls) == 3
    assert result.verification_passed is False
    assert result.regex == "a*"
    assert result.regex_verification_status.startswith("unverified:")
    assert result.audit_warnings and any("Example" in w or "outside the alphabet" in w for w in result.audit_warnings)
    # Displayed examples are engine-derived, so they are true for the returned NFA.
    assert result.accepted_examples   # a* over {a} rejects nothing, so no rejected examples exist
    assert all(result.nfa.simulate(w, include_path=False).accepted for w in result.accepted_examples)
    assert not any(result.nfa.simulate(w, include_path=False).accepted for w in result.rejected_examples)


def test_regex_route_raises_with_attempt_log_when_no_regex_ever_compiles():
    bad = _regex_payload("(a|b")
    client = FakeRegexClient([bad, bad, bad])
    with pytest.raises(GenerationError, match="after 3 attempts") as info:
        generate_nfa_from_regex("strings ending in ab", client=client)
    error = info.value
    assert len(client.calls) == 3
    assert len(error.attempt_log) == 3
    assert error.attempt_log[0]["regex"] == "(a|b"
    assert "Regexes tried" in str(error)
    follow_up = [m["content"] for m in client.calls[1]["messages"] if m.get("role") == "user"][-1]
    assert "example label is wrong" in follow_up
    assert client.calls[0]["extra_body"] == {"reasoning_effort": "medium"}


def test_compact_ends_with_01_is_the_textbook_three_state_nfa():
    compact = compact_nfa(regex_to_nfa("(0|1)*01"))
    assert compact.to_dict() == {
        "states": ["q0", "q1", "q2"], "alphabet": ["0", "1"],
        "start_state": "q0", "accept_states": ["q2"],
        "transitions": {"q0": {"0": ["q0", "q1"], "1": ["q0"]}, "q1": {"1": ["q2"]}},
    }
    assert not is_deterministic(compact)


@pytest.mark.parametrize("pattern", [
    "(0|1)*01", "(0|1)*010", "(a|b)*abb", "(0|1)*101(0|1)*", "a", "a|b", "ab", "a*", "a+", "a?",
    "a(b|c)+", "(ab)?c", "a(b|a)*", "(a|b)*aba", "0*1*", "(01)*", "(a|b)(a|b)*b",
])
def test_compact_nfa_is_equivalent_epsilon_free_and_smaller(pattern):
    original = regex_to_nfa(pattern)
    compact = compact_nfa(original)
    assert all("ε" not in row for row in compact.transitions.values())
    assert len(compact.states) <= len(original.states)
    for word in words(original.alphabet, 6):
        assert compact.simulate(word, include_path=False).accepted == original.simulate(word, include_path=False).accepted, word


def test_regex_route_compact_flag():
    compact_result = generate_nfa_from_regex(
        "ends with 01", client=FakeRegexClient([_regex_payload("(0|1)*01", ["01", "001", "101", "1101"], ["", "0", "10", "011"])]))
    assert len(compact_result.nfa.states) == 3
    full_result = generate_nfa_from_regex(
        "ends with 01", compact=False,
        client=FakeRegexClient([_regex_payload("(0|1)*01", ["01", "001", "101", "1101"], ["", "0", "10", "011"])]))
    assert len(full_result.nfa.states) > 3
    assert "simplified" in compact_result.regex_verification_status


@pytest.mark.parametrize("pattern", [
    "(0|1)*(101|010)(0|1)*",
    "(0|1)*101(0|1)*|(0|1)*010(0|1)*",   # prefix/suffix loops repeated in both branches
])
def test_contains_101_or_010_compacts_to_six_states(pattern):
    compact = compact_nfa(regex_to_nfa(pattern))
    assert len(compact.states) == 6
    assert not is_deterministic(compact)
    assert len(compact.accept_states) == 1
    for word in words({"0", "1"}, 7):
        assert compact.simulate(word, include_path=False).accepted == (re.fullmatch(pattern, word) is not None), word


def test_compact_nfa_random_regexes_match_python_re():
    import random
    rng = random.Random(1)

    def build(depth=0):
        roll = rng.random()
        if depth > 3 or roll < 0.3:
            return rng.choice("ab")
        if roll < 0.5:
            return build(depth + 1) + build(depth + 1)
        if roll < 0.7:
            return "(" + build(depth + 1) + "|" + build(depth + 1) + ")"
        return "(" + build(depth + 1) + ")" + rng.choice("*+?")

    for _ in range(150):
        pattern = build()
        compact = compact_nfa(regex_to_nfa(pattern))
        for word in words({"a", "b"}, 5):
            if set(word) <= compact.alphabet:
                assert compact.simulate(word, include_path=False).accepted == (re.fullmatch(pattern, word) is not None), (pattern, word)


def test_epsilon_aliases_in_json_are_normalised():
    data = {"states": ["s", "f"], "alphabet": ["a"], "start_state": "s", "accept_states": ["f"],
            "transitions": {"s": {"eps": ["f"]}}}
    nfa = NFA.from_dict(data)
    assert nfa.transitions["s"] == {"ε": {"f"}}
    assert nfa.simulate("").accepted
    for alias in ("epsilon", "EPSILON", "lambda", "λ", "ϵ", "ε"):
        data["transitions"] = {"s": {alias: ["f"]}}
        assert NFA.from_dict(data).transitions["s"] == {"ε": {"f"}}
    # 'e' must stay a normal symbol: it can be part of the alphabet.
    data["alphabet"] = ["e"]
    data["transitions"] = {"s": {"e": ["f"]}}
    assert NFA.from_dict(data).transitions["s"] == {"e": {"f"}}


def test_epsilon_aliases_merge_with_real_epsilon_key():
    data = {"states": ["s", "f", "g"], "alphabet": ["a"], "start_state": "s", "accept_states": ["f"],
            "transitions": {"s": {"ε": ["f"], "eps": ["g"]}}}
    assert NFA.from_dict(data).transitions["s"] == {"ε": {"f", "g"}}


def test_epsilon_nfa_mode_keeps_epsilon_moves():
    result = generate_nfa_from_regex("ends with ab", compact=False, client=FakeRegexClient([_regex_payload()]))
    assert result.verification_passed
    assert any("ε" in row for row in result.nfa.transitions.values())
    compact_result = generate_nfa_from_regex("ends with ab", compact=True, client=FakeRegexClient([_regex_payload()]))
    assert not any("ε" in row for row in compact_result.nfa.transitions.values())


class FakeAuditClient(FakeGroqClient):
    """submit_regex calls get regex payloads; submit_audit calls get audit payloads."""

    def __init__(self, payloads, audits):
        super().__init__(payloads)
        self.audits = list(audits)

    def create(self, **kwargs):
        self.calls.append(kwargs)
        name = kwargs["tool_choice"]["function"]["name"]
        payload = self.audits.pop(0) if name == "submit_audit" else self.payloads.pop(0)
        call = SimpleNamespace(id="t1", function=SimpleNamespace(name=name, arguments=json.dumps(payload)))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=[call], content=None))])


Q10_CORRECT = _regex_payload("(0|1)*01(0|1)*10(0|1)*", ["0110", "01010", "00110", "011100"], ["", "010", "1010", "0101"])
Q10_LOOSE = _regex_payload("(0|1)*0(0|1)*1(0|1)*0(0|1)*", ["010", "0110", "1010", "0010"], ["", "0", "011", "111"])
FLAG_010 = {"mislabeled": [{"string": "010", "correct_label": "reject", "reason": "the middle 1 would be shared"}]}


def test_language_sample_lists_every_short_string_shortest_first():
    rows = language_sample(make_ends_with_01())
    assert len(rows) == 63 and rows[0] == ("", False)
    assert ("01", True) in rows and ("0", False) in rows and ("11001", True) in rows
    assert [len(w) for w, _ in rows] == sorted(len(w) for w, _ in rows)


def test_audit_catches_overlap_error_that_the_models_own_examples_missed():
    client = FakeAuditClient([Q10_LOOSE, Q10_CORRECT], [FLAG_010, {"mislabeled": []}])
    result = generate_nfa_from_regex("contains 01 followed later by 10", client=client, audit=True)
    assert result.regex == "(0|1)*01(0|1)*10(0|1)*"
    assert result.nfa.simulate("0110").accepted and not result.nfa.simulate("010").accepted
    assert result.attempt_log[0]["status"] == "failed" and result.attempt_log[0]["audit"]
    feedback = next(m["content"] for m in client.calls[2]["messages"] if m.get("role") == "tool")
    assert "'010'" in feedback and "accepts" in feedback
    assert result.audit_warnings == []


def test_audit_ignores_flags_for_unknown_strings_or_labels_that_match_the_nfa():
    bogus = {"mislabeled": [
        {"string": "0000000000", "correct_label": "accept", "reason": "not in the table"},
        {"string": "0110", "correct_label": "accept", "reason": "already accepted"},
    ]}
    client = FakeAuditClient([Q10_CORRECT], [bogus])
    result = generate_nfa_from_regex("01 then later 10", client=client, audit=True)
    assert len(client.calls) == 2 and result.audit_warnings == []


def test_audit_flag_on_last_attempt_is_returned_as_warning_not_failure():
    client = FakeAuditClient([Q10_LOOSE] * 3, [FLAG_010] * 3)
    result = generate_nfa_from_regex("01 then later 10", client=client, audit=True)
    assert len(client.calls) == 6
    assert result.audit_warnings and "'010'" in result.audit_warnings[0]


def test_audit_failure_is_skipped_not_fatal():
    client = FakeAuditClient([Q10_CORRECT], [])      # audit call raises IndexError
    result = generate_nfa_from_regex("01 then later 10", client=client, audit=True)
    assert result.verification_passed
    assert str(result.attempt_log[0]["audit"]).startswith("Independent review skipped")


def test_animation_frames_follow_the_trace_and_end_with_the_verdict():
    nfa = make_ends_with_01()
    frames = build_frames(nfa, "101", nfa.simulate("101"))
    assert [f.step for f in frames] == [0, 1, 2, 3]
    assert [f.final for f in frames] == [False, False, False, True]
    assert frames[0].active == {"q0"}
    assert frames[2].active == {"q0", "q1"}               # after reading 1, 0
    assert frames[-1].outcome == "accepted" and "q2" in frames[-1].active
    assert "ACCEPTED" in frames[-1].message
    assert all(f.outcome is None for f in frames[:-1])
    # tape: the symbol read in this step is highlighted, earlier ones are greyed
    assert "#FFD54F" in frames[1].tape_html and "#E0E0E0" in frames[2].tape_html


def test_animation_stops_early_when_every_path_dies():
    nfa = NFA({"q0", "q1"}, {"a", "b"}, {"q0": {"a": {"q1"}}}, "q0", {"q1"})
    frames = build_frames(nfa, "abb", nfa.simulate("abb"))
    assert len(frames) == 3                                # stops at the first step with no active state
    assert frames[-1].active == set() and frames[-1].final
    assert frames[-1].outcome == "rejected" and "No active states" in frames[-1].message


def test_animation_mentions_epsilon_moves_and_handles_empty_input():
    nfa = NFA({"s", "f"}, {"a"}, {"s": {"ε": {"f"}}}, "s", {"f"})
    frames = build_frames(nfa, "", nfa.simulate(""))
    assert len(frames) == 1 and frames[0].final and frames[0].outcome == "accepted"
    assert "ε-moves immediately add {f}" in frames[0].message
    assert "empty input" in frames[0].tape_html


def test_animation_escapes_html_in_the_input_tape():
    nfa = NFA({"q"}, {"<"}, {"q": {"<": {"q"}}}, "q", {"q"})
    assert "&lt;" in build_frames(nfa, "<", nfa.simulate("<"))[0].tape_html


def test_diagram_colours_active_states_by_outcome():
    nfa = make_ends_with_01()
    assert "#90CAF9" in nfa_to_dot(nfa, active_states={"q0"})                          # running: blue
    accepted = nfa_to_dot(nfa, active_states={"q0", "q2"}, outcome="accepted")
    assert accepted.count("#A5D6A7") == 1 and "#90CAF9" in accepted                  # only the accepting state is green
    assert "#EF9A9A" in nfa_to_dot(nfa, active_states={"q0"}, outcome="rejected")      # rejected: red
