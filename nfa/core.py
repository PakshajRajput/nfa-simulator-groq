"""Deterministic, dependency-light NFA and epsilon-NFA engine."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any

EPSILON = "ε"


class AutomatonError(ValueError):
    """Raised when an automaton specification is invalid."""


@dataclass
class SimulationResult:
    accepted: bool
    final_states: set[str]
    trace: list[dict[str, Any]]
    accepting_path: list[dict[str, str]] | None = None


class NFA:
    """NFA with one start state and optional epsilon transitions."""

    def __init__(
        self,
        states: set[str],
        alphabet: set[str],
        transitions: dict[str, dict[str, set[str]]],
        start_state: str,
        accept_states: set[str],
    ) -> None:
        self.states = set(states)
        self.alphabet = set(alphabet)
        self.transitions = {
            state: {symbol: set(destinations) for symbol, destinations in row.items()}
            for state, row in transitions.items()
        }
        self.start_state = start_state
        self.accept_states = set(accept_states)
        self.validate()

    def validate(self) -> None:
        if not self.states:
            raise AutomatonError("At least one state is required.")
        if any(not isinstance(s, str) or not s.strip() for s in self.states):
            raise AutomatonError("State names must be non-empty strings.")
        if not isinstance(self.start_state, str) or self.start_state not in self.states:
            raise AutomatonError(f"Start state {self.start_state!r} is not in the states list.")
        unknown_accept = self.accept_states - self.states
        if unknown_accept:
            raise AutomatonError(f"Unknown accept state(s): {sorted(unknown_accept)}.")
        if EPSILON in self.alphabet or "" in self.alphabet:
            raise AutomatonError("Epsilon is not an input alphabet symbol; use ε transitions separately.")
        if any(not isinstance(a, str) or len(a) != 1 for a in self.alphabet):
            raise AutomatonError("This simulator expects each alphabet symbol to be one character.")
        unknown_sources = set(self.transitions) - self.states
        if unknown_sources:
            raise AutomatonError(f"Unknown transition source(s): {sorted(unknown_sources)}.")
        for source, row in self.transitions.items():
            for symbol, destinations in row.items():
                if symbol != EPSILON and symbol not in self.alphabet:
                    raise AutomatonError(f"Unknown transition symbol {symbol!r} from state {source!r}.")
                unknown_destinations = set(destinations) - self.states
                if unknown_destinations:
                    raise AutomatonError(
                        f"Transition from {source!r} on {symbol!r} references unknown state(s): "
                        f"{sorted(unknown_destinations)}."
                    )

    def epsilon_closure(self, states: set[str]) -> set[str]:
        """Return all states reachable through zero or more epsilon transitions."""
        if not states <= self.states:
            raise AutomatonError(f"Closure requested for unknown state(s): {sorted(states - self.states)}.")
        closure = set(states)
        stack = list(states)
        while stack:
            state = stack.pop()
            for destination in self.transitions.get(state, {}).get(EPSILON, set()):
                if destination not in closure:
                    closure.add(destination)
                    stack.append(destination)
        return closure

    def simulate(self, input_string: str, include_path: bool = True) -> SimulationResult:
        """Simulate input, returning trace data and optionally one accepting path."""
        invalid = sorted(set(input_string) - self.alphabet)
        if invalid:
            raise AutomatonError(f"Input contains symbol(s) outside the alphabet: {invalid}.")
        current = self.epsilon_closure({self.start_state})
        trace: list[dict[str, Any]] = [{
            "step": 0, "symbol": "START", "before_epsilon_closure": [],
            "after_consuming": [self.start_state], "after_epsilon_closure": sorted(current),
        }]
        # Keep a predecessor graph for one accepting path, including epsilon moves.
        predecessors: dict[tuple[int, str], tuple[int, str, str] | None] = {}
        for state in current:
            predecessors[(0, state)] = None
        # Layer 0 includes epsilon reachability; recover an accepting path via a separate BFS later.
        for index, symbol in enumerate(input_string, start=1):
            before = set(current)
            consumed: set[str] = set()
            for state in before:
                consumed.update(self.transitions.get(state, {}).get(symbol, set()))
            after = self.epsilon_closure(consumed)
            trace.append({
                "step": index, "symbol": symbol,
                "before_epsilon_closure": sorted(before),
                "after_consuming": sorted(consumed),
                "after_epsilon_closure": sorted(after),
            })
            current = after
        accepted = bool(current & self.accept_states)
        path = self._find_accepting_path(input_string) if accepted and include_path else None
        return SimulationResult(accepted, current, trace, path)

    def _find_accepting_path(self, word: str) -> list[dict[str, str]] | None:
        """BFS over (input-position, state) finds one accepting path, including epsilon edges."""
        from collections import deque
        start = (0, self.start_state)
        queue = deque([start])
        parent: dict[tuple[int, str], tuple[tuple[int, str], str] | None] = {start: None}
        goal = None
        while queue:
            position, state = queue.popleft()
            if position == len(word) and state in self.accept_states:
                goal = (position, state)
                break
            edges: list[tuple[int, str, str]] = []
            for dest in self.transitions.get(state, {}).get(EPSILON, set()):
                edges.append((position, dest, EPSILON))
            if position < len(word):
                for dest in self.transitions.get(state, {}).get(word[position], set()):
                    edges.append((position + 1, dest, word[position]))
            for next_position, dest, symbol in edges:
                node = (next_position, dest)
                if node not in parent:
                    parent[node] = ((position, state), symbol)
                    queue.append(node)
        if goal is None:
            return None
        reversed_path = []
        node = goal
        while parent[node] is not None:
            previous, symbol = parent[node]  # type: ignore[misc]
            reversed_path.append({
                "from": previous[1], "symbol": symbol, "to": node[1],
                "input_position": str(node[0]),
            })
            node = previous
        reversed_path.reverse()
        return reversed_path

    def to_dict(self) -> dict[str, Any]:
        return {
            "states": sorted(self.states),
            "alphabet": sorted(self.alphabet),
            "start_state": self.start_state,
            "accept_states": sorted(self.accept_states),
            "transitions": {
                state: {symbol: sorted(destinations) for symbol, destinations in sorted(row.items())}
                for state, row in sorted(self.transitions.items())
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "NFA":
        try:
            states = set(data["states"])
            alphabet = set(data["alphabet"])
            transitions = {
                state: {symbol: set(destinations) for symbol, destinations in row.items()}
                for state, row in data["transitions"].items()
            }
            return cls(states, alphabet, transitions, data["start_state"], set(data["accept_states"]))
        except (KeyError, TypeError, AttributeError) as exc:
            raise AutomatonError(f"Invalid automaton JSON structure: {exc}") from exc
