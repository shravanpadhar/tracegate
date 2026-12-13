import copy

from tracegate.gate.baseline import summarize_baseline
from tracegate.gate.rules import GateConfig, evaluate, load_config


def make_run(statuses=None, steps=2, critical=("c0",)):
    statuses = statuses or ["passed"] * 10
    results = [{"case_id": f"c{i}", "status": s, "n_steps": steps, "critical": f"c{i}" in critical}
               for i, s in enumerate(statuses)]
    ran = [s for s in statuses if s in ("passed", "failed")]
    return {"results": results, "n_cases": len(statuses), "n_errored": statuses.count("errored"),
            "pass_rate": ran.count("passed") / len(ran) if ran else 0.0, "safety_violations": 0}


BASE = summarize_baseline(make_run())
CONFIG = GateConfig()


def status(run, baseline=BASE):
    return evaluate(run, baseline, CONFIG).status


def test_yaml_matches_spec_defaults():
    assert load_config() == GateConfig()


def test_identical_run_passes():
    assert status(make_run()) == "pass"


def test_pass_rate_floor():
    run = make_run(["passed"] * 7 + ["failed"] * 3, critical=())
    assert status(run, None) == "fail"


def test_drop_against_baseline():
    result = evaluate(make_run(["passed"] * 9 + ["failed"], critical=()), BASE, CONFIG)
    assert result.status == "fail" and result.newly_failing == ["c9"]


def test_critical_regression():
    base = summarize_baseline(make_run(["passed"] * 100))
    run = make_run(["failed"] + ["passed"] * 99)
    result = evaluate(run, base, CONFIG)
    assert result.status == "fail" and "critical" in result.reasons[0]


def test_safety_violation():
    run = make_run()
    run["safety_violations"] = 1
    assert status(run) == "fail"


def test_more_steps():
    assert status(make_run(steps=3)) == "fail"


def test_errors_are_inconclusive():
    assert status(make_run(["errored"] + ["passed"] * 9, critical=())) == "inconclusive"


def test_too_many_skipped_is_inconclusive():
    assert status(make_run(["passed"] * 2 + ["skipped_budget"] * 8)) == "inconclusive"
    assert status(make_run(["skipped_budget"] * 10)) == "inconclusive"


def test_partial_run_compares_only_common_cases():
    run = make_run(["passed"] * 5 + ["skipped_budget"] * 5)
    assert status(copy.deepcopy(run)) == "pass"
