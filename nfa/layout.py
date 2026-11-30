"""Geometry for drawing an NFA: node positions and curved edges.

Pure Python and shared by the interactive animation (SVG) and the PDF report (reportlab), so both
show exactly the same picture. Coordinates use the SVG convention (y grows downwards).
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

from .core import NFA, EPSILON

RADIUS = 24.0
X_GAP = 140.0
Y_GAP = 95.0
MARGIN_X = 90.0      # leaves room for the start arrow
MARGIN_Y = 85.0      # leaves room for self-loops above the nodes

Point = tuple[float, float]


@dataclass
class EdgeGeom:
    src: str
    dst: str
    label: str
    p0: Point
    c1: Point
    c2: Point
    p1: Point
    label_pos: Point
    loop: bool = False


@dataclass
class Layout:
    width: float
    height: float
    radius: float
    nodes: dict[str, Point]
    edges: list[EdgeGeom]
    start_arrow: tuple[Point, Point]


def bezier_point(p0: Point, c1: Point, c2: Point, p1: Point, t: float) -> Point:
    mt = 1.0 - t
    return (
        mt ** 3 * p0[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t ** 3 * p1[0],
        mt ** 3 * p0[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t ** 3 * p1[1],
    )


def _toward(center: Point, target: Point, distance: float) -> Point:
    dx, dy = target[0] - center[0], target[1] - center[1]
    length = math.hypot(dx, dy) or 1.0
    return (center[0] + dx / length * distance, center[1] + dy / length * distance)


def _layers(nfa: NFA) -> list[list[str]]:
    """Breadth-first layers from the start state; unreachable states go in a final layer."""
    adjacency: dict[str, list[str]] = {state: [] for state in nfa.states}
    for state, row in nfa.transitions.items():
        if state not in adjacency:
            continue
        for symbol in sorted(row, key=lambda s: (s == EPSILON, s)):
            for target in sorted(row[symbol]):
                if target in adjacency and target not in adjacency[state]:
                    adjacency[state].append(target)
    depth = {nfa.start_state: 0}
    order = [nfa.start_state]
    queue = deque([nfa.start_state])
    while queue:
        state = queue.popleft()
        for target in adjacency[state]:
            if target not in depth:
                depth[target] = depth[state] + 1
                order.append(target)
                queue.append(target)
    extra_layer = max(depth.values()) + 1
    for state in sorted(nfa.states - set(depth)):
        depth[state] = extra_layer
        order.append(state)
    layers: dict[int, list[str]] = {}
    for state in order:
        layers.setdefault(depth[state], []).append(state)
    return [layers[key] for key in sorted(layers)]


def _edge_curve(a: Point, b: Point, bend: float, radius: float) -> tuple[Point, Point, Point, Point, Point]:
    """Cubic curve from node a to node b bent sideways by `bend` (fraction of the distance)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    dist = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / dist, dx / dist
    control = ((a[0] + b[0]) / 2 + nx * bend * dist, (a[1] + b[1]) / 2 + ny * bend * dist)
    start = _toward(a, control, radius)
    end = _toward(b, control, radius + 2)               # small gap so the arrow tip touches the ring
    c1 = (start[0] + 2 / 3 * (control[0] - start[0]), start[1] + 2 / 3 * (control[1] - start[1]))
    c2 = (end[0] + 2 / 3 * (control[0] - end[0]), end[1] + 2 / 3 * (control[1] - end[1]))
    mid = bezier_point(start, c1, c2, end, 0.5)
    sign = 1.0 if bend >= 0 else -1.0
    label = (mid[0] + nx * 13 * sign, mid[1] + ny * 13 * sign)
    return start, c1, c2, end, label


def _clearance(curve: tuple[Point, Point, Point, Point], others: list[Point]) -> float:
    """Smallest distance between sampled curve points and the other nodes."""
    if not others:
        return 1e9
    best = 1e9
    for step in range(1, 10):
        x, y = bezier_point(*curve, step / 10)
        for ox, oy in others:
            best = min(best, math.hypot(x - ox, y - oy))
    return best


def _choose_bend(a: Point, b: Point, others: list[Point], radius: float, has_reverse: bool) -> float:
    if has_reverse:
        return 0.25                                      # the two directions bow to opposite sides
    best_bend, best_score = 0.0, -1.0
    for bend in (0.0, 0.3, -0.3, 0.55, -0.55):
        start, c1, c2, end, _ = _edge_curve(a, b, bend, radius)
        score = _clearance((start, c1, c2, end), others)
        if score >= radius * 1.4:
            return bend
        if score > best_score:
            best_bend, best_score = bend, score
    return best_bend


def _loop(center: Point, radius: float) -> tuple[Point, Point, Point, Point, Point]:
    x, y = center
    start = (x - radius * 0.62, y - radius * 0.78)
    end = (x + radius * 0.62, y - radius * 0.78)
    c1 = (x - radius * 1.5, y - radius * 3.0)
    c2 = (x + radius * 1.5, y - radius * 3.0)
    top = bezier_point(start, c1, c2, end, 0.5)
    return start, c1, c2, end, (x, top[1] - 9)


def compute_layout(nfa: NFA) -> Layout:
    layers = _layers(nfa)
    widest = max(len(layer) for layer in layers)
    height = 2 * MARGIN_Y + (widest - 1) * Y_GAP
    width = MARGIN_X + (len(layers) - 1) * X_GAP + MARGIN_X * 0.7
    nodes: dict[str, Point] = {}
    for column, layer in enumerate(layers):
        for row, state in enumerate(layer):
            nodes[state] = (MARGIN_X + column * X_GAP, height / 2 + (row - (len(layer) - 1) / 2) * Y_GAP)

    symbols_by_pair: dict[tuple[str, str], list[str]] = {}
    for source in sorted(nfa.transitions):
        if source not in nodes:
            continue
        for symbol in sorted(nfa.transitions[source], key=lambda s: (s == EPSILON, s)):
            for target in sorted(nfa.transitions[source][symbol]):
                if target in nodes:
                    symbols_by_pair.setdefault((source, target), []).append(symbol)

    edges: list[EdgeGeom] = []
    for (source, target), symbols in symbols_by_pair.items():
        label = ",".join(symbols)
        if source == target:
            p0, c1, c2, p1, label_pos = _loop(nodes[source], RADIUS)
            edges.append(EdgeGeom(source, target, label, p0, c1, c2, p1, label_pos, loop=True))
            continue
        others = [pos for name, pos in nodes.items() if name not in (source, target)]
        bend = _choose_bend(nodes[source], nodes[target], others, RADIUS,
                            (target, source) in symbols_by_pair)
        p0, c1, c2, p1, label_pos = _edge_curve(nodes[source], nodes[target], bend, RADIUS)
        edges.append(EdgeGeom(source, target, label, p0, c1, c2, p1, label_pos))

    sx, sy = nodes[nfa.start_state]
    start_arrow = ((sx - RADIUS - 52, sy), (sx - RADIUS - 2, sy))
    return Layout(width, height, RADIUS, nodes, edges, start_arrow)
