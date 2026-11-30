"""Subset construction: convert an NFA/epsilon-NFA into an equivalent DFA.

Supports textbook state naming (A, B, C...) with explicit NFA subset mappings,
step-by-step discovery logging, formal product-automaton equivalence verification,
and bounded exhaustive testing.
"""
from __future__ import annotations
from collections import deque
import string
from typing import Any
from .core import NFA, EPSILON


def _subset_name(subset: frozenset[str]) -> str:
    """Format subset states for display."""
    return "∅" if not subset else "{" + ",".join(sorted(subset)) + "}"


def _generate_state_name(index: int, subset: frozenset[str], naming: str = "letter") -> str:
    if naming == "subset":
        return _subset_name(subset)
    if not subset:
        return "∅"
    if index < 26:
        return string.ascii_uppercase[index]
    cycle = index // 26
    char = string.ascii_uppercase[index % 26]
    return f"{char}{cycle}"


def nfa_to_dfa(nfa: NFA, naming: str = "letter") -> dict[str, Any]:
    """Convert an NFA into a DFA using subset construction.

    Args:
        nfa: Input NFA or epsilon-NFA.
        naming: 'letter' (textbook style: A, B, C...) or 'subset' ({p0}, {p0,p1}).

    Returns:
        dict containing:
            states: list of DFA state names in discovery order
            alphabet: sorted alphabet symbols
            start_state: start state name
            accept_states: list of accepting state names
            transitions: {state: {symbol: dest_state}}
            subsets: {state: list of underlying NFA states}
            steps: list of step-by-step discovery records for educational display
            subset_to_name: {frozenset: state_name}
    """
    start_closure = frozenset(nfa.epsilon_closure({nfa.start_state}))
    queue: deque[frozenset[str]] = deque([start_closure])
    seen: set[frozenset[str]] = {start_closure}

    names: dict[frozenset[str], str] = {
        start_closure: _generate_state_name(0, start_closure, naming)
    }

    transitions: dict[str, dict[str, str]] = {}
    steps: list[dict[str, Any]] = []

    state_counter = 1
    step_num = 1
    ordered_states: list[str] = [names[start_closure]]

    while queue:
        subset = queue.popleft()
        source_name = names[subset]
        transitions[source_name] = {}

        for symbol in sorted(nfa.alphabet):
            # 1. Direct moves on symbol
            direct_targets: set[str] = set()
            for state in subset:
                direct_targets.update(nfa.transitions.get(state, {}).get(symbol, set()))

            # 2. Epsilon closure of target states
            dest_closure = frozenset(nfa.epsilon_closure(direct_targets))

            is_new = dest_closure not in seen
            if is_new:
                seen.add(dest_closure)
                queue.append(dest_closure)
                dest_name = _generate_state_name(state_counter, dest_closure, naming)
                names[dest_closure] = dest_name
                ordered_states.append(dest_name)
                state_counter += 1
            else:
                dest_name = names[dest_closure]

            transitions[source_name][symbol] = dest_name

            steps.append({
                "step": step_num,
                "source_state": source_name,
                "source_subset": sorted(subset),
                "symbol": symbol,
                "direct_targets": sorted(direct_targets),
                "dest_subset": sorted(dest_closure),
                "dest_state": dest_name,
                "is_new": is_new,
            })
            step_num += 1

    accept_states = [names[s] for s in seen if s & nfa.accept_states]

    return {
        "states": ordered_states,
        "alphabet": sorted(nfa.alphabet),
        "start_state": names[start_closure],
        "accept_states": accept_states,
        "transitions": transitions,
        "subsets": {names[s]: sorted(s) for s in seen},
        "steps": steps,
        "subset_to_name": {s: names[s] for s in seen},
    }


def dfa_to_nfa(dfa: dict[str, Any]) -> NFA:
    """Convert a DFA dictionary back into an NFA object."""
    states = set(dfa["states"])
    alphabet = set(dfa["alphabet"])
    transitions = {
        state: {symbol: {dest} for symbol, dest in row.items()}
        for state, row in dfa["transitions"].items()
    }
    return NFA(
        states=states,
        alphabet=alphabet,
        transitions=transitions,
        start_state=dfa["start_state"],
        accept_states=set(dfa["accept_states"]),
    )


def are_equivalent(nfa1: NFA, nfa2: NFA) -> tuple[bool, str | None]:
    """Formally verify if two NFAs accept the identical language using product-automaton BFS.

    Returns:
        (True, None) if equivalent.
        (False, counterexample_string) if languages differ.
    """
    dfa1 = nfa_to_dfa(nfa1)
    dfa2 = nfa_to_dfa(nfa2)
    common_alphabet = sorted(nfa1.alphabet | nfa2.alphabet)

    start1 = dfa1["start_state"]
    start2 = dfa2["start_state"]

    accept1 = set(dfa1["accept_states"])
    accept2 = set(dfa2["accept_states"])

    queue: deque[tuple[str, str, str]] = deque([(start1, start2, "")])
    visited: set[tuple[str, str]] = {(start1, start2)}

    while queue:
        s1, s2, path = queue.popleft()

        in_acc1 = s1 in accept1
        in_acc2 = s2 in accept2
        if in_acc1 != in_acc2:
            return False, path

        for symbol in common_alphabet:
            next1 = dfa1["transitions"].get(s1, {}).get(symbol, "∅")
            next2 = dfa2["transitions"].get(s2, {}).get(symbol, "∅")

            pair = (next1, next2)
            if pair not in visited:
                visited.add(pair)
                queue.append((next1, next2, path + symbol))

    return True, None


def bounded_equivalence_test(nfa1: NFA, nfa2: NFA, max_length: int = 6) -> tuple[bool, str | None]:
    """Exhaustively compare two NFAs on all strings up to max_length."""
    from itertools import product
    alphabet = sorted(nfa1.alphabet | nfa2.alphabet)
    for length in range(max_length + 1):
        for chars in product(alphabet, repeat=length):
            word = "".join(chars)
            acc1 = nfa1.simulate(word, include_path=False).accepted
            acc2 = nfa2.simulate(word, include_path=False).accepted
            if acc1 != acc2:
                return False, word
    return True, None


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
    """Every string over the alphabet, shortest first, with whether the NFA accepts it."""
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


def dfa_accepts(dfa: dict[str, Any], word: str) -> bool:
    state = dfa["start_state"]
    for symbol in word:
        state = dfa["transitions"].get(state, {}).get(symbol, "∅")
    return state in dfa["accept_states"]
