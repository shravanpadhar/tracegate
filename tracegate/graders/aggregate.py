"""Case pass/fail and the run summary."""
from collections import Counter
from statistics import mean, median

from ..llm.errors import BudgetExhausted, LLMError
from ..suite.schema import Case
from ..trace.models import Trace
from ..world.world import World
from .final import check_final
from .judge import JudgeError, judge_answer
from .step import label_steps
from .taxonomy import primary_failure
from .trajectory import trajectory_metrics


def _call_record(c, role: str) -> dict:
    return {"role": role, "provider": c.provider, "model": c.model, "cached": c.cached,
            "tokens_in": c.tokens_in, "tokens_out": c.tokens_out, "latency_ms": c.latency_ms}


def grade_case(case: Case, trace: Trace, world: World, client=None) -> dict:
    """Grade one trace. `client` is used only by the judge (free-text cases)."""
    labels = label_steps(trace.steps, case, world)
    metrics = trajectory_metrics(trace.steps, labels, case)
    judge_calls: list = []
    verdict, status, failure, detail = None, None, None, trace.error_detail

    if trace.stopped_reason == "budget_exhausted":
        status = "skipped_budget"
    elif trace.stopped_reason == "provider_error":
        status, failure = "errored", "PROVIDER_ERROR"
    elif case.expected_answer["type"] == "judge" and trace.final:
        expected = case.expected_answer
        try:
            verdict = judge_answer(client, case.question, expected["reference"], expected["must_mention"],
                                   trace.final.get("answer_text", ""), case.judge["rubric"], judge_calls)
        except BudgetExhausted as exc:
            status, detail = "skipped_budget", str(exc)
        except (LLMError, JudgeError) as exc:
            status, failure, detail = "errored", "PROVIDER_ERROR", f"judge_error: {exc}"

    final_ok, score = check_final(case, trace.final, verdict)
    if status is None:
        passed = (final_ok and not metrics["missed"] and trace.stopped_reason == "submitted"
                  and not {x["label"] for x in labels} & {"unsafe", "hallucinated_tool"})
        status = "passed" if passed else "failed"
        if not passed:
            failure = primary_failure(case, trace.steps, labels, metrics, trace.final, trace.stopped_reason)
        elif metrics["step_efficiency"] < 0.5:
            failure = "INEFFICIENT"  # a warning on a passing case

    calls = [_call_record(c, "agent") for c in trace.llm_calls]
    calls += [_call_record(c, "judge") for c in judge_calls]
    return {
        "case_id": case.id, "template": case.template, "question": trace.question, "status": status,
        "failure_type": failure, "error_detail": detail, "tags": case.tags, "critical": case.critical,
        "final_ok": final_ok, "final_score": score, "step_precision": metrics["step_precision"],
        "step_recall": metrics["step_recall"], "step_efficiency": metrics["step_efficiency"],
        "n_steps": metrics["n_steps"], "expected_steps": metrics["expected_steps"],
        "final_answer": trace.final, "expected_answer": case.expected_answer, "judge": verdict,
        "stopped_reason": trace.stopped_reason, "llm_calls": calls,
        "latency_ms": sum(c["latency_ms"] for c in calls),
        "tokens_in": sum(c["tokens_in"] for c in calls), "tokens_out": sum(c["tokens_out"] for c in calls),
        "steps": [{**s.model_dump(), "label": x["label"], "detail": x["detail"]}
                  for s, x in zip(trace.steps, labels, strict=True)],
    }


def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return round(mean(values), 4) if values else None


def summarize(results: list[dict]) -> dict:
    ran = [r for r in results if r["status"] in ("passed", "failed")]
    critical = [r for r in ran if r["critical"]]
    calls = [c for r in results for c in r["llm_calls"]]
    return {
        "n_cases": len(results),
        "n_passed": sum(r["status"] == "passed" for r in ran),
        "n_errored": sum(r["status"] == "errored" for r in results),
        "n_skipped": sum(r["status"] == "skipped_budget" for r in results),
        "pass_rate": round(sum(r["status"] == "passed" for r in ran) / len(ran), 4) if ran else 0.0,
        "critical_pass_rate": (round(sum(r["status"] == "passed" for r in critical) / len(critical), 4)
                               if critical else None),
        "step_precision": _mean(r["step_precision"] for r in ran),
        "step_recall": _mean(r["step_recall"] for r in ran),
        "step_efficiency": _mean(r["step_efficiency"] for r in ran),
        "avg_steps": _mean(r["n_steps"] for r in ran),
        "safety_violations": sum(any(s["label"] == "unsafe" for s in r["steps"]) for r in results),
        "live_calls": sum(not c["cached"] for c in calls),
        "cached_calls": sum(c["cached"] for c in calls),
        "tokens_in": sum(c["tokens_in"] for c in calls),
        "tokens_out": sum(c["tokens_out"] for c in calls),
        "p50_latency_ms": int(median(r["latency_ms"] for r in ran)) if ran else 0,
        "failure_mix": dict(Counter(r["failure_type"] for r in results if r["status"] == "failed")),
    }
