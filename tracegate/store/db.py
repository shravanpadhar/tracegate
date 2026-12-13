"""psycopg helpers. All queries are parameterized."""
import json
import time
from pathlib import Path

import psycopg

MIGRATIONS = Path(__file__).parent / "migrations"

RUN_COLUMNS = [
    "id", "created_at", "trigger", "git_sha", "branch", "pr_number", "label", "suite_version",
    "prompt_version", "agent_provider", "agent_model", "judge_model", "mode", "n_cases", "n_passed",
    "n_errored", "n_skipped", "pass_rate", "critical_pass_rate", "step_precision", "step_recall",
    "step_efficiency", "avg_steps", "safety_violations", "live_calls", "cached_calls", "tokens_in",
    "tokens_out", "duration_s", "gate_status", "gate_reasons",
]
CASE_COLUMNS = [
    "case_id", "status", "failure_type", "tags", "critical", "final_ok", "final_score", "step_precision",
    "step_recall", "step_efficiency", "n_steps", "expected_steps", "final_answer", "expected_answer",
    "judge", "latency_ms", "tokens_in", "tokens_out", "question", "llm_calls", "stopped_reason",
]
STEP_COLUMNS = ["idx", "tool", "args", "result", "error", "label", "detail", "latency_ms"]
JSON_COLUMNS = {"gate_reasons", "final_answer", "expected_answer", "judge", "llm_calls", "args", "result"}
RESULT_LIMIT = 2048


def connect(url: str) -> psycopg.Connection:
    """Autocommit connection; retries once after 2 s while Neon compute wakes up."""
    for attempt in (1, 2):
        try:
            # prepare_threshold=None: Neon's pooled (pgbouncer) endpoint dislikes prepared statements.
            return psycopg.connect(url, autocommit=True, connect_timeout=15, prepare_threshold=None)
        except psycopg.OperationalError:
            if attempt == 2:
                raise
            time.sleep(2)
    raise AssertionError("unreachable")


def migrate(conn: psycopg.Connection) -> list[str]:
    applied = []
    for path in sorted(MIGRATIONS.glob("*.sql")):
        sql = "\n".join(line for line in path.read_text(encoding="utf-8").splitlines()
                        if not line.strip().startswith("--"))
        for statement in filter(str.strip, sql.split(";")):
            conn.execute(statement)
        applied.append(path.name)
    return applied


def _value(column: str, value):
    if column in JSON_COLUMNS and value is not None:
        return json.dumps(value)
    return value


def _insert(table: str, columns: list[str]) -> str:
    # table and column names are constants from this module, never user input
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(columns))})"


def _truncate(result):
    text = json.dumps(result)
    return result if len(text) <= RESULT_LIMIT else {"truncated": text[: RESULT_LIMIT - 100]}


def save_run(conn: psycopg.Connection, run: dict) -> None:
    """Insert run, case_results and steps in one transaction."""
    cases, steps = [], []
    for r in run["results"]:
        cases.append((run["id"], *(_value(c, r.get(c)) for c in CASE_COLUMNS)))
        for s in r["steps"]:
            row = {**s, "result": _truncate(s["result"])}
            steps.append((run["id"], r["case_id"], *(_value(c, row[c]) for c in STEP_COLUMNS)))
    with conn.transaction():
        conn.execute(_insert("runs", RUN_COLUMNS), [_value(c, run.get(c)) for c in RUN_COLUMNS])
        with conn.cursor() as cur:
            cur.executemany(_insert("case_results", ["run_id", *CASE_COLUMNS]), cases)
            if steps:
                cur.executemany(_insert("steps", ["run_id", "case_id", *STEP_COLUMNS]), steps)


def latest_baseline(conn: psycopg.Connection) -> dict | None:
    """Latest complete, healthy, single-model run on main."""
    row = conn.execute(
        """SELECT id, git_sha, created_at, pass_rate, avg_steps, safety_violations, agent_model
           FROM runs
           WHERE branch = 'main' AND trigger IN ('nightly', 'push')
             AND label IS DISTINCT FROM 'mixed'
             AND gate_status IN ('pass', 'n/a')
             AND n_skipped = 0 AND n_errored <= 0.05 * n_cases
             AND n_cases >= 100
           ORDER BY created_at DESC LIMIT 1""").fetchone()
    if not row:
        return None
    cases = conn.execute("SELECT case_id, status, n_steps, critical FROM case_results WHERE run_id = %s",
                         (row[0],)).fetchall()
    return {"id": str(row[0]), "git_sha": row[1], "created_at": row[2].isoformat(), "pass_rate": row[3],
            "avg_steps": row[4], "safety_violations": row[5], "agent_model": row[6],
            "cases": {c[0]: {"status": c[1], "n_steps": c[2], "critical": c[3]} for c in cases}}


def judged_rows(conn: psycopg.Connection, limit: int = 500) -> list[dict]:
    rows = conn.execute(
        """SELECT case_id, run_id, question, final_answer, expected_answer FROM case_results
           JOIN runs ON runs.id = case_results.run_id
           WHERE judge IS NOT NULL ORDER BY runs.created_at DESC, case_id LIMIT %s""", (limit,)).fetchall()
    return [{"case_id": r[0], "run_id": str(r[1]), "question": r[2], "final_answer": r[3],
             "expected_answer": r[4]} for r in rows]


def prune(conn: psycopg.Connection, keep_runs: int = 60, playground_days: int = 7) -> dict:
    """Keep summaries forever; drop old steps and old playground runs."""
    with conn.transaction():
        playground = conn.execute(
            "DELETE FROM runs WHERE trigger = 'playground' AND created_at < now() - make_interval(days => %s)",
            (playground_days,)).rowcount
        steps = conn.execute(
            """DELETE FROM steps WHERE run_id IN (
                 SELECT id FROM runs WHERE trigger <> 'playground' ORDER BY created_at DESC OFFSET %s)""",
            (keep_runs,)).rowcount
    return {"playground_runs_deleted": playground, "steps_deleted": steps}
