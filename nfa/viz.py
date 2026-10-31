"""Graphviz DOT generation for NFA and DFA diagrams."""
from __future__ import annotations
from .core import NFA, EPSILON


def nfa_to_dot(nfa: NFA, active_states: set[str] | None = None) -> str:
    active_states = active_states or set()
    lines = [
        "digraph NFA {", '  rankdir="LR";', '  graph [bgcolor="transparent"];',
        '  node [fontname="Arial"];', '  edge [fontname="Arial"];',
        '  __start [shape=point, label=""];',
        f'  __start -> "{_q(nfa.start_state)}";'
    ]
    for state in sorted(nfa.states):
        shape = "doublecircle" if state in nfa.accept_states else "circle"
        style = ', style="filled", fillcolor="lightblue"' if state in active_states else ""
        lines.append(f'  "{_q(state)}" [shape={shape}{style}];')
    labels: dict[tuple[str, str], list[str]] = {}
    for source, row in nfa.transitions.items():
        for symbol, destinations in row.items():
            for dest in destinations:
                labels.setdefault((source, dest), []).append(symbol)
    for (source, dest), symbols in sorted(labels.items()):
        label = ", ".join(sorted(symbols))
        lines.append(f'  "{_q(source)}" -> "{_q(dest)}" [label="{_q(label)}"];')
    lines.append("}")
    return "\n".join(lines)


def _q(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')
