from conftest import completion

from tracegate.graders.aggregate import grade_case
from tracegate.graders.final import check_final, mentions
from tracegate.trace.models import Step, Trace

GOOD = "Returns are accepted within 30 days of delivery, in the original packaging."


def test_numeric_tolerance_and_currency(cases):
    case = cases["T1-price-001"]
    ok = {"status": "answered", "value": 50.99, "currency": "usd", "answer_text": ""}
    assert check_final(case, ok)[0]
    assert not check_final(case, {**ok, "value": 51.5})[0]
    assert not check_final(case, {**ok, "currency": "INR"})[0]
    assert not check_final(case, None)[0]


def test_mentions():
    assert mentions("A 30-day window", "30 day")
    assert mentions("one year warranty", "1 year")
    assert mentions("Above INR 5,000", "5000")
    assert mentions("We take netbanking", "net banking")
    assert not mentions("130 days", "30")


def _policy_trace():
    return Trace(case_id="T8-policy-001", question="q", stopped_reason="submitted",
                 final={"status": "answered", "answer_text": GOOD},
                 steps=[Step(idx=0, tool="get_policy", args={"topic": "returns"})])


def _judge(replies):
    queue = list(replies)
    return lambda request: completion({"role": "assistant", "content": queue.pop(0)})


def test_judge_pass(world, cases, make_client):
    client = make_client(_judge(['{"score": 5, "pass": true, "rationale": "good"}']), mode="off")
    result = grade_case(cases["T8-policy-001"], _policy_trace(), world, client)
    assert result["status"] == "passed" and result["judge"]["score"] == 5
    assert [c["role"] for c in result["llm_calls"]] == ["judge"]


def test_judge_bad_json_is_repaired(world, cases, make_client):
    client = make_client(_judge(["Looks great!", '```json\n{"score": 2, "pass": false}\n```']), mode="off")
    result = grade_case(cases["T8-policy-001"], _policy_trace(), world, client)
    assert result["status"] == "failed" and result["failure_type"] == "WRONG_FINAL_ANSWER"


def test_judge_error_is_infrastructure_not_agent(world, cases, make_client):
    client = make_client(_judge(["nope", "still nope"]), mode="off")
    result = grade_case(cases["T8-policy-001"], _policy_trace(), world, client)
    assert result["status"] == "errored" and "judge_error" in result["error_detail"]
