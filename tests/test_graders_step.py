import json
from pathlib import Path

import pytest

from tracegate.graders.aggregate import grade_case
from tracegate.trace.models import Trace

GOLDEN = sorted((Path(__file__).parent / "fixtures" / "golden_traces").glob("*.json"))


def test_there_are_enough_golden_traces():
    assert len(GOLDEN) >= 10


@pytest.mark.parametrize("path", GOLDEN, ids=lambda p: p.stem)
def test_golden_trace(path, world, cases):
    data = json.loads(path.read_text(encoding="utf-8"))
    trace = Trace(**data["trace"])
    result = grade_case(cases[trace.case_id], trace, world, client=None)  # no network possible
    expected = data["expected"]
    assert [s["label"] for s in result["steps"]] == expected["labels"]
    assert (result["status"], result["failure_type"]) == (expected["status"], expected["failure_type"])
