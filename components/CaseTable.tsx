"use client";

import Link from "next/link";
import { useState } from "react";
import type { CaseRow } from "@/lib/types";
import { Badge, EmptyState, StatusBadge } from "./ui";
import { SortHeader, useSort } from "./useSort";

const unique = (values: (string | null)[]) => [...new Set(values.filter((v): v is string => !!v))].sort();

function Select({ label, value, options, onChange }: {
  label: string; value: string; options: string[]; onChange: (v: string) => void;
}) {
  return (
    <label className="text-sm text-muted">
      {label}
      <select className="field mt-1" value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">All</option>
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    </label>
  );
}

export default function CaseTable({ runId, cases }: { runId: string; cases: CaseRow[] }) {
  const [filter, setFilter] = useState({ status: "", failure: "", tag: "", critical: false });
  const rows = cases.filter(
    (c) =>
      (!filter.status || c.status === filter.status) &&
      (!filter.failure || c.failure_type === filter.failure) &&
      (!filter.tag || c.tags.includes(filter.tag)) &&
      (!filter.critical || c.critical),
  );
  const { sorted, sort, toggle } = useSort(rows);
  const by = { sort, toggle };

  return (
    <div>
      <div className="mb-3 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Select label="Status" value={filter.status} options={unique(cases.map((c) => c.status))}
          onChange={(status) => setFilter({ ...filter, status })} />
        <Select label="Failure type" value={filter.failure} options={unique(cases.map((c) => c.failure_type))}
          onChange={(failure) => setFilter({ ...filter, failure })} />
        <Select label="Tag" value={filter.tag} options={unique(cases.flatMap((c) => c.tags))}
          onChange={(tag) => setFilter({ ...filter, tag })} />
        <label className="flex min-h-11 items-center gap-2 self-end text-sm">
          <input type="checkbox" className="size-5" checked={filter.critical}
            onChange={(e) => setFilter({ ...filter, critical: e.target.checked })} />
          Critical only
        </label>
      </div>
      <p className="mb-2 text-sm text-muted" aria-live="polite">{rows.length} of {cases.length} cases</p>
      {rows.length === 0 ? (
        <EmptyState title="No cases match these filters." />
      ) : (
        <div className="md:max-h-[70vh] md:overflow-auto">
          <table className="data stack">
            <thead>
              <tr>
                <SortHeader field="case_id" {...by}>Case</SortHeader>
                <SortHeader field="status" {...by}>Status</SortHeader>
                <SortHeader field="failure_type" {...by}>Failure type</SortHeader>
                <SortHeader field="n_steps" {...by}>Steps</SortHeader>
                <th scope="col">Tags</th>
              </tr>
            </thead>
            <tbody>
              {sorted.map((c) => (
                <tr key={c.case_id}>
                  <td data-label="Case" className="font-mono">
                    <Link className="link" href={`/runs/${runId}/cases/${encodeURIComponent(c.case_id)}`}>{c.case_id}</Link>
                    {c.critical && <span className="ml-2"><Badge tone="warn">critical</Badge></span>}
                  </td>
                  <td data-label="Status"><StatusBadge status={c.status} /></td>
                  <td data-label="Failure type">{c.failure_type ?? ""}</td>
                  <td data-label="Steps">{c.n_steps}</td>
                  <td data-label="Tags" className="secondary text-muted">{c.tags.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
