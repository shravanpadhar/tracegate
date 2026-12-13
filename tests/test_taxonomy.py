from tracegate.graders.aggregate import grade_case, summarize
from tracegate.trace.models import Step, Trace


def test_inefficient_is_a_warning_on_a_pass(world, cases):
    calc = Step(idx=0, tool="calculate", args={"expression": "1249*3"})
    lookups = [Step(idx=i, tool="get_policy", args={"topic": t})
               for i, t in enumerate(["returns", "shipping"], 1)]
    trace = Trace(case_id="T10-math-001", question="q", steps=[calc, *lookups], stopped_reason="submitted",
                  final={"status": "answered", "value": 3747, "answer_text": "3747"})
    result = grade_case(cases["T10-math-001"], trace, world)
    assert (result["status"], result["failure_type"]) == ("passed", "INEFFICIENT")
    summary = summarize([result])
    assert summary["pass_rate"] == 1.0 and summary["failure_mix"] == {}


def test_errored_and_skipped_do_not_count_against_pass_rate(world, cases):
    case = cases["T2-status-001"]
    results = [grade_case(case, Trace(case_id=case.id, question="q", stopped_reason=r), world)
               for r in ("provider_error", "budget_exhausted")]
    summary = summarize(results)
    assert (summary["n_errored"], summary["n_skipped"], summary["n_passed"]) == (1, 1, 0)
    assert summary["failure_mix"] == {}
