import Link from "next/link";
import type { CaseRow } from "@/lib/types";
import { StatusBadge } from "./ui";

export default function DiffTable({ runId, current, baseline }: {
  runId: string; current: CaseRow[]; baseline: CaseRow[];
}) {
  const before = new Map(baseline.map((c) => [c.case_id, c.status]));
  const ran = (s?: string) => s === "passed" || s === "failed";
  const changed = current.filter((c) => {
    const was = before.get(c.case_id);
    return ran(was) && ran(c.status) && was !== c.status;
  });
  if (!changed.length) return <p className="text-sm text-muted">No cases changed result against the baseline.</p>;
  changed.sort((a, b) => a.status.localeCompare(b.status));

  return (
    <table className="data stack">
      <thead>
        <tr><th scope="col">Case</th><th scope="col">Change</th><th scope="col">Baseline</th><th scope="col">This run</th></tr>
      </thead>
      <tbody>
        {changed.map((c) => (
          <tr key={c.case_id}>
            <td data-label="Case" className="font-mono">
              <Link className="link" href={`/runs/${runId}/cases/${encodeURIComponent(c.case_id)}`}>{c.case_id}</Link>
            </td>
            <td data-label="Change">{c.status === "failed" ? "Newly failing" : "Newly passing"}</td>
            <td data-label="Baseline"><StatusBadge status={before.get(c.case_id)!} /></td>
            <td data-label="This run"><StatusBadge status={c.status} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
