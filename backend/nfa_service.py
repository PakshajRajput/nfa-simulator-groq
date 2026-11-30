"""Adapters and diagnostics that keep FastAPI independent from engine details."""
from fastapi import HTTPException

from nfa.core import AutomatonError, NFA

from .schemas import AutomatonPayload


def to_nfa(payload: AutomatonPayload) -> NFA:
    try:
        return NFA.from_dict(payload.model_dump())
    except AutomatonError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def diagnose(nfa: NFA) -> list[dict[str, str]]:
    reachable = nfa.epsilon_closure({nfa.start_state})
    frontier = list(reachable)
    while frontier:
        state = frontier.pop()
        for destinations in nfa.transitions.get(state, {}).values():
            for destination in destinations:
                if destination not in reachable:
                    reachable.add(destination)
                    frontier.append(destination)

    reverse = {state: set() for state in nfa.states}
    for source, row in nfa.transitions.items():
        for destinations in row.values():
            for destination in destinations:
                reverse[destination].add(source)
    productive = set(nfa.accept_states)
    frontier = list(productive)
    while frontier:
        state = frontier.pop()
        for predecessor in reverse[state]:
            if predecessor not in productive:
                productive.add(predecessor)
                frontier.append(predecessor)

    diagnostics: list[dict[str, str]] = []
    for state in sorted(nfa.states - reachable):
        diagnostics.append({"code": "unreachable_state", "severity": "warning", "state": state,
                            "message": f"State {state!r} cannot be reached from the start state."})
    for state in sorted(reachable - productive):
        diagnostics.append({"code": "dead_state", "severity": "info", "state": state,
                            "message": f"State {state!r} cannot reach an accepting state."})
    if not nfa.accept_states:
        diagnostics.append({"code": "no_accept_states", "severity": "warning", "message": "This NFA has no accepting states."})
    for state in sorted(nfa.states):
        if not nfa.transitions.get(state):
            diagnostics.append({"code": "no_outgoing_transitions", "severity": "info", "state": state,
                                "message": f"State {state!r} has no outgoing transitions."})
    used_symbols = {symbol for row in nfa.transitions.values() for symbol in row if symbol != "ε"}
    for symbol in sorted(nfa.alphabet - used_symbols):
        diagnostics.append({"code": "unused_alphabet_symbol", "severity": "info", "symbol": symbol,
                            "message": f"Alphabet symbol {symbol!r} is not used by any transition."})
    return diagnostics

