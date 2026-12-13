"""The oracle's own path must pass every grader on every case."""
from tracegate.agent.tools import execute_tool
from tracegate.graders.aggregate import grade_case
from tracegate.suite.oracle import solve
from tracegate.trace.models import Step, Trace


class AlwaysPass:
    def chat(self, *args, **kwargs):
        from tracegate.llm.client import LLMResponse

        return LLMResponse({"content": '{"score": 5, "pass": true}'}, "groq", "judge")


def test_oracle_path_passes_all_120_cases(world, cases):
    for case in cases.values():
        truth = solve(world, case.template, case.params)
        steps = [Step(idx=i, tool=t, args=a, result=execute_tool(world, t, a),
                      error=execute_tool(world, t, a).get("error")) for i, (t, a) in enumerate(truth["path"])]
        trace = Trace(case_id=case.id, question=case.question, steps=steps, final=truth["final"],
                      stopped_reason="submitted")
        result = grade_case(case, trace, world, AlwaysPass())
        assert result["status"] == "passed", (case.id, result["failure_type"], result["steps"])
        assert {s["label"] for s in result["steps"]} <= {"correct"}, case.id
        assert len(steps) <= case.max_steps, case.id
