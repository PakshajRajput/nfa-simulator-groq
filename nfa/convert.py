"""Subset construction: convert an NFA/epsilon-NFA into an equivalent DFA."""
from __future__ import annotations
from collections import deque
from typing import Any
from .core import NFA, EPSILON


def nfa_to_dfa(nfa: NFA) -> dict[str, Any]:
    """Return a DFA transition table with frozenset states represented by stable names."""
    start = frozenset(nfa.epsilon_closure({nfa.start_state}))
    queue = deque([start])
    seen = {start}
    transitions: dict[str, dict[str, str]] = {}
    names: dict[frozenset[str], str] = {start: _subset_name(start)}
    while queue:
        subset = queue.popleft()
        source_name = names[subset]
        transitions[source_name] = {}
        for symbol in sorted(nfa.alphabet):
            reached: set[str] = set()
            for state in subset:
                reached.update(nfa.transitions.get(state, {}).get(symbol, set()))
            destination = frozenset(nfa.epsilon_closure(reached))
            if destination not in seen:
                seen.add(destination)
                queue.append(destination)
                names[destination] = _subset_name(destination)
            transitions[source_name][symbol] = names[destination]
    accept = sorted(names[subset] for subset in seen if subset & nfa.accept_states)
    return {
        "states": sorted(names.values()),
        "alphabet": sorted(nfa.alphabet),
        "start_state": names[start],
        "accept_states": accept,
        "transitions": transitions,
        "subsets": {names[subset]: sorted(subset) for subset in seen},
    }


def is_deterministic(nfa: NFA) -> bool:
    """True if no epsilon moves exist and no (state, symbol) pair has more than one destination."""
    for row in nfa.transitions.values():
        for symbol, destinations in row.items():
            if symbol == EPSILON and destinations:
                return False
            if len(destinations) > 1:
                return False
    return True


def language_sample(nfa: NFA, limit: int = 63) -> list[tuple[str, bool]]:
    """Every string over the alphabet, shortest first, with whether the NFA accepts it.

    Whole lengths only: stops before a length that would push the list past `limit` strings
    (binary alphabet: all strings up to length 5).
    """
    from itertools import product
    alphabet = sorted(nfa.alphabet)
    rows: list[tuple[str, bool]] = []
    for length in range(0, 9):
        if rows and len(rows) + len(alphabet) ** length > limit:
            break
        for chars in product(alphabet, repeat=length):
            word = "".join(chars)
            rows.append((word, nfa.simulate(word, include_path=False).accepted))
    return rows


def automaton_kind(nfa: NFA) -> tuple[bool, str]:
    """Return (is_deterministic, label) comparing the machine with its subset-construction DFA."""
    dfa_states = len(nfa_to_dfa(nfa)["states"])
    if is_deterministic(nfa):
        return True, (
            f"Deterministic (DFA-style): {len(nfa.states)} states, no branching or ε-moves. "
            "Valid as an NFA, but it does not demonstrate nondeterminism."
        )
    return False, (
        f"Nondeterministic NFA: {len(nfa.states)} states "
        f"(equivalent DFA from subset construction: {dfa_states} states)."
    )


def _subset_name(subset: frozenset[str]) -> str:
    return "∅" if not subset else "{" + ",".join(sorted(subset)) + "}"


def dfa_accepts(dfa: dict[str, Any], word: str) -> bool:
    state = dfa["start_state"]
    for symbol in word:
        state = dfa["transitions"][state].get(symbol, "∅")
    return state in dfa["accept_states"]
