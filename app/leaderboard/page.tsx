import type { Metadata } from "next";
import { EmptyState } from "@/components/ui";
import { leaderboard } from "@/lib/benchmarks";
import { pct } from "@/lib/format";

export const metadata: Metadata = { title: "Leaderboard" };

const SHADES = ["bg-fail", "bg-warn", "bg-info", "bg-accent", "bg-muted"];

function FailureBar({ mix }: { mix: Record<string, number> }) {
  const entries = Object.entries(mix).sort((a, b) => b[1] - a[1]);
  const total = entries.reduce((sum, [, n]) => sum + n, 0);
  if (!total) return <span className="text-muted">none</span>;
  const summary = entries.map(([k, n]) => `${k}: ${n}`).join(", ");
  return (
    <div className="min-w-32">
      <div aria-hidden className="flex h-2 overflow-hidden rounded-full">
        {entries.map(([k, n], i) => <span key={k} className={SHADES[i % SHADES.length]} style={{ width: `${(n / total) * 100}%` }} />)}
      </div>
      <details className="text-xs text-muted">
        <summary className="min-h-8 cursor-pointer py-1">{total} failures</summary>
        {summary}
      </details>
    </div>
  );
}

export default function Leaderboard() {
  const board = leaderboard();
  return (
    <>
      <h1>Model leaderboard</h1>
      <p className="text-muted">Produced by Kaggle notebook 01. Small samples (40-case subsets) are noisier than full runs.</p>
      {board.state === "missing" || (board.state === "ok" && !board.data.models.length) ? (
        <EmptyState title="Benchmark not run yet. See notebook 01." />
      ) : board.state === "invalid" ? (
        <EmptyState title="benchmarks/leaderboard.json is invalid" />
      ) : (
        <div className="card overflow-x-auto p-2">
          <table className="data stack">
            <thead>
              <tr>
                {["Model", "Provider", "Cases", "Pass rate", "Critical", "Precision", "Recall", "Efficiency", "Avg tokens", "p50 latency", "Failure mix"].map((h) => (
                  <th key={h} scope="col">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {board.data.models.map((m) => (
                <tr key={`${m.agent_provider}:${m.label}`}>
                  <td data-label="Model">{m.agent_model}</td>
                  <td data-label="Provider">{m.agent_provider}</td>
                  <td data-label="Cases">{m.n_cases}</td>
                  <td data-label="Pass rate">{pct(m.pass_rate)}</td>
                  <td data-label="Critical">{pct(m.critical_pass_rate)}</td>
                  <td data-label="Precision" className="secondary">{pct(m.step_precision)}</td>
                  <td data-label="Recall" className="secondary">{pct(m.step_recall)}</td>
                  <td data-label="Efficiency" className="secondary">{pct(m.step_efficiency)}</td>
                  <td data-label="Avg tokens" className="secondary">{m.avg_tokens}</td>
                  <td data-label="p50 latency" className="secondary">{m.p50_latency_ms} ms</td>
                  <td data-label="Failures"><FailureBar mix={m.failure_mix} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
