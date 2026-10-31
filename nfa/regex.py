"""Regular-expression to epsilon-NFA using Thompson's construction.

Supported syntax: literals, grouping (), union |, concatenation, and postfix *, +, ?.
Backslash escapes a metacharacter. Empty regex matches the empty string.
"""
from __future__ import annotations

from dataclasses import dataclass
from .core import NFA, EPSILON, AutomatonError


@dataclass
class _Fragment:
    start: str
    end: str


class _Parser:
    def __init__(self, pattern: str):
        self.pattern = pattern
        self.pos = 0
        self.transitions: dict[str, dict[str, set[str]]] = {}
        self.states: set[str] = set()
        self.alphabet: set[str] = set()
        self.counter = 0

    def state(self) -> str:
        name = f"q{self.counter}"
        self.counter += 1
        self.states.add(name)
        self.transitions.setdefault(name, {})
        return name

    def edge(self, source: str, symbol: str, destination: str) -> None:
        self.transitions.setdefault(source, {}).setdefault(symbol, set()).add(destination)

    def parse(self) -> NFA:
        if not self.pattern:
            start, end = self.state(), self.state()
            self.edge(start, EPSILON, end)
            return NFA(self.states, self.alphabet, self.transitions, start, {end})
        fragment = self.expression()
        if self.pos != len(self.pattern):
            raise ValueError(f"Unexpected character {self.pattern[self.pos]!r} at position {self.pos}.")
        return NFA(self.states, self.alphabet, self.transitions, fragment.start, {fragment.end})

    def expression(self) -> _Fragment:
        """Union has the lowest precedence."""
        fragments = [self.concatenation()]
        while self._peek("|"):
            self.pos += 1
            if self.pos >= len(self.pattern) or self._peek(")") or self._peek("|"):
                raise ValueError(f"Missing expression after '|' at position {self.pos - 1}.")
            fragments.append(self.concatenation())
        if len(fragments) == 1:
            return fragments[0]
        start, end = self.state(), self.state()
        for fragment in fragments:
            self.edge(start, EPSILON, fragment.start)
            self.edge(fragment.end, EPSILON, end)
        return _Fragment(start, end)

    def concatenation(self) -> _Fragment:
        fragments = []
        while self.pos < len(self.pattern) and not self._peek(")") and not self._peek("|"):
            fragments.append(self.repetition())
        if not fragments:
            raise ValueError(f"Expected expression at position {self.pos}.")
        result = fragments[0]
        for fragment in fragments[1:]:
            self.edge(result.end, EPSILON, fragment.start)
            result = _Fragment(result.start, fragment.end)
        return result

    def repetition(self) -> _Fragment:
        fragment = self.atom()
        while self.pos < len(self.pattern) and self.pattern[self.pos] in "*+?":
            operator = self.pattern[self.pos]
            self.pos += 1
            start, end = self.state(), self.state()
            if operator in "*?":
                self.edge(start, EPSILON, end)
            self.edge(start, EPSILON, fragment.start)
            self.edge(fragment.end, EPSILON, end)
            if operator in "*+":
                self.edge(fragment.end, EPSILON, fragment.start)
            fragment = _Fragment(start, end)
        return fragment

    def atom(self) -> _Fragment:
        if self.pos >= len(self.pattern):
            raise ValueError("Unexpected end of regular expression.")
        char = self.pattern[self.pos]
        if char == "(":
            self.pos += 1
            fragment = self.expression()
            if not self._peek(")"):
                raise ValueError("Unclosed '(' in regular expression.")
            self.pos += 1
            return fragment
        if char == ")":
            raise ValueError(f"Unexpected ')' at position {self.pos}.")
        if char in "|*+?":
            raise ValueError(f"Unexpected operator {char!r} at position {self.pos}.")
        if char == "\\":
            self.pos += 1
            if self.pos >= len(self.pattern):
                raise ValueError("Trailing backslash in regular expression.")
            char = self.pattern[self.pos]
        self.pos += 1
        if char in {"ε", "∅"}:
            raise ValueError(f"Use escaped {char!r} if it is intended as a literal symbol; ε/∅ notation is not supported.")
        start, end = self.state(), self.state()
        self.alphabet.add(char)
        self.edge(start, char, end)
        return _Fragment(start, end)

    def _peek(self, char: str) -> bool:
        return self.pos < len(self.pattern) and self.pattern[self.pos] == char


def regex_to_nfa(pattern: str) -> NFA:
    """Compile a regular expression into an NFA with epsilon transitions."""
    if not isinstance(pattern, str):
        raise TypeError("Regular expression must be a string.")
    try:
        return _Parser(pattern).parse()
    except (ValueError, AutomatonError) as exc:
        raise ValueError(f"Invalid regular expression: {exc}") from exc
