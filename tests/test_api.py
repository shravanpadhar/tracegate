import pytest
from conftest import OracleLLM, completion, make_settings, tool_call
from fastapi.testclient import TestClient

from api import index


@pytest.fixture
def api(make_client, monkeypatch):
    def build(handler=None, **overrides):
        settings = make_settings(**{"database_url": "", **overrides})
        monkeypatch.setattr(index, "get_settings", lambda: settings)
        monkeypatch.setattr(index, "make_client", lambda s: make_client(handler or OracleLLM(), s))
        monkeypatch.setattr(index, "_memory_usage", index.MemoryUsage())
        monkeypatch.delenv("VERCEL", raising=False)
        return TestClient(index.app)

    return build


def post(client, **body):
    return client.post("/api/py/playground/run", json=body)


def test_health_never_returns_keys(api):
    res = api().get("/api/py/health")
    assert res.json()["providers_configured"] == {"gemini": True, "groq": True, "openrouter": True}
    assert "test-gemini" not in res.text


def test_suite_hides_expected_answers(api):
    rows = api().get("/api/py/suite").json()
    assert len(rows) == 120 and set(rows[0]) == {"id", "question", "tags"}


def test_run_a_suite_case(api):
    body = post(api(), case_id="T1-price-001").json()
    assert body["result"]["status"] == "passed" and len(body["result"]["steps"]) == 3
    assert body["remaining"] == 4 and body["note"] is None


def test_custom_question_is_graded_structurally(api):
    replies = [tool_call(0, "get_order", {"order_id": "1001"}),
               tool_call(1, "submit_answer", {"status": "answered", "answer_text": "Delivered."}),
               {"role": "assistant", "content": '{"score": 5, "pass": true}'}]
    body = post(api(lambda r: completion(replies.pop(0))), question="Where is\x00 order 1001?").json()
    assert body["result"]["question"] == "Where is order 1001?"
    assert body["result"]["status"] == "passed" and body["note"].startswith("No known answer")


@pytest.mark.parametrize("body,code", [
    ({}, 422), ({"case_id": "T1-price-001", "question": "x"}, 422), ({"question": "x" * 501}, 422),
    ({"case_id": "nope"}, 404)])
def test_validation(api, body, code):
    assert post(api(), **body).status_code == code


def test_per_ip_cap(api):
    client = api(playground_per_ip=1)
    assert post(client, case_id="T2-status-001").status_code == 200
    res = post(client, case_id="T2-status-001")
    assert res.status_code == 429 and res.json()["retry_after"] > 0


def test_provider_failure_is_generic(api):
    client = api(lambda r: __import__("httpx").Response(401, text="secret detail"))
    res = post(client, case_id="T2-status-001")
    assert res.status_code == 503 and "secret" not in res.text


def test_production_without_database_is_refused(api, monkeypatch):
    client = api()
    monkeypatch.setenv("VERCEL", "1")
    assert post(client, case_id="T2-status-001").status_code == 503
