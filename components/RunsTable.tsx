"use client";

import Link from "next/link";
import { delta, pct, REPO_URL, shortSha, when } from "@/lib/format";
import type { Run } from "@/lib/types";
import GateBadge from "./GateBadge";
import { SortHeader, useSort } from "./useSort";

export default function RunsTable({ runs }: { runs: Run[] }) {
  const { sorted, sort, toggle } = useSort(runs);
  const by = { sort, toggle };
  return (
    <div className="md:max-h-[70vh] md:overflow-auto">
      <table className="data stack">
        <thead>
          <tr>
            <SortHeader field="created_at" {...by}>Time</SortHeader>
            <SortHeader field="trigger" {...by}>Trigger</SortHeader>
            <SortHeader field="branch" {...by}>Branch / PR</SortHeader>
            <th scope="col">Commit</th>
            <SortHeader field="agent_model" {...by}>Model</SortHeader>
            <SortHeader field="pass_rate" {...by}>Pass rate</SortHeader>
            <SortHeader field="delta" {...by}>Δ baseline</SortHeader>
            <SortHeader field="gate_status" {...by}>Gate</SortHeader>
            <SortHeader field="live_calls" {...by}>Live / cached</SortHeader>
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={r.id}>
              <td data-label="Time">
                <Link className="link" href={`/runs/${r.id}`}>{when(r.created_at)}</Link>
              </td>
              <td data-label="Trigger">{r.trigger}</td>
              <td data-label="Branch / PR">{r.branch ?? "n/a"}{r.pr_number ? ` (#${r.pr_number})` : ""}</td>
              <td data-label="Commit" className="secondary font-mono">
                {r.git_sha ? <a className="link" href={`${REPO_URL}/commit/${r.git_sha}`}>{shortSha(r.git_sha)}</a> : "n/a"}
              </td>
              <td data-label="Model" className="secondary">{r.label === "mixed" ? "mixed" : r.agent_model}</td>
              <td data-label="Pass rate">{pct(r.pass_rate)}</td>
              <td data-label="Δ baseline">{delta(r.delta)}</td>
              <td data-label="Gate"><GateBadge status={r.gate_status} /></td>
              <td data-label="Live / cached" className="secondary">{r.live_calls} / {r.cached_calls}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
