"""Pydantic request contracts for the NFA Studio API."""
from pydantic import BaseModel, ConfigDict, Field


class AutomatonPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    states: list[str] = Field(min_length=1, max_length=500)
    alphabet: list[str] = Field(max_length=128)
    start_state: str
    accept_states: list[str]
    transitions: dict[str, dict[str, list[str]]]


class SimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload
    input: str = Field(max_length=10000)
    include_path: bool = True


class ValidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=3, max_length=4000)


class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload


class ExplainTraceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload
    input: str = Field(max_length=10000)


class SuggestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload
    goal: str = Field(default="Improve clarity and reduce unnecessary states", min_length=3, max_length=1000)


class VerifySuggestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload
    candidate: AutomatonPayload


class PdfReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload
    input: str = Field(max_length=10000)
    title: str = Field(default="NFA Simulation Report", min_length=1, max_length=160)

