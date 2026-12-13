"""Runs cases one at a time, grades them, and writes run.json as it goes so it can resume."""
import json
import os
import re
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..agent.loop import run_agent
from ..agent.prompts import PROMPT_VERSION
from ..config import ROOT, Settings
from ..graders.aggregate import grade_case, summarize
from ..suite.loader import suite_version
from ..suite.schema import Case
from ..world.world import World, get_world


def git_info() -> dict:
    def git(*args: str) -> str | None:
        try:
            out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            return None
        return (out.stdout.strip() or None) if out.returncode == 0 else None

    env = os.environ
    pr = re.match(r"refs/pull/(\d+)/", env.get("GITHUB_REF", ""))
    return {"git_sha": env.get("PR_HEAD_SHA") or env.get("GITHUB_SHA") or git("rev-parse", "HEAD"),
            "branch": (env.get("GITHUB_HEAD_REF") or env.get("GITHUB_REF_NAME")
                       or git("rev-parse", "--abbrev-ref", "HEAD")),
            "pr_number": int(pr.group(1)) if pr else None}


def load_done(path: Path | None) -> dict[str, dict]:
    """Finished cases from an earlier run.json; errored and skipped ones are retried."""
    if not path or not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {r["case_id"]: r for r in data["results"] if r["status"] in ("passed", "failed")}


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    tmp.replace(path)


def run_meta(client, trigger: str, label: str | None = None, mutant: str = "") -> dict:
    provider, model = client.primary("agent")
    return {
        "id": str(uuid.uuid4()), "created_at": datetime.now(timezone.utc).isoformat(), "trigger": trigger,
        **git_info(), "label": label or (f"mutant:{mutant}" if mutant else model),
        "suite_version": suite_version(), "prompt_version": PROMPT_VERSION,
        "agent_provider": provider, "agent_model": model, "judge_model": client.primary("judge")[1],
        "mode": {"off": "live", "record": "live"}.get(client.mode, client.mode),
        "gate_status": "n/a", "gate_reasons": [],
    }


def run_suite(cases: list[Case], client, settings: Settings, *, trigger: str = "manual",
              label: str | None = None, mutant: str = "", out: Path | None = None, resume: Path | None = None,
              world: World | None = None, log=print) -> dict:
    world = world or get_world()
    done = load_done(resume)
    meta = run_meta(client, trigger, label, mutant)
    started = time.monotonic()
    ordered = sorted(cases, key=lambda c: not c.critical)  # critical cases get the budget first
    results: list[dict] = []

    def snapshot() -> dict:
        primaries = {client.primary("agent"), client.primary("judge")}
        mixed = any((c["provider"], c["model"]) not in primaries for r in results for c in r["llm_calls"])
        return {**meta, **summarize(results), **({"label": "mixed"} if mixed else {}),
                "duration_s": round(time.monotonic() - started, 1), "results": results}

    for number, case in enumerate(ordered, start=1):
        if case.id in done:
            results.append(done[case.id])
        else:
            trace = run_agent(case.question, client, world, case.id, mutant, case.max_steps)
            results.append(grade_case(case, trace, world, client))
        r = results[-1]
        log(f"[{number:3d}/{len(ordered)}] {case.id:<22} {r['status']:<14} {r['failure_type'] or ''}")
        if out:
            write_json(out, snapshot())
    run = snapshot()
    if out:
        write_json(out, run)
    return run
