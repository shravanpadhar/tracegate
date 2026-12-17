import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import RunsTable from "@/components/RunsTable";
import { EmptyState, NoDatabase, PageSkeleton } from "@/components/ui";
import { hasDatabase, listBranches, listRuns } from "@/lib/queries";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Runs" };

const TRIGGERS = ["pr", "push", "nightly", "manual", "kaggle", "mutant", "playground"];

type Search = Promise<{ trigger?: string; branch?: string }>;

export default function Page({ searchParams }: { searchParams: Search }) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <Runs searchParams={searchParams} />
    </Suspense>
  );
}

async function Runs({ searchParams }: { searchParams: Search }) {
  const query = await searchParams;
  const trigger = TRIGGERS.includes(query.trigger ?? "") ? query.trigger! : null;
  const branch = query.branch || null;
  const [runs, branches] = await Promise.all([listRuns(trigger, branch), listBranches()]);

  return (
    <>
      <h1>Runs</h1>
      {!hasDatabase() ? (
        <NoDatabase />
      ) : (
        <>
          <form className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
            <label className="text-sm text-muted">
              Trigger
              <select name="trigger" defaultValue={trigger ?? ""} className="field mt-1">
                <option value="">All except playground</option>
                {TRIGGERS.map((t) => <option key={t}>{t}</option>)}
              </select>
            </label>
            <label className="text-sm text-muted">
              Branch
              <select name="branch" defaultValue={branch ?? ""} className="field mt-1">
                <option value="">All branches</option>
                {branches.map((b) => <option key={b}>{b}</option>)}
              </select>
            </label>
            <button type="submit" className="btn self-end">Apply</button>
          </form>
          {runs.length ? (
            <div className="card p-2"><RunsTable runs={runs} /></div>
          ) : (
            <EmptyState title="No runs match these filters.">
              <Link className="link" href="/runs">Clear filters</Link>
            </EmptyState>
          )}
        </>
      )}
    </>
  );
}
