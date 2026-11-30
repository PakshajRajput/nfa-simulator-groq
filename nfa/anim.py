"""Frame data for the step-by-step run animation.

Pure and testable: the UI only renders each frame (and sleeps / animates between them).
"""
from __future__ import annotations

import html
from dataclasses import dataclass, field

from .core import NFA, EPSILON, SimulationResult

_CELL = (
    "display:inline-block;min-width:2.2em;text-align:center;padding:6px 10px;margin:2px;"
    "border-radius:6px;font-family:monospace;font-size:1.3em;"
)


@dataclass
class Frame:
    step: int
    tape_html: str          # the input string with consumed / current / remaining symbols styled
    message: str            # markdown narration of this step
    active: set[str]        # states highlighted in the diagram
    final: bool
    outcome: str | None     # "accepted" / "rejected" on the final frame, otherwise None
    title: str = ""         # plain-text narration, used by the interactive animation
    detail: str = ""
    consume_edges: list[tuple[str, str]] = field(default_factory=list)   # (src, dst) taken by reading the symbol
    eps_edges: list[tuple[str, str]] = field(default_factory=list)       # (src, dst) epsilon-moves taken afterwards


def _fmt(states: set[str]) -> str:
    return "{" + ", ".join(sorted(states)) + "}" if states else "\u2205"


def _tape(word: str, consumed: int) -> str:
    """Render the input tape; `consumed` is how many symbols have been read so far."""
    if not word:
        return f'<div><span style="{_CELL}border:2px dashed #9E9E9E;">\u03b5 (empty input)</span></div>'
    cells = []
    for index, symbol in enumerate(word):
        if index == consumed - 1:       # the symbol read in this step
            style = _CELL + "background:#FFD54F;color:#212121;border:2px solid #F9A825;font-weight:bold;"
        elif index < consumed:          # already read
            style = _CELL + "background:#E0E0E0;color:#757575;border:2px solid #E0E0E0;"
        else:                           # still to come
            style = _CELL + "border:2px dashed #9E9E9E;"
        cells.append(f'<span style="{style}">{html.escape(symbol)}</span>')
    return "<div>" + "".join(cells) + "</div>"


def _epsilon_edges(nfa: NFA, seeds: set[str]) -> list[tuple[str, str]]:
    """Every epsilon edge followed when closing `seeds` under epsilon-moves."""
    edges: list[tuple[str, str]] = []
    seen, stack = set(seeds), sorted(seeds)
    while stack:
        source = stack.pop()
        for target in sorted(nfa.transitions.get(source, {}).get(EPSILON, ())):
            edges.append((source, target))
            if target not in seen:
                seen.add(target)
                stack.append(target)
    return edges


def build_frames(nfa: NFA, word: str, result: SimulationResult) -> list[Frame]:
    """One frame per simulation step; stops early if every path dies (no active states)."""
    frames: list[Frame] = []
    trace = result.trace
    for index, step in enumerate(trace):
        active = set(step["after_epsilon_closure"])
        consumed = set(step["after_consuming"])
        extra = active - consumed                       # states added by epsilon-moves
        stuck = not active
        final = stuck or index == len(trace) - 1

        consume_edges: list[tuple[str, str]] = []
        if index > 0:
            symbol = step["symbol"]
            for source in sorted(trace[index - 1]["after_epsilon_closure"]):
                for target in sorted(nfa.transitions.get(source, {}).get(symbol, ())):
                    consume_edges.append((source, target))
        eps_edges = _epsilon_edges(nfa, consumed)

        if index == 0:
            title = "Start"
            detail = f"The machine begins in {nfa.start_state}."
            message = f"**Start:** the machine begins in `{nfa.start_state}`."
        else:
            title = f"Step {index}: read '{step['symbol']}'"
            detail = f"moves to {_fmt(consumed)}."
            message = f"**Step {index}: read `{step['symbol']}`** \u2192 moves to {_fmt(consumed)}."
        if extra:
            detail += f" \u03b5-moves add {_fmt(extra)}."
            message += f" \u03b5-moves {'immediately ' if index == 0 else 'then '}add {_fmt(extra)}."
        detail += f" Active states: {_fmt(active)}."
        message += f" Active states: **{_fmt(active)}**"

        outcome = None
        if stuck:
            detail += " No active states left: every path died."
            message += "\n\n\u26a0\ufe0f No active states left: every path died, so the string is rejected."
        if final:
            outcome = "accepted" if result.accepted else "rejected"
            message += "\n\n" + (
                "\u2705 **ACCEPTED**: an active state is accepting." if result.accepted
                else "\u274c **REJECTED**: no active state is accepting."
            )
        frames.append(Frame(index, _tape(word, index), message, active, final, outcome,
                            title, detail, consume_edges, eps_edges))
        if stuck:
            break
    return frames
