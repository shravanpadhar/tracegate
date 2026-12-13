"""python -m tracegate <command>"""
import argparse
import glob
import json
import sys
from pathlib import Path

from . import __version__
from .config import ROOT, Settings, get_settings

TRIGGERS = ["pr", "push", "nightly", "manual", "kaggle", "mutant"]


def _common(cmd: argparse.ArgumentParser) -> None:
    cmd.add_argument("--limit", type=int)
    cmd.add_argument("--tags", help="comma separated")
    cmd.add_argument("--cases", help="comma separated case ids")
    cmd.add_argument("--subset", help="e.g. strat40")
    cmd.add_argument("--mode", "--cache", dest="mode", choices=["off", "record", "replay", "replay-first"])
    cmd.add_argument("--daily-budget", type=int, help="cap live calls per provider per day")
    cmd.add_argument("--live-budget", type=int, help="cap live calls for this run")
    cmd.add_argument("--trigger", choices=TRIGGERS, default="manual")
    cmd.add_argument("--label")
    cmd.add_argument("--provider", help="override AGENT_PROVIDER")
    cmd.add_argument("--model", help="override AGENT_MODEL")
    cmd.add_argument("--resume", type=Path)
    cmd.add_argument("--no-db", action="store_true", help="do not store the run in the database")


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tracegate", description="Grade every step, gate every merge.")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("version")
    sub.add_parser("generate", help="build data/world.json and data/suite/cases.jsonl")
    sub.add_parser("validate", help="re-run the oracle against the committed cases")
    sub.add_parser("smoke", help="one tiny tool-calling request per configured provider")
    ask = sub.add_parser("ask", help="run the agent on one question and print the trace")
    ask.add_argument("question")

    run = sub.add_parser("run", help="run the suite")
    _common(run)
    run.add_argument("--out", type=Path, default=Path("runs/local.json"))
    run.add_argument("--baseline-out", type=Path, help="also write a baseline summary")
    gate = sub.add_parser("gate", help="run, compare with baseline, report; exit 1 unless the gate passes")
    _common(gate)
    gate.add_argument("--out", type=Path, default=Path("gate_report.md"))
    gate.add_argument("--run-out", type=Path, default=Path("runs/gate.json"))
    compare = sub.add_parser("compare", help="gate an existing run.json against a baseline")
    compare.add_argument("run", type=Path)
    compare.add_argument("--baseline", type=Path)
    report = sub.add_parser("report", help="print a Markdown report for a run.json")
    report.add_argument("run", type=Path)
    sub.add_parser("migrate")
    sub.add_parser("prune")

    lb = sub.add_parser("leaderboard")
    lb.add_argument("runs", nargs="+")
    lb.add_argument("--out", type=Path, default=ROOT / "benchmarks" / "leaderboard.json")
    labels = sub.add_parser("export-labels", help="CSV of judge-graded answers for human labelling")
    labels.add_argument("--min", type=int, default=60)
    labels.add_argument("--out", type=Path, default=ROOT / "data" / "judge_labels.csv")
    labels.add_argument("--runs", nargs="*", help="run.json files; default: read from the database")
    labels.add_argument("--force", action="store_true", help="overwrite an existing labels file")
    cal = sub.add_parser("calibrate-judge")
    cal.add_argument("--labels", type=Path, default=ROOT / "data" / "judge_labels.csv")
    cal.add_argument("--out", type=Path, default=ROOT / "benchmarks" / "judge_calibration.json")
    cal.add_argument("--limit", type=int)
    mut = sub.add_parser("mutants")
    mut.add_argument("--ids", default="m01,m02,m03,m04,m05,m06,m07,m08,m09,m10")
    mut.add_argument("--subset", default="strat40")
    mut.add_argument("--limit", type=int)
    mut.add_argument("--daily-budget", type=int)
    mut.add_argument("--out", type=Path, default=ROOT / "benchmarks" / "mutants.json")
    mut.add_argument("--resume", type=Path)
    return p


