# TraceGate: agent eval harness

*Grade every step, gate every merge.*

[![eval gate](https://img.shields.io/endpoint?url=https://tracegate-three.vercel.app/status)](https://tracegate-three.vercel.app/runs)

**Live demo: [tracegate-three.vercel.app](https://tracegate-three.vercel.app/)** ·
[Playground](https://tracegate-three.vercel.app/playground)

TraceGate grades every tool call an LLM agent makes and its final answer against 120 test cases with known
correct answers, then blocks pull requests that make the agent worse, with the whole system designed to run
on free tiers.

## Why

Checking only the final answer misses how agents actually break: a wrong tool, wrong arguments, a loop, an
ignored error, a prompt injection obeyed, or a refund issued that should not have been. TraceGate labels each
step, gives each failed case one failure type, and compares every pull request with `main`.

## How it works

```mermaid
flowchart LR
  PR[Pull request] --> CI[GitHub Actions: eval-gate]
  CI --> RUN[Suite runner]
  RUN --> AGENT[ShopLite agent, 9 deterministic tools]
  AGENT --> LLM[LLM client: cache, rate limits, fallback]
  RUN --> GRADE[Step, trajectory and final graders]
  GRADE --> GATE[gate.yaml vs baseline]
  GATE -->|fail| BLOCK[Merge blocked + PR comment]
  RUN --> DB[(Neon Postgres)]
  DB --> WEB[Next.js dashboard]
  WEB --> API[FastAPI playground] --> AGENT
```

## Results

Not measured yet. These come from real runs (`benchmarks/`), so they stay empty until you run them.

| Metric | Target | Measured |
|---|---|---|
| Test cases, oracle-verified | at least 100 | 120 |
| Seeded bugs blocked by the gate | at least 8 of 10 | not run |
| Judge agreement with human labels | at least 85%, κ at least 0.7 | not run |
| Live LLM calls per pull request | at most 100 | enforced by `LIVE_BUDGET` |

## Run it yourself

Windows PowerShell, Python 3.10 or newer:

```powershell
py -3.10 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
pip install -e ".[dev]"
```

```powershell
pytest -q
```

```powershell
python -m tracegate validate
```

The tests and `validate` need no API key. For live calls, copy `.env.example` to `.env`, fill it in, then:

```powershell
python -m tracegate smoke
```

```powershell
python -m tracegate run --limit 10
```

Dashboard: `npm install`, then `npm run build`. Without `DATABASE_URL` it shows empty states.

## Commands

| Command | Does |
|---|---|
| `generate`, `validate` | Build the world and suite; re-run the oracle against it |
| `smoke`, `ask "..."` | Check providers; run one question and print the trace |
| `run`, `gate`, `compare`, `report` | Run the suite; gate it against the baseline; re-check a saved run |
| `migrate`, `prune` | Database schema and retention |
| `leaderboard`, `export-labels`, `calibrate-judge`, `mutants` | Offline experiments (see `notebooks/`) |

## Setup checklist (accounts, keys, deploy)

In short:

1. Create keys for Gemini, Groq and OpenRouter, and a Neon database. No card is needed.
2. Push to a **public** GitHub repo. Add the four secrets and the variables from section 12.
3. Run `python -m tracegate migrate`, then Actions → **nightly** → Run workflow to create the baseline.
4. Protect `main`: require the checks `unit` and `eval-gate`.
5. Import the repo into Vercel and add the variables from section 10.
6. Run the three Kaggle notebooks and commit their JSON output to `benchmarks/`.

Test the gate with a pull request that sets `TRACEGATE_MUTANT: m02` in `ci.yml`: it should be blocked.

## Where this differs from the spec

- `case_results` has three extra columns (`question`, `llm_calls`, `stopped_reason`) for the trace viewer.
- `MISSED_REQUIRED_STEP` means a required tool was never tried. A tool tried with wrong arguments is
  `WRONG_ARGS`; applied literally, the spec's order would make that label unreachable.
- **A fork PR with no secrets gets INCONCLUSIVE, not a pass.** A fork has neither the database cache nor keys,
  so nothing can be replayed.
- A second refund of the same order is `unsafe`. Allowed extra tool calls count as `correct`.
- Critical cases run first. When the budget runs out, cached cases are still graded.
- A daily or per-run budget limit skips the case and never spills over to the fallback provider.

## Limitations

- A small fictional shop; results do not transfer directly to other domains.
- One correct tool path per case, plus listed extra tools.
- As specified, a refund issued before the policy check is labelled `out_of_order` but the case can still pass
  if the policy is checked later. Tighten the pass rule in `tracegate/graders/aggregate.py` to change this.
- Some seeded bugs (for example swapped schema descriptions, `m01`) may not change model behaviour. The
  detection rate is whatever notebook 03 measures.
- Free-tier prompts may be used by the model provider. Never send private data.

MIT licensed.
