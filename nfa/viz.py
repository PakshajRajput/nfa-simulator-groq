"""Graphviz DOT generation for NFA and DFA diagrams."""
from __future__ import annotations
from typing import Any
from .core import NFA, EPSILON


def nfa_to_dot(
    nfa: NFA,
    active_states: set[str] | None = None,
    title: str | None = None,
    outcome: str | None = None,
) -> str:
    """Generate Graphviz DOT representation of an NFA or epsilon-NFA."""
    active_states = active_states or set()
    lines = [
        "digraph NFA {",
        '  rankdir="LR";',
        '  graph [bgcolor="transparent", fontname="Inter,Helvetica,Arial", pad="0.2"];',
        '  node [fontname="Inter,Helvetica,Arial", shape="circle", fontsize=12, fontweight="bold"];',
        '  edge [fontname="JetBrains Mono,Consolas,Helvetica", fontsize=11, color="#64748B", fontcolor="#334155", penwidth=1.6];',
    ]
    if title:
        lines.append(f'  label="{_q(title)}";')
        lines.append('  labelloc="t";')

    lines.extend([
        '  __start [shape=point, width=0.12, color="#4F46E5", label=""];',
        f'  __start -> "{_q(nfa.start_state)}" [color="#4F46E5", penwidth=2.0];',
    ])

    for state in sorted(nfa.states):
        shape = "doublecircle" if state in nfa.accept_states else "circle"
        if state in active_states:
            # Indigo while running; on the final frame accepting states turn emerald, a rejected run turns rose.
            if outcome == "accepted" and state in nfa.accept_states:
                fill, edge = "#A5D6A7", "#059669"
            elif outcome == "rejected":
                fill, edge = "#EF9A9A", "#DC2626"
            else:
                fill, edge = "#90CAF9", "#4F46E5"
            style = f', style="filled", fillcolor="{fill}", color="{edge}", fontcolor="#0F172A", penwidth=2.5'
        elif state in nfa.accept_states:
            style = ', style="filled", fillcolor="#CCFBF1", color="#0D9488", fontcolor="#0F172A", penwidth=2.0'
        elif state == nfa.start_state:
            style = ', style="filled", fillcolor="#EEF2FF", color="#4F46E5", fontcolor="#0F172A", penwidth=2.0'
        else:
            style = ', style="filled", fillcolor="#FFFFFF", color="#475569", fontcolor="#1E293B", penwidth=1.6'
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


def dfa_to_dot(
    dfa: dict[str, Any],
    show_subsets: bool = True,
    active_states: set[str] | None = None,
    title: str | None = None,
) -> str:
    """Generate Graphviz DOT representation of a DFA produced by subset construction."""
    active_states = active_states or set()
    lines = [
        "digraph DFA {",
        '  rankdir="LR";',
        '  graph [bgcolor="transparent", fontname="Helvetica"];',
        '  node [fontname="Helvetica", shape="circle", fontsize=11];',
        '  edge [fontname="Helvetica", fontsize=11];',
    ]
    if title:
        lines.append(f'  label="{_q(title)}";')
        lines.append('  labelloc="t";')

    start = dfa.get("start_state", "A")
    lines.extend([
        '  __start [shape=point, width=0.1, label=""];',
        f'  __start -> "{_q(start)}" [penwidth=1.5];',
    ])

    subsets = dfa.get("subsets", {})
    accept_set = set(dfa.get("accept_states", []))

    for state in dfa.get("states", []):
        shape = "doublecircle" if state in accept_set else "circle"
        
        subset_list = subsets.get(state, [])
        subset_str = "∅" if not subset_list else "{" + ",".join(subset_list) + "}"
        node_label = f"{state}\n{subset_str}" if show_subsets else state

        if state in active_states:
            style = ', style="filled", fillcolor="#A5D6A7", color="#2E7D32", penwidth=2.5'
        elif state in accept_set:
            style = ', style="filled", fillcolor="#FFF3E0", color="#E65100", penwidth=1.8'
        else:
            style = ', style="filled", fillcolor="#F8F9FA", color="#424242", penwidth=1.5'

        lines.append(f'  "{_q(state)}" [shape={shape}, label="{_q(node_label)}"{style}];')

    labels: dict[tuple[str, str], list[str]] = {}
    for source, row in dfa.get("transitions", {}).items():
        for symbol, dest in row.items():
            labels.setdefault((source, dest), []).append(symbol)

    for (source, dest), symbols in sorted(labels.items()):
        label = ", ".join(sorted(symbols))
        lines.append(f'  "{_q(source)}" -> "{_q(dest)}" [label="{_q(label)}"];')

    lines.append("}")
    return "\n".join(lines)


def _q(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')
