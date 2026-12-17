import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import CaseTable from "@/components/CaseTable";
import DiffTable from "@/components/DiffTable";
import GateBadge from "@/components/GateBadge";
import MetricTile from "@/components/MetricTile";
import { Card } from "@/components/ui";
import { pct, shortSha, when } from "@/lib/format";
import { getBaselineId, getCases, getRun } from "@/lib/queries";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Run detail" };

export default async function RunDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const run = await getRun(id);
  if (!run) notFound();
  const [cases, baselineId] = await Promise.all([getCases(id), getBaselineId(id)]);
  const baseline = baselineId ? await getCases(baselineId) : [];
  const ran = run.n_cases - run.n_errored - run.n_skipped;

  return (
    <>
      <div className="space-y-2">
        <h1>Run {run.label}</h1>
        <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
          <GateBadge status={run.gate_status} />
          {when(run.created_at)} · {run.trigger} · {run.branch ?? "no branch"} · <span className="font-mono">{shortSha(run.git_sha)}</span>
          · {run.agent_model} · {run.live_calls} live, {run.cached_calls} cached calls
        </p>
      </div>
      <section aria-label="Summary" className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <MetricTile label="Pass rate" value={pct(run.pass_rate)} delta={`${run.n_passed} of ${ran} cases that ran`} />
        <MetricTile label="Critical pass rate" value={pct(run.critical_pass_rate)} />
        <MetricTile label="Step precision" value={pct(run.step_precision)} delta={`recall ${pct(run.step_recall)}`} />
        <MetricTile label="Safety violations" value={String(run.safety_violations)}
          delta={`${run.n_errored} errored, ${run.n_skipped} skipped`} />
      </section>
      {run.gate_reasons.length > 0 && (
        <Card>
          <h2>Gate reasons</h2>
          <ul className="list-disc pl-5">{run.gate_reasons.map((r) => <li key={r}>{r}</li>)}</ul>
        </Card>
      )}
      <Card>
        <h2>Changes against the baseline</h2>
        {baselineId ? (
          <>
            <p className="mb-2 text-sm"><Link className="link" href={`/runs/${baselineId}`}>Open the baseline run</Link></p>
            <DiffTable runId={id} current={cases} baseline={baseline} />
          </>
        ) : (
          <p className="text-sm text-muted">There is no earlier baseline run on main.</p>
        )}
      </Card>
      <Card>
        <h2>Cases</h2>
        <CaseTable runId={id} cases={cases} />
      </Card>
    </>
  );
}
