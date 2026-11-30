"""API endpoint contract checks around the Python NFA engine."""
from fastapi import HTTPException
from fastapi import HTTPException
from pydantic import ValidationError
import pytest

from backend.routes import examples, health, pdf_report, router, simulate_nfa, validate_nfa
from backend.ai_service import explain_automaton, generate_verified
from backend.nfa_service import to_nfa
from backend.schemas import AutomatonPayload, PdfReportRequest, SimulateRequest, ValidateRequest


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


def test_example_library_only_exposes_nfa_construction_cases():
    items = examples()
    assert [item["id"] for item in items] == ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]
    assert all(item["accepted_examples"] and item["rejected_examples"] for item in items)


def test_validate_reuses_engine_and_returns_diagnostics():
    body = validate_nfa(ValidateRequest(automaton=AutomatonPayload(**payload())))
    assert body["valid"] is True
    assert body["automaton"]["transitions"]["s"]["ε"] == ["f"]
    assert {item["code"] for item in body["diagnostics"]} == {"unreachable_state"}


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


def test_pdf_report_contains_result_and_download_headers():
    response = pdf_report(PdfReportRequest(automaton=AutomatonPayload(**payload()), input="a", title="Test report"))
    assert response.media_type == "application/pdf"
    assert response.headers["content-disposition"].endswith('filename="nfa-simulation-report.pdf"')
    assert response.body.startswith(b"%PDF")