def _settings(args) -> Settings:
    s = get_settings()
    if getattr(args, "provider", None):
        s.agent_provider = args.provider
    if getattr(args, "model", None):
        s.agent_model = args.model
    if getattr(args, "daily_budget", None) is not None:
        for name in ("gemini", "groq", "openrouter"):
            setattr(s, f"{name}_daily_budget", min(args.daily_budget, s.daily_budget(name)))
    return s


def _client(settings: Settings, mode=None, live_budget=None, fallback=True):
    from .llm.cache import open_store
    from .llm.client import LLMClient

    return LLMClient(settings, open_store(settings), mode=mode, live_budget=live_budget, fallback=fallback)


def _execute(args, settings: Settings, out: Path, live_budget=None) -> dict:
    from .runner.run_suite import run_suite
    from .suite.loader import load_cases, select_cases

    cases = select_cases(load_cases(), args.cases.split(",") if args.cases else None,
                         args.tags.split(",") if args.tags else None, args.subset, args.limit)
    if not cases:
        sys.exit("no cases selected")
    # Benchmarks must measure one model, so they never fall back to another.
    client = _client(settings, args.mode, live_budget, fallback=args.trigger != "kaggle")
    return run_suite(cases, client, settings, trigger=args.trigger, label=args.label,
                     mutant=settings.tracegate_mutant, out=out, resume=args.resume)


def _save(run: dict, settings: Settings) -> None:
    if not settings.db_url:
        print("DATABASE_URL not set: run not stored in the database")
        return
    from .store import db

    with db.connect(settings.db_url) as conn:
        db.save_run(conn, run)
    print(f"stored run {run['id']}")


def _summary(run: dict) -> str:
    return (f"pass rate {run['pass_rate']:.1%} ({run['n_passed']} passed, {run['n_errored']} errored, "
            f"{run['n_skipped']} skipped of {run['n_cases']}) | precision {run['step_precision']} "
            f"recall {run['step_recall']} | failures {run['failure_mix']} | "
            f"{run['live_calls']} live, {run['cached_calls']} cached calls")


def _smoke(settings: Settings) -> int:
    from .llm.cache import SqliteStore
    from .llm.client import LLMClient

    params = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}
    tool = [{"type": "function",
             "function": {"name": "ping", "description": "Reply to a ping.", "parameters": params}}]
    models = {"gemini": settings.agent_model if settings.agent_provider == "gemini" else "",
              "groq": settings.judge_model if settings.judge_provider == "groq" else "",
              "openrouter": settings.fallback_model if settings.fallback_provider == "openrouter" else ""}
    failed = 0
    for provider, model in models.items():
        if not settings.api_key(provider) or not model:
            print(f"{provider}: not configured")
            continue
        s = settings.model_copy(update={"agent_provider": provider, "agent_model": model})
        client = LLMClient(s, SqliteStore(), mode="off", fallback=False, max_retries=0)
        try:
            res = client.chat([{"role": "user", "content": "Call the ping tool with text 'ok'."}], tool,
                              max_tokens=200)
        except Exception as exc:  # report every provider, whatever went wrong
            print(f"{provider} FAILED: {exc}")
            failed += 1
            continue
        called = "yes" if res.message.get("tool_calls") else "NO"
        print(f"{provider} OK ({model}, tool call: {called})")
    return 1 if failed else 0


def _expand(patterns: list[str]) -> list[Path]:
    paths = [Path(p) for pattern in patterns for p in (sorted(glob.glob(pattern)) or [pattern])]
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        sys.exit(f"file not found: {', '.join(missing)}")
    return paths


