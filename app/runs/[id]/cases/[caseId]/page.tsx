import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import JsonBlock from "@/components/JsonBlock";
import StepTimeline from "@/components/StepTimeline";
import { Badge, Card, EmptyState, Skeleton, StatusBadge } from "@/components/ui";
import { pct } from "@/lib/format";
import { getCase, getSteps } from "@/lib/queries";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Trace" };

async function Steps({ runId, caseId, expected }: { runId: string; caseId: string; expected: number | null }) {
  const steps = await getSteps(runId, caseId);
  if (steps.length) return <StepTimeline steps={steps} />;
  return <EmptyState title={expected ? "This run has no stored steps (older than retention)." : "The agent made no tool calls."} />;
}

export default async function TraceViewer({ params }: { params: Promise<{ id: string; caseId: string }> }) {
  const { id, caseId } = await params;
  const result = await getCase(id, decodeURIComponent(caseId));
  if (!result) notFound();

  return (
    <>
      <div className="space-y-2">
        <p className="text-sm"><Link className="link" href={`/runs/${id}`}>Back to run</Link></p>
        <h1 className="font-mono">{result.case_id}</h1>
        <p className="flex flex-wrap items-center gap-2">
          <StatusBadge status={result.status} />
          {result.failure_type && <Badge tone={result.status === "passed" ? "warn" : "fail"}>{result.failure_type}</Badge>}
          {result.critical && <Badge tone="warn">critical</Badge>}
          <span className="text-sm text-muted">
            precision {pct(result.step_precision)} · recall {pct(result.step_recall)} · stopped: {result.stopped_reason}
          </span>
        </p>
      </div>
      <Card>
        <h2>Question</h2>
        <p className="break-words">{result.question}</p>
      </Card>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h2>Expected answer</h2>
          <JsonBlock label="Expected" value={result.expected_answer} open />
        </Card>
        <Card>
          <h2>Actual answer</h2>
          <JsonBlock label="Actual" value={result.final_answer} open />
        </Card>
      </div>
      <section>
        <h2>Steps</h2>
        <Suspense fallback={<Skeleton className="h-40" />}>
          <Steps runId={id} caseId={result.case_id} expected={result.n_steps} />
        </Suspense>
      </section>
      {result.judge && (
        <Card>
          <h2>Judge</h2>
          <p>Score {result.judge.score}/5 ({result.judge.pass ? "pass" : "fail"}), {result.judge.model}</p>
          <p className="mt-1 text-sm text-muted">{result.judge.rationale}</p>
        </Card>
      )}
      <Card>
        <h2>LLM calls</h2>
        <table className="data stack">
          <thead>
            <tr><th scope="col">Role</th><th scope="col">Provider</th><th scope="col">Model</th><th scope="col">Source</th><th scope="col">Tokens in / out</th></tr>
          </thead>
          <tbody>
            {result.llm_calls.map((c, i) => (
              <tr key={i}>
                <td data-label="Role">{c.role}</td>
                <td data-label="Provider">{c.provider}</td>
                <td data-label="Model">{c.model}</td>
                <td data-label="Source"><Badge tone="info">{c.cached ? "cached" : "live"}</Badge></td>
                <td data-label="Tokens">{c.tokens_in} / {c.tokens_out}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </>
  );
}
