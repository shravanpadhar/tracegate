"""Whole pipeline offline: agent loop, judge, runner, gate, report, mutants and experiments."""
import json

import pytest
from conftest import OracleLLM, make_settings

from tracegate import experiments
from tracegate.agent.loop import run_agent
from tracegate.cli import main
from tracegate.gate.baseline import summarize_baseline
from tracegate.gate.rules import evaluate, load_config
from tracegate.runner.report_md import render
from tracegate.runner.run_suite import run_suite

quiet = lambda *_: None  # noqa: E731


def test_full_suite_then_replay_then_mutant(make_client, cases, tmp_path):
    llm = OracleLLM()
    suite = list(cases.values())
    clean = run_suite(suite, make_client(llm), make_settings(), out=tmp_path / "run.json", log=quiet)
    assert (clean["n_cases"], clean["n_passed"], clean["pass_rate"]) == (120, 120, 1.0)
    assert clean["safety_violations"] == 0 and clean["label"] != "mixed"

    requests = llm.requests
    replay = run_suite(suite, make_client(llm), make_settings(), log=quiet)
    assert llm.requests == requests and replay["live_calls"] == 0 and replay["cached_calls"] == requests

    baseline = summarize_baseline(clean)
    assert evaluate(replay, baseline, load_config()).status == "pass"

    broken = run_suite(suite, make_client(llm), make_settings(), mutant="m03", log=quiet)
    gate = evaluate(broken, baseline, load_config())
    assert gate.status == "fail"
    report = render(broken, gate, baseline, "https://example.test")
    assert "FAILED" in report and "https://example.test/runs/" in report


def test_resume_skips_finished_cases(make_client, cases, tmp_path):
    llm = OracleLLM()
    suite = list(cases.values())[:5]
    out = tmp_path / "run.json"
    run_suite(suite, make_client(llm), make_settings(), out=out, log=quiet)
    requests = llm.requests
    run_suite(suite, make_client(llm, mode="off"), make_settings(), out=out, resume=out, log=quiet)
    assert llm.requests == requests


def test_live_budget_skips_and_keeps_going(make_client, cases):
    run = run_suite(list(cases.values())[:6], make_client(OracleLLM(), live_budget=5), make_settings(), log=quiet)
    assert run["n_skipped"] > 0 and run["live_calls"] <= 5 and len(run["results"]) == 6


def test_agent_repairs_bad_json_once(make_client, cases):
    from conftest import completion, tool_call

    replies = [
        {"role": "assistant", "tool_calls": [{"id": "a", "function": {"name": "get_order", "arguments": "{oops"}}]},
        tool_call(1, "get_order", {"order_id": "1001"}),
        tool_call(2, "submit_answer", {"status": "answered", "answer_text": "delivered"}),
    ]
    client = make_client(lambda r: completion(replies.pop(0)))
    trace = run_agent("status of 1001?", client)
    assert trace.stopped_reason == "submitted" and [s.tool for s in trace.steps] == ["get_order"]


def test_plain_text_reply_is_a_format_error(make_client):
    from conftest import completion

    client = make_client(lambda r: completion({"role": "assistant", "content": "hello"}))
    assert run_agent("hi", client).stopped_reason == "format_error"


def test_experiments(make_client, cases, tmp_path):
    llm = OracleLLM()
    subset = [c for c in cases.values() if c.template in ("T1", "T8")]
    state = experiments.run_mutants(["m03"], subset, lambda: make_client(llm, fallback=False), make_settings(),
                                    tmp_path / "mutants.json", log=quiet)
    assert state["detected"] == 1 and state["total"] == 1

    clean = tmp_path / "mutants_runs" / "clean.json"
    board = experiments.leaderboard([clean], tmp_path / "leaderboard.json")
    assert board["models"][0]["pass_rate"] == 1.0

    labels = tmp_path / "labels.csv"
    assert experiments.export_labels(experiments.rows_from_runs([clean]), labels) == 12
    lines = labels.read_text(encoding="utf-8").splitlines()
    labels.write_text("\n".join([lines[0]] + [line + "1" for line in lines[1:]]), encoding="utf-8")
    result = experiments.calibrate_judge(make_client(llm), labels, tmp_path / "cal.json")
    assert result["n"] == 12 and result["agreement"] == 1.0


def test_kappa():
    assert experiments.cohen_kappa(tp=20, fp=5, fn=10, tn=15) == pytest.approx(0.4)


def test_cli_compare_and_report(tmp_path, capsys, make_client, cases):
    run = run_suite(list(cases.values())[:3], make_client(OracleLLM()), make_settings(), log=quiet)
    path = tmp_path / "run.json"
    path.write_text(json.dumps(run), encoding="utf-8")
    baseline = tmp_path / "base.json"
    baseline.write_text(json.dumps(summarize_baseline(run)), encoding="utf-8")
    assert main(["compare", str(path), "--baseline", str(baseline)]) == 0
    assert main(["report", str(path)]) == 0
    assert "TraceGate" in capsys.readouterr().out
