"""Baseline = latest healthy main run in Neon, else baselines/main.json."""
import json
from pathlib import Path

from ..config import ROOT, Settings

BASELINE_PATH = ROOT / "baselines" / "main.json"


def summarize_baseline(run: dict) -> dict:
    keys = ["id", "git_sha", "created_at", "pass_rate", "avg_steps", "safety_violations", "agent_model"]
    cases = {r["case_id"]: {"status": r["status"], "n_steps": r["n_steps"], "critical": r["critical"]}
             for r in run["results"]}
    return {**{k: run.get(k) for k in keys}, "cases": cases}


def write_baseline(run: dict, path: Path = BASELINE_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summarize_baseline(run), indent=1) + "\n", encoding="utf-8", newline="\n")
    return path


def load_baseline(settings: Settings, path: Path = BASELINE_PATH) -> dict | None:
    if settings.db_url:
        from ..store import db

        with db.connect(settings.db_url) as conn:
            found = db.latest_baseline(conn)
        if found:
            return found
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None
