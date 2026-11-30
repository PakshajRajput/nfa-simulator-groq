"""Thin HTTP handlers for the NFA API."""
from typing import Any

from fastapi import APIRouter, HTTPException

from nfa.anim import build_frames
from nfa.benchmarks import BENCHMARKS
from nfa.core import AutomatonError

from .ai_service import compare_sample_languages, explain_automaton, explain_run, generate_verified, suggest_improvements
from .nfa_service import diagnose, to_nfa
from .report_service import create_pdf_report, png_response, svg_response
from .schemas import BatchSimulateRequest, ExplainRequest, ExplainTraceRequest, GenerateRequest, PdfReportRequest, SimulateRequest, SuggestRequest, ValidateRequest, VerifySuggestionRequest

router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "nfa-studio-api"}


@router.post("/nfa/validate")
def validate_nfa(request: ValidateRequest) -> dict[str, Any]:
    nfa = to_nfa(request.automaton)
    return {"valid": True, "automaton": nfa.to_dict(), "diagnostics": diagnose(nfa)}


@router.post("/nfa/diagnostics")
def diagnostics(request: ValidateRequest) -> dict[str, Any]:
    return {"diagnostics": diagnose(to_nfa(request.automaton))}


@router.post("/nfa/simulate")
def simulate_nfa(request: SimulateRequest) -> dict[str, Any]:
    nfa = to_nfa(request.automaton)
    try:
        result = nfa.simulate(request.input, include_path=request.include_path)
    except AutomatonError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    frames = build_frames(nfa, request.input, result)
    return {"accepted": result.accepted, "final_states": sorted(result.final_states), "trace": result.trace,
            "accepting_path": result.accepting_path,
            "frames": [{"step": frame.step, "message": frame.message, "active_states": sorted(frame.active),
                        "final": frame.final, "outcome": frame.outcome} for frame in frames]}


@router.post("/nfa/batch-simulate")
def batch_simulate(request: BatchSimulateRequest) -> dict[str, Any]:
    nfa = to_nfa(request.automaton)
    results = []
    for word in request.inputs:
        try:
            result = nfa.simulate(word, include_path=False)
        except AutomatonError as exc:
            raise HTTPException(status_code=422, detail={"input": word, "message": str(exc)}) from exc
        results.append({"input": word, "accepted": result.accepted, "final_states": sorted(result.final_states)})
    return {"results": results, "accepted_count": sum(item["accepted"] for item in results),
            "rejected_count": sum(not item["accepted"] for item in results)}


@router.post("/nfa/generate")
def generate(request: GenerateRequest) -> dict[str, Any]:
    return generate_verified(request.description)


@router.post("/nfa/explain")
def explain(request: ExplainRequest) -> dict[str, str]:
    return explain_automaton(to_nfa(request.automaton))


@router.post("/nfa/explain-trace")
def explain_simulation(request: ExplainTraceRequest) -> dict[str, str]:
    return explain_run(to_nfa(request.automaton), request.input)


@router.post("/nfa/suggest-improvements")
def suggest(request: SuggestRequest) -> dict[str, Any]:
    return suggest_improvements(to_nfa(request.automaton), request.goal)


@router.post("/nfa/verify-suggestion")
def verify_suggestion(request: VerifySuggestionRequest) -> dict[str, Any]:
    return compare_sample_languages(to_nfa(request.automaton), to_nfa(request.candidate))


@router.get("/nfa/examples")
def examples() -> list[dict[str, Any]]:
    return [{"id": case.id, "title": case.title, "description": case.description, "automaton": case.nfa.to_dict(),
             "accepted_examples": [word for word, accepted, _ in case.test_cases if accepted][:4],
             "rejected_examples": [word for word, accepted, _ in case.test_cases if not accepted][:4]}
            for case in BENCHMARKS.values() if case.id in {"Q1", "Q2", "Q3", "Q4", "Q5", "Q6"}]


@router.post("/reports/pdf")
def pdf_report(request: PdfReportRequest):
    return create_pdf_report(to_nfa(request.automaton), request.input, request.title, request.report_type,
                             request.description, request.accepted_examples, request.rejected_examples)


@router.post("/reports/svg")
def svg_report(request: ValidateRequest):
    return svg_response(to_nfa(request.automaton))


@router.post("/reports/png")
def png_report(request: ValidateRequest):
    return png_response(to_nfa(request.automaton))

