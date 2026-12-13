"""Per-case trajectory metrics: alignment totals, precision/recall, efficiency, loops."""
import json
from collections import Counter

from ..suite.schema import Case
from ..trace.models import Step


def trajectory_metrics(steps: list[Step], labels: list[dict], case: Case | None) -> dict:
    actual = len(steps)
    repeats = Counter(f"{s.tool}:{json.dumps(s.args, sort_keys=True)}" for s in steps)
    precision = sum(x["label"] == "correct" for x in labels) / actual if actual else None
    out = {"n_steps": actual, "step_precision": precision, "step_recall": None, "step_efficiency": None,
           "expected_steps": None, "loop": any(n >= 3 for n in repeats.values()), "missed": []}
    if not case:
        return out
    matched = {x["matched"] for x in labels if x["matched"] is not None}
    required = [(n, c) for n, c in enumerate(case.expected_calls) if c.required]
    out["missed"] = [c.tool for n, c in required if n not in matched]
    out["expected_steps"] = len(required)
    out["step_recall"] = 1 - len(out["missed"]) / len(required) if required else 1.0
    out["step_efficiency"] = min(1.0, len(required) / actual) if actual else float(not required)
    if precision is None:
        out["step_precision"] = float(not required)
    return out
