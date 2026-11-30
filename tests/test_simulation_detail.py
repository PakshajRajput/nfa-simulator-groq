"""Detailed trace contract tests for NFA playback and computation views."""
from nfa.core import NFA


def test_trace_reports_all_consuming_and_epsilon_edges_including_multiple_paths():
    nfa = NFA(
        {"s", "x", "y", "f"}, {"a"},
        {"s": {"ε": {"x", "y"}}, "x": {"a": {"f"}}, "y": {"a": {"f"}}},
        "s", {"f"},
    )
    result = nfa.simulate("a")
    assert result.accepted
    assert len(result.accepting_path or []) == 2  # one reconstructed path; the trace keeps the alternatives
    initial, step = result.trace
    assert {edge["to"] for edge in initial["epsilon_transitions"]} == {"x", "y"}
    assert step["input_position"] == 0 and step["consumed_symbol"] == "a"
    assert step["active_states_before_consumption"] == ["s", "x", "y"]
    assert step["transitions_taken"] == [
        {"from": "x", "symbol": "a", "to": "f"},
        {"from": "y", "symbol": "a", "to": "f"},
    ]
    assert step["states_reached_after_consumption"] == ["f"]
    assert step["active_states_after_epsilon_closure"] == ["f"]


def test_epsilon_cycle_is_reported_without_affecting_acceptance_or_termination():
    nfa = NFA({"s", "x", "f"}, set(), {"s": {"ε": {"x"}}, "x": {"ε": {"s", "f"}}}, "s", {"f"})
    result = nfa.simulate("")
    assert result.accepted
    assert result.final_states == {"s", "x", "f"}
    assert { (edge["from"], edge["to"]) for edge in result.trace[0]["epsilon_transitions"] } == {
        ("s", "x"), ("x", "s"), ("x", "f"),
    }


def test_dead_branch_trace_keeps_empty_active_set_after_missing_transition():
    nfa = NFA({"s", "f"}, {"a", "b"}, {"s": {"a": {"f"}}}, "s", {"f"})
    result = nfa.simulate("ab")
    assert not result.accepted
    assert result.trace[-1]["active_states_before_consumption"] == ["f"]
    assert result.trace[-1]["transitions_taken"] == []
    assert result.trace[-1]["active_states_after_epsilon_closure"] == []
