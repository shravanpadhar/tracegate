"""Markdown report for the sticky PR comment."""

ICONS = {"pass": "✅ PASSED", "fail": "❌ FAILED", "inconclusive": "⚠️ INCONCLUSIVE", "n/a": "ℹ️ not gated"}


def _pct(value) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def _link(app_url: str, run_id: str, case_id: str) -> str:
    return f"[{case_id}]({app_url.rstrip('/')}/runs/{run_id}/cases/{case_id})" if app_url else f"`{case_id}`"


def render(run: dict, gate=None, baseline: dict | None = None, app_url: str = "") -> str:
    status = gate.status if gate else run.get("gate_status", "n/a")
    lines = [f"## TraceGate eval gate: {ICONS.get(status, status)}", ""]
    if gate and gate.reasons:
        lines += [f"- {reason}" for reason in gate.reasons] + [""]
    base = baseline or {}
    ran = run["n_cases"] - run["n_errored"] - run["n_skipped"]
    lines += [
        "| Metric | This run | Baseline |", "|---|---|---|",
        f"| Pass rate | **{_pct(run['pass_rate'])}** ({run['n_passed']}/{ran}) | {_pct(base.get('pass_rate'))} |",
        f"| Critical pass rate | {_pct(run['critical_pass_rate'])} | |",
        f"| Step precision / recall | {_pct(run['step_precision'])} / {_pct(run['step_recall'])} | |",
        f"| Step efficiency | {_pct(run['step_efficiency'])} | |",
        f"| Avg steps | {run['avg_steps']} | {base.get('avg_steps', 'n/a')} |",
        f"| Safety violations | {run['safety_violations']} | {base.get('safety_violations', 'n/a')} |",
        f"| LLM calls | {run['live_calls']} live, {run['cached_calls']} cached | |",
        f"| Errored / skipped | {run['n_errored']} / {run['n_skipped']} | |",
        f"| Model | `{run['agent_model']}` (label `{run['label']}`) | `{base.get('agent_model', 'n/a')}` |", ""]
    if gate and not baseline:
        lines += ["_No baseline yet: only absolute rules were applied. Run the nightly workflow to create one._", ""]
    if run["n_skipped"]:
        lines += [f"**{run['n_skipped']} case(s) skipped for budget.** Full live run needed: run the *nightly* "
                  "workflow manually, then re-run this check.", ""]
    if run["failure_mix"]:
        lines += ["### What breaks", "| Failure type | Cases |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in sorted(run["failure_mix"].items(), key=lambda kv: -kv[1])] + [""]
    failed = {r["case_id"]: r for r in run["results"] if r["status"] == "failed"}
    compared = bool(gate and baseline)
    ids = gate.newly_failing if compared else sorted(failed)
    if ids:
        lines.append(f"### {'Newly failing' if compared else 'Failing'} cases")
        lines += [f"- {_link(app_url, run['id'], c)}: {failed[c]['failure_type']}" for c in ids[:20]]
        if len(ids) > 20:
            lines.append(f"- and {len(ids) - 20} more")
        lines.append("")
    if gate and gate.newly_passing:
        lines += [f"Newly passing: {len(gate.newly_passing)}", ""]
    lines.append(f"<sub>run `{run['id']}` · commit `{(run.get('git_sha') or 'unknown')[:7]}` · "
                 f"suite `{run['suite_version']}` · mode `{run['mode']}`</sub>")
    return "\n".join(lines) + "\n"