def _gate(args, settings: Settings) -> int:
    from .gate.baseline import load_baseline
    from .gate.rules import evaluate, load_config
    from .runner.report_md import render

    config = load_config()
    baseline = load_baseline(settings)  # read before this run is stored
    budget = args.live_budget if args.live_budget is not None else settings.live_budget
    run = _execute(args, settings, args.run_out, budget)
    result = evaluate(run, baseline, config)
    run["gate_status"], run["gate_reasons"] = result.status, result.reasons
    args.run_out.write_text(json.dumps(run, indent=1), encoding="utf-8")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(run, result, baseline, settings.app_url), encoding="utf-8")
    if not args.no_db:
        _save(run, settings)
    print(_summary(run))
    print(f"gate: {result.status.upper()}")
    for reason in result.reasons:
        print(" -", reason)
    return 0 if result.status == "pass" else 1


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args(argv)
    command = args.command

    if command == "version":
        print(f"tracegate {__version__}")
        return 0
    if command == "generate":
        from .suite.generator import generate_cases, write_cases
        from .world.seed import write_world

        print(write_world())
        cases = generate_cases()
        print(f"{len(cases)} cases -> {write_cases(cases)}")
        return 0
    if command == "validate":
        from .suite.generator import validate

        errors, counts = validate()
        print(json.dumps(counts, indent=2))
        for error in errors:
            print("ERROR:", error)
        print("valid" if not errors else f"{len(errors)} error(s)")
        return 1 if errors else 0

    settings = _settings(args)
    if command == "smoke":
        return _smoke(settings)
    if command == "ask":
        from .agent.loop import run_agent

        trace = run_agent(args.question, _client(settings), mutant=settings.tracegate_mutant)
        print(json.dumps(trace.model_dump(exclude={"messages"}), indent=2, ensure_ascii=False))
        return 0 if trace.stopped_reason == "submitted" else 1
    if command == "run":
        run = _execute(args, settings, args.out, args.live_budget)
        if not args.no_db:
            _save(run, settings)
        if args.baseline_out:
            from .gate.baseline import write_baseline

            write_baseline(run, args.baseline_out)
        print(_summary(run))
        return 0
    if command == "gate":
        return _gate(args, settings)
    if command == "compare":
        from .gate.baseline import load_baseline
        from .gate.rules import evaluate, load_config

        run = json.loads(args.run.read_text(encoding="utf-8"))
        baseline = (json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline
                    else load_baseline(settings))
        result = evaluate(run, baseline, load_config())
        print(result.model_dump_json(indent=2))
        return 0 if result.status == "pass" else 1
    if command == "report":
        from .runner.report_md import render

        print(render(json.loads(args.run.read_text(encoding="utf-8")), app_url=settings.app_url))
        return 0
    if command in ("migrate", "prune"):
        if not settings.db_url:
            sys.exit("DATABASE_URL is not set")
        from .store import db

        with db.connect(settings.db_url) as conn:
            print(db.migrate(conn) if command == "migrate" else db.prune(conn))
        return 0

    from . import experiments

    if command == "leaderboard":
        data = experiments.leaderboard(_expand(args.runs), args.out)
        print(f"{len(data['models'])} model(s) -> {args.out}")
    elif command == "export-labels":
        if args.out.exists() and not args.force:
            sys.exit(f"{args.out} exists (it may hold your labels); use --force to overwrite")
        if args.runs:
            rows = experiments.rows_from_runs(_expand(args.runs))
        elif settings.db_url:
            from .store import db

            with db.connect(settings.db_url) as conn:
                rows = db.judged_rows(conn)
        else:
            sys.exit("pass --runs files or set DATABASE_URL")
        count = experiments.export_labels(rows, args.out)
        print(f"{count} rows -> {args.out}")
        if count < args.min:
            print(f"fewer than {args.min}: run the suite a few more times, then export again")
    elif command == "calibrate-judge":
        client = _client(settings, "replay-first", fallback=False)
        print(json.dumps(experiments.calibrate_judge(client, args.labels, args.out, args.limit), indent=2))
    elif command == "mutants":
        from .suite.loader import load_cases, select_cases

        cases = select_cases(load_cases(), subset=args.subset, limit=args.limit)
        state = experiments.run_mutants(args.ids.split(","), cases,
                                        lambda: _client(settings, "replay-first", fallback=False),
                                        settings, args.out, args.resume)
        print(f"detected {state.get('detected', 0)}/{state.get('total', 0)}")
    return 0
