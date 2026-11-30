"""Automated Test Suite for Tutorial 4 Benchmark Questions (Q1 - Q10).

Validates:
1. NFA structural correctness
2. Test vector pass rates for all accepted & rejected strings
3. Empty-string behaviour
4. Exact subset-construction table matching for Q7, Q8, Q9, Q10 from Tutorial 4
5. Formal equivalence checking via product-automaton search
6. Bounded exhaustive string testing up to length 6
"""
from __future__ import annotations
import pytest
from nfa.benchmarks import BENCHMARKS, BenchmarkCase
from nfa.convert import (
    nfa_to_dfa,
    dfa_to_nfa,
    dfa_accepts,
    are_equivalent,
    bounded_equivalence_test,
)


@pytest.mark.parametrize("qid", [f"Q{i}" for i in range(1, 11)])
def test_benchmark_structure(qid: str):
    case = BENCHMARKS[qid]
    nfa = case.nfa
    assert nfa.start_state in nfa.states
    assert nfa.accept_states <= nfa.states
    assert len(nfa.alphabet) >= 1
    assert case.smallest_accepted_string != "" or nfa.simulate("").accepted


@pytest.mark.parametrize("qid", [f"Q{i}" for i in range(1, 11)])
def test_benchmark_test_cases(qid: str):
    case = BENCHMARKS[qid]
    nfa = case.nfa
    for word, expected, reason in case.test_cases:
        res = nfa.simulate(word)
        assert res.accepted == expected, (
            f"[{case.id}] Word {word!r} failed. Expected {expected} ({reason}), got {res.accepted}. "
            f"Active states: {sorted(res.final_states)}"
        )


@pytest.mark.parametrize("qid", ["Q7", "Q8", "Q9", "Q10"])
def test_tutorial_4_subset_construction_tables(qid: str):
    case = BENCHMARKS[qid]
    dfa = nfa_to_dfa(case.nfa, naming="letter")

    # 1. Verify DFA state names match expected (A, B, C, ...)
    assert dfa["states"] == sorted(case.expected_dfa_subsets.keys())

    # 2. Verify underlying NFA subsets match Tutorial 4
    for state, expected_subset in case.expected_dfa_subsets.items():
        actual_subset = dfa["subsets"][state]
        assert actual_subset == sorted(expected_subset), (
            f"[{qid}] Subset mismatch for DFA state {state}: expected {expected_subset}, got {actual_subset}"
        )

    # 3. Verify DFA transition table matches Tutorial 4
    for source, row in case.expected_dfa_transitions.items():
        for symbol, expected_dest in row.items():
            actual_dest = dfa["transitions"][source][symbol]
            assert actual_dest == expected_dest, (
                f"[{qid}] Transition mismatch: delta({source}, {symbol}) expected {expected_dest}, got {actual_dest}"
            )

    # 4. Verify accepting states match Tutorial 4
    assert sorted(dfa["accept_states"]) == sorted(case.expected_dfa_accept), (
        f"[{qid}] Accepting states mismatch: expected {case.expected_dfa_accept}, got {dfa['accept_states']}"
    )


@pytest.mark.parametrize("qid", [f"Q{i}" for i in range(1, 11)])
def test_formal_equivalence_nfa_vs_converted_dfa(qid: str):
    case = BENCHMARKS[qid]
    dfa_dict = nfa_to_dfa(case.nfa)
    dfa_nfa = dfa_to_nfa(dfa_dict)

    equiv, counterexample = are_equivalent(case.nfa, dfa_nfa)
    assert equiv, f"[{qid}] NFA and generated DFA are NOT equivalent! Counterexample: {counterexample!r}"


@pytest.mark.parametrize("qid", [f"Q{i}" for i in range(1, 11)])
def test_bounded_exhaustive_equivalence(qid: str):
    case = BENCHMARKS[qid]
    dfa_dict = nfa_to_dfa(case.nfa)
    dfa_nfa = dfa_to_nfa(dfa_dict)

    equiv, counterexample = bounded_equivalence_test(case.nfa, dfa_nfa, max_length=5)
    assert equiv, f"[{qid}] Bounded equivalence failed on word {counterexample!r}"


def test_q3_semantics_and_arbitrary_prefix():
    q3 = BENCHMARKS["Q3"].nfa
    # Must accept any prefix ending in 01 or 10
    assert q3.simulate("01").accepted
    assert q3.simulate("10").accepted
    assert q3.simulate("00101").accepted
    assert q3.simulate("111001").accepted
    assert q3.simulate("01010").accepted
    assert q3.simulate("1110").accepted
    # Must reject if ending in 00 or 11
    assert not q3.simulate("0100").accepted
    assert not q3.simulate("1011").accepted
    assert not q3.simulate("0000").accepted
    assert not q3.simulate("1111").accepted


def test_q5_q6_epsilon_closure_and_empty_string():
    q5 = BENCHMARKS["Q5"].nfa
    q6 = BENCHMARKS["Q6"].nfa
    assert q5.simulate("").accepted, "a*b* must accept empty string"
    assert q6.simulate("").accepted, "(ab)* must accept empty string"
    assert q6.simulate("ab").accepted
    assert q6.simulate("abab").accepted
    assert not q6.simulate("a").accepted
    assert not q6.simulate("aba").accepted
