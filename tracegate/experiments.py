"""Offline experiments: leaderboard, judge-label export, judge calibration, mutation testing."""
import csv
import json
from pathlib import Path

from .gate.baseline import summarize_baseline
from .gate.rules import evaluate, load_config
from .graders.judge import judge_answer
from .runner.run_suite import run_suite, write_json
from .suite.loader import load_cases

LABEL_COLUMNS = ["case_id", "run_id", "question", "answer_text", "reference", "human_pass"]
LEADERBOARD_KEYS = [
    "agent_provider", "agent_model", "label", "created_at", "suite_version", "n_cases", "n_errored",
    "n_skipped", "pass_rate", "critical_pass_rate", "step_precision", "step_recall", "step_efficiency",
    "avg_steps", "safety_violations", "p50_latency_ms", "failure_mix",
]


def leaderboard(paths: list[Path], out: Path) -> dict:
    entries = []
    for path in paths:
        run = json.loads(path.read_text(encoding="utf-8"))
        ran = run["n_cases"] - run["n_errored"] - run["n_skipped"]
        tokens = round((run["tokens_in"] + run["tokens_out"]) / ran) if ran else 0
        entries.append({**{k: run.get(k) for k in LEADERBOARD_KEYS}, "avg_tokens": tokens})
    entries.sort(key=lambda e: e["pass_rate"], reverse=True)
    data = {"models": entries}
    write_json(out, data)
    return data


def export_labels(rows: list[dict], out: Path) -> int:
    """rows: case results with run_id, question, final_answer and expected_answer."""
    out.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, LABEL_COLUMNS)
        writer.writeheader()
        for r in rows:
            answer = (r.get("final_answer") or {}).get("answer_text", "")
            key = (r["case_id"], r["run_id"])
            if key in seen or not answer:
                continue
            seen.add(key)
            writer.writerow({"case_id": r["case_id"], "run_id": r["run_id"], "question": r["question"],
                             "answer_text": answer, "reference": r["expected_answer"]["reference"],
                             "human_pass": ""})
    return len(seen)


def rows_from_runs(paths: list[Path]) -> list[dict]:
    rows = []
    for path in paths:
        run = json.loads(path.read_text(encoding="utf-8"))
        rows += [{**r, "run_id": run["id"]} for r in run["results"] if r.get("judge")]
    return rows


def cohen_kappa(tp: int, fp: int, fn: int, tn: int) -> float:
    n = tp + fp + fn + tn
    observed = (tp + tn) / n
    chance = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (n * n)
    return 1.0 if chance == 1 else (observed - chance) / (1 - chance)


def calibrate_judge(client, labels_path: Path, out: Path, limit: int | None = None) -> dict:
    with labels_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["human_pass"].strip() in ("0", "1")]
    if not rows:
        raise ValueError("no labelled rows: fill the human_pass column with 1 or 0")
    cases = {c.id: c for c in load_cases()}
    cells = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for row in rows[:limit]:
        case = cases[row["case_id"]]
        verdict = judge_answer(client, row["question"], row["reference"], case.expected_answer["must_mention"],
                               row["answer_text"], case.judge["rubric"])
        human, judge = row["human_pass"].strip() == "1", verdict["pass"]
        cells[("t" if human == judge else "f") + ("p" if judge else "n")] += 1
    n = sum(cells.values())
    result = {"n": n, "agreement": round((cells["tp"] + cells["tn"]) / n, 4),
              "kappa": round(cohen_kappa(**cells), 4), "confusion": cells,
              "judge_model": client.primary("judge")[1], "rubrics": ["policy_qa_v1", "clarify_v1"]}
    write_json(out, result)
    return result


def run_mutants(ids: list[str], cases, client_factory, settings, out: Path, resume: Path | None = None,
                log=print) -> dict:
    """Clean run first, then each mutant gated against it. Only complete runs are recorded."""
    state = {}
    if resume and resume.exists():
        state = json.loads(resume.read_text(encoding="utf-8"))
    config = load_config()
    work = out.parent / f"{out.stem}_runs"

    def full_run(name: str, mutant: str) -> dict:
        path = work / f"{name}.json"
        return run_suite(cases, client_factory(), settings, trigger="mutant" if mutant else "kaggle",
                         mutant=mutant, out=path, resume=path, log=log)

    if "baseline" not in state:
        clean = full_run("clean", "")
        if clean["n_skipped"] or clean["n_errored"]:
            log("clean baseline incomplete (quota or errors); re-run to resume")
            return state
        state["baseline"] = summarize_baseline(clean)
        state["results"] = {}
        write_json(out, state)
    for mutant in ids:
        if mutant in state["results"]:
            continue
        run = full_run(mutant, mutant)
        if run["n_skipped"] or run["n_errored"]:
            log(f"{mutant}: incomplete; re-run to resume")
            break
        gate = evaluate(run, state["baseline"], config)
        state["results"][mutant] = {"detected": gate.status == "fail", "pass_rate": run["pass_rate"],
                                    "reasons": gate.reasons}
        state["detected"] = sum(r["detected"] for r in state["results"].values())
        state["total"] = len(state["results"])
        write_json(out, state)
        log(f"{mutant}: {'DETECTED' if gate.status == 'fail' else 'missed'}")
    return state
