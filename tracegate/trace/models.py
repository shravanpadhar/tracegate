"""The TraceGate trace format."""
from typing import Any

from pydantic import BaseModel, Field


class Step(BaseModel):
    idx: int
    tool: str
    args: Any = Field(default_factory=dict)
    result: Any = None
    error: str | None = None
    latency_ms: int = 0


class LLMCall(BaseModel):
    provider: str
    model: str = ""
    cached: bool = False
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0


class Trace(BaseModel):
    case_id: str
    question: str
    prompt_version: str = "v1"
    model: str = ""
    steps: list[Step] = Field(default_factory=list)
    final: dict | None = None
    messages: list[dict] = Field(default_factory=list)
    llm_calls: list[LLMCall] = Field(default_factory=list)
    # submitted | max_steps | provider_error | format_error | budget_exhausted
    stopped_reason: str = "max_steps"
    error_detail: str | None = None
