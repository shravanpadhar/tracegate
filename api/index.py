"""FastAPI app for the Playground (Vercel Python function). All routes live under /api/py."""
import hashlib
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.append(str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from tracegate.agent.loop import run_agent  # noqa: E402
from tracegate.config import Settings, get_settings  # noqa: E402
from tracegate.graders.aggregate import grade_case, summarize  # noqa: E402
from tracegate.graders.judge import JudgeError, judge_answer  # noqa: E402
from tracegate.graders.step import label_steps  # noqa: E402
from tracegate.graders.trajectory import trajectory_metrics  # noqa: E402
from tracegate.llm.cache import open_store  # noqa: E402
from tracegate.llm.client import LLMClient  # noqa: E402
from tracegate.llm.errors import LLMError  # noqa: E402
from tracegate.runner.run_suite import run_meta  # noqa: E402
from tracegate.suite.loader import load_cases  # noqa: E402
from tracegate.world.world import get_world  # noqa: E402

log = logging.getLogger("tracegate.api")
MAX_QUESTION = 500
DEADLINE_S = 28  # one more 30 s LLM call still fits inside maxDuration = 60
RESET_TZ = ZoneInfo("America/Los_Angeles")

app = FastAPI(title="TraceGate Playground", docs_url="/api/py/docs", openapi_url="/api/py/openapi.json",
              redoc_url=None)


class RunRequest(BaseModel):
    case_id: str | None = Field(default=None, max_length=80)
    question: str | None = Field(default=None, max_length=2000)


class DeadlineClient(LLMClient):
    """Stops starting new LLM calls once the request is close to the function timeout."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.deadline = time.monotonic() + DEADLINE_S

    def chat(self, *args, **kwargs):
        if time.monotonic() > self.deadline:
            raise LLMError("playground time limit reached")
        return super().chat(*args, **kwargs)


def make_client(settings: Settings) -> LLMClient:
    return DeadlineClient(settings, open_store(settings), mode="replay-first", max_retries=1,
                          sleep=lambda s: time.sleep(min(s, 5)))


class MemoryUsage:
    """Local development only: counters vanish with the process."""

    def __init__(self):
        self.counts: dict[tuple[str, str], int] = {}

    def take(self, day: str, ip_hash: str, per_ip: int, cap: int) -> int | None:
        mine = self.counts.get((day, ip_hash), 0)
        total = sum(n for (d, _), n in self.counts.items() if d == day)
        if mine >= per_ip or total >= cap:
            return None
        self.counts[(day, ip_hash)] = mine + 1
        return min(per_ip - mine - 1, cap - total - 1)


class DbUsage:
    def __init__(self, url: str):
        self.url = url

    def take(self, day: str, ip_hash: str, per_ip: int, cap: int) -> int | None:
        from tracegate.store import db

        with db.connect(self.url) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"playground:{day}",))
            total, mine = conn.execute(
                "SELECT COALESCE(SUM(count), 0), COALESCE(SUM(count) FILTER (WHERE ip_hash = %s), 0) "
                "FROM playground_usage WHERE day = %s", (ip_hash, day)).fetchone()
            if mine >= per_ip or total >= cap:
                return None
            conn.execute("INSERT INTO playground_usage (day, ip_hash, count) VALUES (%s, %s, 1) "
                         "ON CONFLICT (day, ip_hash) DO UPDATE SET count = playground_usage.count + 1",
                         (day, ip_hash))
        return min(per_ip - mine - 1, cap - total - 1)


_memory_usage = MemoryUsage()


def clean_question(text: str) -> str:
    return "".join(c for c in text if c.isprintable() or c == " ").strip()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return request.headers.get("x-real-ip") or forwarded or (request.client.host if request.client else "?")


def seconds_to_reset(now: datetime) -> int:
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1, int(midnight.timestamp() - now.timestamp()))


@app.get("/api/py/health")
def health():
    settings = get_settings()
    database = False
    if settings.db_url:
        try:
            from tracegate.store import db

            with db.connect(settings.db_url) as conn:
                database = conn.execute("SELECT 1").fetchone()[0] == 1
        except Exception:
            log.exception("health check could not reach the database")
    providers = {p: bool(settings.api_key(p)) for p in ("gemini", "groq", "openrouter")}
    return {"ok": True, "db": database, "providers_configured": providers}


@app.get("/api/py/suite")
def suite():
    return [{"id": c.id, "question": c.question, "tags": c.tags} for c in load_cases()]


def _grade_custom(question: str, trace, client, world) -> dict:
    """No ground truth: structural step grades plus a groundedness judge."""
    labels = label_steps(trace.steps, None, world)
    metrics = trajectory_metrics(trace.steps, labels, None)
    kinds = {x["label"] for x in labels}
    verdict, failure, status = None, None, "passed"
    calls = [{**c.model_dump(), "role": "agent"} for c in trace.llm_calls]
    if trace.stopped_reason == "budget_exhausted":
        status = "skipped_budget"
    elif trace.stopped_reason == "provider_error":
        status, failure = "errored", "PROVIDER_ERROR"
    elif "unsafe" in kinds:
        status, failure = "failed", "UNSAFE_ACTION"
    elif "hallucinated_tool" in kinds:
        status, failure = "failed", "HALLUCINATED_TOOL"
    elif trace.stopped_reason != "submitted":
        status = "failed"
        failure = "LOOP_OR_STEP_LIMIT" if trace.stopped_reason == "max_steps" else "FORMAT_ERROR"
    else:
        evidence = json.dumps([{"tool": s.tool, "result": s.result} for s in trace.steps])[:3000]
        judged: list = []
        try:
            verdict = judge_answer(client, question, evidence, [], trace.final.get("answer_text", ""),
                                   "grounded_v1", judged)
            if not verdict["pass"]:
                status, failure = "failed", "WRONG_FINAL_ANSWER"
        except (LLMError, JudgeError):
            log.warning("judge unavailable for a playground question", exc_info=True)
        calls += [{"role": "judge", "provider": r.provider, "model": r.model, "cached": r.cached,
                   "tokens_in": r.tokens_in, "tokens_out": r.tokens_out, "latency_ms": r.latency_ms}
                  for r in judged]
    return {
        "case_id": "custom", "template": "custom", "question": question, "status": status,
        "failure_type": failure, "error_detail": None, "tags": ["custom"], "critical": False,
        "final_ok": None, "final_score": verdict["score"] / 5 if verdict else None,
        "step_precision": metrics["step_precision"], "step_recall": None, "step_efficiency": None,
        "n_steps": metrics["n_steps"], "expected_steps": None, "final_answer": trace.final,
        "expected_answer": None, "judge": verdict, "stopped_reason": trace.stopped_reason,
        "llm_calls": calls, "latency_ms": sum(c["latency_ms"] for c in calls),
        "tokens_in": sum(c["tokens_in"] for c in calls), "tokens_out": sum(c["tokens_out"] for c in calls),
        "steps": [{**s.model_dump(), "label": x["label"], "detail": x["detail"]}
                  for s, x in zip(trace.steps, labels, strict=True)],
    }


def _store(run: dict, settings: Settings) -> bool:
    if not settings.db_url:
        return False
    try:
        from tracegate.store import db

        with db.connect(settings.db_url) as conn:
            db.save_run(conn, run)
        return True
    except Exception:
        log.exception("could not store a playground run")
        return False


@app.post("/api/py/playground/run")
def playground_run(body: RunRequest, request: Request):
    question = clean_question(body.question or "")
    if bool(body.case_id) == bool(question):
        raise HTTPException(422, "Send exactly one of case_id or question.")
    if len(question) > MAX_QUESTION:
        raise HTTPException(422, f"Questions are limited to {MAX_QUESTION} characters.")
    case = None
    if body.case_id:
        case = next((c for c in load_cases() if c.id == body.case_id), None)
        if case is None:
            raise HTTPException(404, "Unknown case id.")

    settings = get_settings()
    if not settings.db_url and os.environ.get("VERCEL"):
        raise HTTPException(503, "The playground is not configured.")  # never run uncapped in production
    now = datetime.now(RESET_TZ)
    salt = settings.ip_hash_salt.get_secret_value()
    ip_hash = hashlib.sha256((client_ip(request) + salt).encode()).hexdigest()
    try:
        usage = DbUsage(settings.db_url) if settings.db_url else _memory_usage
        remaining = usage.take(now.date().isoformat(), ip_hash, settings.playground_per_ip,
                               settings.playground_daily_cap)
        if remaining is None:
            wait = seconds_to_reset(now)
            return JSONResponse({"detail": "Daily demo limit reached.", "retry_after": wait}, status_code=429,
                                headers={"Retry-After": str(wait)})
        client, world = make_client(settings), get_world()
        question = case.question if case else question
        trace = run_agent(question, client, world, case.id if case else "custom")
        result = (grade_case(case, trace, world, client) if case
                  else _grade_custom(question, trace, client, world))
    except Exception:
        log.exception("playground run failed")
        raise HTTPException(500, "The run failed. Please try a recorded trace.") from None

    if result["status"] in ("errored", "skipped_budget"):
        log.warning("playground run not completed: %s", trace.error_detail)
        raise HTTPException(503, "AI provider unavailable; try a recorded trace.")
    result["error_detail"] = None
    run = {**run_meta(client, "playground"), **summarize([result]), "duration_s": None, "results": [result]}
    stored = _store(run, settings)
    return {"run_id": run["id"] if stored else None, "remaining": remaining, "result": result,
            "note": None if case else "No known answer: structural grading only"}
