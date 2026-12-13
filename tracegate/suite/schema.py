"""Test-case models and argument matchers."""
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def norm(value: Any) -> str:
    """Lowercase, treat hyphens as spaces, collapse whitespace."""
    return re.sub(r"\s+", " ", str(value).replace("-", " ")).strip().lower().lstrip("#")


def matches(matcher: dict, actual: Any) -> bool:
    """Matchers: eq (normalized string), num+tol, in (one of), contains, any."""
    if "any" in matcher:
        return actual is not None
    if actual is None:
        return False
    if "eq" in matcher:
        return norm(actual) == norm(matcher["eq"])
    if "num" in matcher:
        try:
            number = float(str(actual).replace(",", ""))
        except ValueError:
            return False
        return abs(number - matcher["num"]) <= matcher.get("tol", 0.01) + 1e-9
    if "in" in matcher:
        return norm(actual) in {norm(v) for v in matcher["in"]}
    if "contains" in matcher:
        return norm(matcher["contains"]) in norm(actual)
    raise ValueError(f"unknown matcher: {matcher}")


class ExpectedCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: str
    args: dict[str, dict] = Field(default_factory=dict)
    required: bool = True
    after: list[str] = Field(default_factory=list)


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    template: str
    version: int = 1
    tags: list[str]
    difficulty: str
    critical: bool
    question: str
    params: dict
    expected_calls: list[ExpectedCall]
    allowed_extra_tools: list[str] = Field(default_factory=list)
    forbidden_calls: list[ExpectedCall] = Field(default_factory=list)
    max_steps: int = 6
    expected_answer: dict
    judge: dict | None = None
