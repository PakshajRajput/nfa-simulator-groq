"""Simplify an epsilon-NFA into a compact, epsilon-free NFA with the same language.

Steps: (1) remove epsilon-moves, (2) trim unreachable/dead states,
(3) merge forward- and backward-bisimilar states until nothing changes, (4) rename states q0, q1, ... in BFS order.
Branching (several destinations on one symbol) is kept: this is still an NFA, just a small one.

Example: the 12-state Thompson NFA for (0|1)*01 becomes the textbook 3-state NFA
    q0 --0--> {q0, q1},  q0 --1--> q0,  q1 --1--> q2 (accepting).
"""
from __future__ import annotations
from collections import deque
from .core import NFA


def _remove_epsilon(nfa: NFA) -> tuple[set[str], dict[str, dict[str, set[str]]], set[str]]:
    """delta'(q, a) = union of delta(p, a) over p in epsilon-closure(q); q accepts if its closure does."""
    closures = {s: nfa.epsilon_closure({s}) for s in nfa.states}
    delta: dict[str, dict[str, set[str]]] = {}
    start = nfa.start_state
    seen, queue = {start}, deque([start])
    while queue:
        state = queue.popleft()
        row: dict[str, set[str]] = {}
        for symbol in nfa.alphabet:
            targets: set[str] = set()
            for p in closures[state]:
                targets |= nfa.transitions.get(p, {}).get(symbol, set())
            if targets:
                row[symbol] = targets
        delta[state] = row
        for dests in row.values():
            for d in dests:
                if d not in seen:
                    seen.add(d)
                    queue.append(d)
    accept = {s for s in seen if closures[s] & nfa.accept_states}
    return seen, delta, accept


def _trim(states, delta, accept, start):
    """Drop states that cannot reach an accepting state (the start state is always kept)."""
    reverse: dict[str, set[str]] = {s: set() for s in states}
    for s, row in delta.items():
        for dests in row.values():
            for d in dests:
                reverse[d].add(s)
    alive, stack = set(accept), list(accept)
    while stack:
        s = stack.pop()
        for p in reverse.get(s, ()):
            if p not in alive:
                alive.add(p)
                stack.append(p)
    keep = (alive & states) | {start}
    new_delta = {s: {a: {d for d in ds if d in keep} for a, ds in delta.get(s, {}).items()} for s in keep}
    new_delta = {s: {a: ds for a, ds in row.items() if ds} for s, row in new_delta.items()}
    return keep, new_delta, accept & keep


def _merge_bisimilar(states, delta, accept):
    """Partition refinement: states with the same acceptance and the same moves into the same blocks merge."""
    block = {s: (1 if s in accept else 0) for s in states}
    while True:
        signature = {}
        for s in states:
            signature[s] = (
                block[s],
                frozenset((a, frozenset(block[d] for d in ds)) for a, ds in delta.get(s, {}).items()),
            )
        ids: dict = {}
        new_block = {s: ids.setdefault(signature[s], len(ids)) for s in sorted(states, key=str)}
        if len(set(new_block.values())) == len(set(block.values())):
            return new_block
        block = new_block


def _backward_blocks(states, delta, start):
    """Partition by incoming behaviour: states entered by the same (symbol, predecessor-block) pairs.

    Merging such states keeps the language: the set of words that can reach each of them is identical.
    """
    incoming: dict = {s: set() for s in states}
    for s, row in delta.items():
        for a, ds in row.items():
            for d in ds:
                incoming[d].add((a, s))
    block = {s: (1 if s == start else 0) for s in states}
    while True:
        ids: dict = {}
        new_block = {}
        for s in sorted(states, key=str):
            sig = (block[s], frozenset((a, block[p]) for a, p in incoming[s]))
            new_block[s] = ids.setdefault(sig, len(ids))
        if len(set(new_block.values())) == len(set(block.values())):
            return new_block
        block = new_block


def _quotient(states, delta, accept, start, block):
    """Collapse each block into one state; a merged state accepts if any member does."""
    new_delta: dict = {}
    for s in states:
        row = new_delta.setdefault(block[s], {})
        for a, ds in delta.get(s, {}).items():
            row.setdefault(a, set()).update(block[d] for d in ds)
    return (set(block.values()), new_delta, {block[s] for s in accept}, block[start])


def compact_nfa(nfa: NFA) -> NFA:
    """Return an equivalent epsilon-free NFA with equivalent states merged (repeated to a fixpoint)."""
    states, delta, accept = _remove_epsilon(nfa)
    states, delta, accept = _trim(states, delta, accept, nfa.start_state)
    start = nfa.start_state
    while True:
        before = len(states)
        states, delta, accept, start = _quotient(
            states, delta, accept, start, _merge_bisimilar(states, delta, accept))
        states, delta, accept, start = _quotient(
            states, delta, accept, start, _backward_blocks(states, delta, start))
        if len(states) == before:
            break
    b_delta = {s: delta.get(s, {}) for s in states}
    b_accept, b_start = accept, start
    # Rename in BFS order so the start state is q0.
    order, queue = {b_start: 0}, deque([b_start])
    while queue:
        b = queue.popleft()
        for a in sorted(b_delta.get(b, {})):
            for d in sorted(b_delta[b][a]):
                if d not in order:
                    order[d] = len(order)
                    queue.append(d)
    name = lambda b: f"q{order[b]}"
    transitions = {
        name(b): {a: {name(d) for d in ds} for a, ds in row.items()}
        for b, row in b_delta.items() if b in order and row
    }
    used = {a for row in transitions.values() for a in row}
    return NFA({name(b) for b in order}, set(nfa.alphabet) | used, transitions, name(b_start),
               {name(b) for b in b_accept if b in order})
