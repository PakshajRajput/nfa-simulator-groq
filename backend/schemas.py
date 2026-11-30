"""Pydantic request contracts for the NFA Studio API."""
from pydantic import BaseModel, ConfigDict, Field, model_validator


class AutomatonPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    states: list[str] = Field(min_length=1, max_length=500)
    alphabet: list[str] = Field(max_length=128)
    start_state: str
    accept_states: list[str]
    transitions: dict[str, dict[str, list[str]]]

    @model_validator(mode="after")
    def unique_definitions(self):
        if len(self.states) != len(set(self.states)):
            raise ValueError("State names must be unique.")
        if len(self.alphabet) != len(set(self.alphabet)):
            raise ValueError("Alphabet symbols must be unique.")
        if len(self.accept_states) != len(set(self.accept_states)):
            raise ValueError("Accepting states must be unique.")
        return self


class SimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload
    input: str = Field(max_length=10000)
    include_path: bool = True


class BatchSimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    automaton: AutomatonPayload
    inputs: list[str] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def bounded_inputs(self):
        if any(len(word) > 10000 for word in self.inputs):
            raise ValueError("Each test string is limited to 10000 characters.")
        return self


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
    report_type: str = Field(default="quick", pattern="^(quick|academic)$")
    description: str = Field(default="", max_length=4000)
    accepted_examples: list[str] = Field(default_factory=list, max_length=20)
    rejected_examples: list[str] = Field(default_factory=list, max_length=20)

