"""Backend-only Groq boundary for the existing injectable NFA assistant."""
import os
from typing import Any

from fastapi import HTTPException

from nfa.core import NFA
from nfa.llm import GenerationError, explain_nfa, explain_trace, generate_nfa


def _require_backend_key() -> None:
    # Check before entering the legacy helper, whose Streamlit fallback is retained
    # for the existing Streamlit application during migration.
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail="AI assistance is unavailable. Configure GROQ_API_KEY on the backend.")


def generate_verified(description: str) -> dict[str, Any]:
    _require_backend_key()
    try:
        result = generate_nfa(description)
    except GenerationError as exc:
        raise HTTPException(status_code=502, detail={"message": "NFA generation did not pass verification.", "attempts": exc.attempt_log}) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="NFA generation is unavailable. Check the backend Groq configuration.") from exc
    return {"automaton": result.nfa.to_dict(), "explanation": result.explanation,
            "accepted_examples": result.accepted_examples, "rejected_examples": result.rejected_examples,
            "verification_passed": result.verification_passed, "attempt_log": result.attempt_log,
            "smallest_accepted_string": result.smallest_accepted_string, "intuition": result.intuition,
            "state_roles": result.state_roles, "nondeterminism_explanation": result.nondeterminism_explanation}


def explain_automaton(nfa: NFA) -> dict[str, str]:
    _require_backend_key()
    try:
        return {"explanation": explain_nfa(nfa)}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="NFA explanation is unavailable. Check the backend Groq configuration.") from exc


def explain_run(nfa: NFA, word: str) -> dict[str, str]:
    _require_backend_key()
    try:
        return {"explanation": explain_trace(nfa.simulate(word))}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Trace explanation is unavailable. Check the backend Groq configuration.") from exc
