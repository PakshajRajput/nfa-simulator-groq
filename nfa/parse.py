"""JSON load/save helpers."""
import json
from pathlib import Path
from .core import NFA


def load_nfa(path: str | Path) -> NFA:
    with open(path, "r", encoding="utf-8") as file:
        return NFA.from_dict(json.load(file))


def save_nfa(nfa: NFA, path: str | Path) -> None:
    with open(path, "w", encoding="utf-8") as file:
        json.dump(nfa.to_dict(), file, indent=2, ensure_ascii=False)
