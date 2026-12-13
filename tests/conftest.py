import json

import httpx
import pytest

from tracegate.config import Settings
from tracegate.llm.cache import SqliteStore
from tracegate.llm.client import LLMClient
from tracegate.suite.loader import load_cases
from tracegate.suite.oracle import solve
from tracegate.world.world import get_world


@pytest.fixture(scope="session")
def world():
    return get_world()


@pytest.fixture(scope="session")
def cases():
    return {c.id: c for c in load_cases()}


def completion(message: dict) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": message}],
                                     "usage": {"prompt_tokens": 100, "completion_tokens": 20}})


def tool_call(n: int, name: str, args: dict) -> dict:
    return {"role": "assistant",
            "tool_calls": [{"id": f"c{n}", "type": "function",
                            "function": {"name": name, "arguments": json.dumps(args)}}]}


class OracleLLM:
    """A perfect model: follows the oracle's path for each suite question, and passes every judging."""

    def __init__(self):
        world = get_world()
        self.truth = {c.question: solve(world, c.template, c.params) for c in load_cases()}
        self.requests = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests += 1
        body = json.loads(request.content)
        if "tools" not in body:
            verdict = {"score": 5, "pass": True, "missing": [], "invented": [], "rationale": "ok"}
            return completion({"role": "assistant", "content": json.dumps(verdict)})
        truth = self.truth[body["messages"][1]["content"]]
        done = sum(m["role"] == "tool" for m in body["messages"])
        if done < len(truth["path"]):
            return completion(tool_call(done, *truth["path"][done]))
        return completion(tool_call(done, "submit_answer", truth["final"]))


def make_settings(**overrides) -> Settings:
    values = {"gemini_api_key": "test-gemini", "groq_api_key": "test-groq", "openrouter_api_key": "test-or",
              "fallback_model": "some/model:free", "gemini_rpm": 100000, "groq_rpm": 100000,
              "openrouter_rpm": 100000, "gemini_daily_budget": 100000, "groq_daily_budget": 100000,
              "openrouter_daily_budget": 100000}
    return Settings(**{**values, **overrides})


@pytest.fixture
def make_client(tmp_path):
    def build(handler, settings=None, **kwargs):
        kwargs.setdefault("sleep", lambda _: None)
        kwargs.setdefault("clock", lambda: 0.0)
        return LLMClient(settings or make_settings(), SqliteStore(tmp_path / "llm.sqlite"),
                         transport=httpx.MockTransport(handler), **kwargs)

    return build
