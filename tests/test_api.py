"""API endpoint contract checks around the Python NFA engine."""
from fastapi import HTTPException
from pydantic import ValidationError
from types import SimpleNamespace
import re
import pytest

from backend.routes import batch_simulate, examples, health, pdf_report, png_report, router, simulate_nfa, svg_report, validate_nfa, verify_suggestion
from backend.ai_service import explain_automaton, generate_verified, suggest_improvements
from backend.nfa_service import to_nfa
from backend.schemas import AutomatonPayload, BatchSimulateRequest, PdfReportRequest, SimulateRequest, ValidateRequest, VerifySuggestionRequest


def payload(transitions=None):
    return {
        "states": ["s", "f", "unused"],
        "alphabet": ["a"],
        "start_state": "s",
        "accept_states": ["f"],
        "transitions": transitions or {"s": {"ε": ["f"], "a": ["s"]}},
    }


def test_health_reports_service_status():
    assert health()["status"] == "ok"
    assert "/nfa/regex" not in {route.path for route in router.routes}


def test_ai_requires_backend_environment_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    nfa = to_nfa(AutomatonPayload(**payload()))
    with pytest.raises(HTTPException) as error:
        generate_verified("strings containing a")
    assert error.value.status_code == 503
    with pytest.raises(HTTPException) as error:
        explain_automaton(nfa)
    assert error.value.status_code == 503


def test_improvement_returns_non_destructive_sample_checked_proposal(monkeypatch):
    import backend.ai_service as ai_service

    current = to_nfa(AutomatonPayload(**payload()))
    candidate = current
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setattr(ai_service, "generate_nfa", lambda _description: SimpleNamespace(
        nfa=candidate, explanation="Keep the current compact construction.", verification_passed=True,
    ))
    proposal = suggest_improvements(current, "Use fewer states")
    assert proposal["approval_required"] is True
    assert proposal["sample_verification"]["passed"] is True
    assert proposal["sample_verification"]["formal_equivalence_proven"] is False
    assert proposal["automaton"] == current.to_dict()


def test_candidate_recheck_compares_current_and_proposed_nfas_on_bounded_samples():
    request = VerifySuggestionRequest(
        automaton=AutomatonPayload(**payload()),
        candidate=AutomatonPayload(states=["q"], alphabet=["a"], start_state="q", accept_states=[], transitions={}),
    )
    result = verify_suggestion(request)
    assert result["tested"] == 5
    assert result["passed"] is False and result["mismatch_count"] > 0
    assert result["formal_equivalence_proven"] is False
def test_example_library_only_exposes_nfa_construction_cases():
    items = examples()
    assert [item["id"] for item in items] == ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]
    assert all(item["accepted_examples"] and item["rejected_examples"] for item in items)


def test_validate_reuses_engine_and_returns_diagnostics():
    body = validate_nfa(ValidateRequest(automaton=AutomatonPayload(**payload())))
    assert body["valid"] is True
    assert body["automaton"]["transitions"]["s"]["ε"] == ["f"]
    assert {item["code"] for item in body["diagnostics"]} >= {
        "unreachable_state", "no_outgoing_transitions",
    }


def test_unused_alphabet_symbol_is_only_a_nonblocking_diagnostic():
    automaton = payload() | {"alphabet": ["a", "b"]}
    body = validate_nfa(ValidateRequest(automaton=AutomatonPayload(**automaton)))
    assert body["valid"] is True
    assert any(item["code"] == "unused_alphabet_symbol" and item["symbol"] == "b" for item in body["diagnostics"])


def test_simulation_includes_epsilon_trace_and_accepting_path():
    body = simulate_nfa(SimulateRequest(automaton=AutomatonPayload(**payload()), input="a"))
    assert body["accepted"] is True
    assert body["final_states"] == ["f", "s"]
    assert body["accepting_path"]
    assert body["frames"][-1]["outcome"] == "accepted"


def test_invalid_automaton_and_out_of_alphabet_input_are_client_errors():
    invalid = payload({"s": {"b": ["f"]}})
    with pytest.raises(HTTPException) as error:
        validate_nfa(ValidateRequest(automaton=AutomatonPayload(**invalid)))
    assert error.value.status_code == 422
    with pytest.raises(HTTPException) as error:
        simulate_nfa(SimulateRequest(automaton=AutomatonPayload(**payload()), input="b"))
    assert error.value.status_code == 422


def test_unknown_json_fields_are_rejected():
    malformed = payload() | {"positions": {"s": {"x": 1}}}
    with pytest.raises(ValidationError):
        AutomatonPayload(**malformed)


def test_duplicate_state_definitions_are_rejected():
    with pytest.raises(ValidationError, match="State names must be unique"):
        AutomatonPayload(states=["q", "q"], alphabet=[], start_state="q", accept_states=[], transitions={})


def test_batch_simulation_uses_engine_and_preserves_empty_input():
    request = BatchSimulateRequest(automaton=AutomatonPayload(**payload()), inputs=["", "a", "aa"])
    result = batch_simulate(request)
    assert [row["input"] for row in result["results"]] == ["", "a", "aa"]
    assert result["accepted_count"] + result["rejected_count"] == 3


def test_batch_simulation_rejects_invalid_symbols_with_input_context():
    with pytest.raises(HTTPException) as error:
        batch_simulate(BatchSimulateRequest(automaton=AutomatonPayload(**payload()), inputs=["a", "b"]))
    assert error.value.status_code == 422
    assert error.value.detail["input"] == "b"


def test_pdf_report_contains_result_and_download_headers():
    response = pdf_report(PdfReportRequest(automaton=AutomatonPayload(**payload()), input="a", title="Test report"))
    assert response.media_type == "application/pdf"
    assert response.headers["content-disposition"].endswith('filename="nfa-quick-report.pdf"')
    assert response.body.startswith(b"%PDF")


def test_quick_and_academic_pdf_reports_are_distinct():
    automaton = AutomatonPayload(**payload())
    quick = pdf_report(PdfReportRequest(automaton=automaton, input="a"))
    academic = pdf_report(PdfReportRequest(automaton=automaton, input="a", report_type="academic"))
    assert quick.headers["content-disposition"].endswith('filename="nfa-quick-report.pdf"')
    assert academic.headers["content-disposition"].endswith('filename="nfa-academic-report.pdf"')
    assert len(academic.body) > len(quick.body)


def test_svg_and_high_resolution_png_reports_are_exported():
    request = ValidateRequest(automaton=AutomatonPayload(**payload()))
    svg = svg_report(request)
    png = png_report(request)
    assert svg.media_type == "image/svg+xml" and b"<svg" in svg.body
    assert png.media_type == "image/png" and png.body.startswith(b"\x89PNG\r\n\x1a\n")


def test_academic_pdf_trace_tables_paginate():
    looping = {"states": ["s"], "alphabet": ["a"], "start_state": "s", "accept_states": ["s"],
               "transitions": {"s": {"a": ["s"]}}}
    response = pdf_report(PdfReportRequest(automaton=AutomatonPayload(**looping), input="a" * 700, report_type="academic"))
    assert response.body.startswith(b"%PDF")
    page_count = re.search(rb"/Count\s+(\d+)", response.body)
    assert page_count and int(page_count.group(1)) > 1
