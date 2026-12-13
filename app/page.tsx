import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import FailureTaxonomyChart from "@/components/FailureTaxonomyChart";
import GateBadge from "@/components/GateBadge";
import MetricTile from "@/components/MetricTile";
import PassRateTrend from "@/components/PassRateTrend";
import { Card, EmptyState, NoDatabase, PageSkeleton } from "@/components/ui";
import { calibration, mutants } from "@/lib/benchmarks";
import { delta, pct, REPO_URL, when } from "@/lib/format";
import { failureMix, hasDatabase, listRuns, mainRuns } from "@/lib/queries";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: { absolute: "TraceGate: agent eval harness" } };

const HOW = [
  ["1. Run", "A support agent answers 120 cases whose correct answer and correct tool path are computed by code."],
  ["2. Grade", "Every tool call and the final answer are graded, and each failure gets one type."],
  ["3. Gate", "A GitHub check compares the run with main and blocks the merge if quality drops."],
];

export default function Page() {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <Overview />
    </Suspense>
  );
}

async function Overview() {
  const runs = await mainRuns(30);
  const latest = runs[0];
  const [mix, gated] = await Promise.all([
    latest ? failureMix(latest.id) : Promise.resolve([]),
    listRuns(null, null, 50).then((all) => all.find((r) => r.gate_status && r.gate_status !== "n/a")),
  ]);
  const judge = calibration();
  const mutation = mutants();
  const trend = [...runs].reverse().map((r) => ({
    label: when(r.created_at).slice(0, 6), passRate: Number((r.pass_rate * 100).toFixed(1)),
  }));
  const previous = runs[1];

  return (
    <>
      <section className="space-y-3">
        <h1 className="max-w-3xl text-3xl md:text-4xl">
          Grades every tool call an LLM agent makes, and blocks pull requests that make it worse.
        </h1>
        <p className="max-w-2xl text-muted">120 test cases with known correct answers, running entirely on free tiers.</p>
        {gated && (
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <GateBadge status={gated.gate_status} />
            <Link className="link" href={`/runs/${gated.id}`}>Latest gate check, {when(gated.created_at)}</Link>
          </p>
        )}
      </section>

      <section aria-label="Headline numbers" className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <MetricTile label="Pass rate" value={latest ? pct(latest.pass_rate) : "n/a"}
          delta={latest && previous ? `${delta(latest.pass_rate - previous.pass_rate)} vs previous run` : undefined}
          hint="Share of cases that passed on the latest full run on main. Infrastructure errors are excluded." />
        <MetricTile label="Test cases" value="120" delta="36 marked critical" />
        <MetricTile label="Seeded bugs caught"
          value={mutation.state === "ok" ? `${mutation.data.detected}/${mutation.data.total}` : "not run"}
          hint="Deliberately broken agent versions that the gate blocked." />
        <MetricTile label="Judge agreement κ"
          value={judge.state === "ok" ? judge.data.kappa.toFixed(2) : "not run"}
          hint="Cohen's kappa between the LLM judge and human labels." />
      </section>

      {!hasDatabase() ? (
        <NoDatabase />
      ) : !latest ? (
        <EmptyState title="No runs yet. Push a PR or run the nightly workflow.">
          <a className="link" href={`${REPO_URL}#readme`}>Read the setup guide</a>
        </EmptyState>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <h2>What breaks</h2>
            {mix.length ? <FailureTaxonomyChart data={mix} /> : <p className="text-muted">No failures in the latest run.</p>}
          </Card>
          <Card>
            <h2>Pass rate, last {trend.length} runs</h2>
            <PassRateTrend data={trend} baseline={trend.length > 1 ? trend[trend.length - 2].passRate : null} />
          </Card>
        </div>
      )}

      <section>
        <h2>How it works</h2>
        <div className="grid gap-3 md:grid-cols-3">
          {HOW.map(([title, body]) => (
            <Card key={title}>
              <p className="font-medium">{title}</p>
              <p className="mt-1 text-sm text-muted">{body}</p>
            </Card>
          ))}
        </div>
        <p className="mt-3 flex gap-4 text-sm">
          <a className="link" href={REPO_URL}>GitHub</a>
          <Link className="link" href="/methodology">Methodology</Link>
        </p>
      </section>
    </>
  );
}
