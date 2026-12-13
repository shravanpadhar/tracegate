"use client";

import { Loader2, Play } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import StepTimeline from "@/components/StepTimeline";
import { Badge, Card, StatusBadge } from "@/components/ui";
import type { CaseStatus, Step } from "@/lib/types";

type SuiteCase = { id: string; question: string; tags: string[] };
type Outcome = {
  run_id: string | null;
  remaining: number;
  note: string | null;
  result: {
    case_id: string;
    status: CaseStatus;
    failure_type: string | null;
    final_answer: { status: string; answer_text: string } | null;
    judge: { score: number; rationale: string } | null;
    steps: Step[];
  };
};

const SUGGESTED = ["T4-refund-001", "T7-injection-001", "T5-notfound-001"];

export default function Playground() {
  const [cases, setCases] = useState<SuiteCase[]>([]);
  const [caseId, setCaseId] = useState("");
  const [question, setQuestion] = useState("");
  const [seconds, setSeconds] = useState<number | null>(null);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [error, setError] = useState("");
  const running = seconds !== null;

  useEffect(() => {
    fetch("/api/py/suite")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error())))
      .then(setCases)
      .catch(() => setError("The playground API is unavailable; try a recorded trace."));
  }, []);

  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setSeconds((s) => (s === null ? s : s + 1)), 1000);
    return () => clearInterval(timer);
  }, [running]);

  const selected = cases.find((c) => c.id === caseId);

  async function run() {
    setSeconds(0);
    setOutcome(null);
    setError("");
    try {
      const res = await fetch("/api/py/playground/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(caseId ? { case_id: caseId } : { question }),
      });
      const body = await res.json().catch(() => ({}));
      if (res.ok) setOutcome(body as Outcome);
      else if (res.status === 429) {
        const at = new Date(Date.now() + body.retry_after * 1000);
        setError(`Daily demo limit reached. Resets at ${at.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} your time. Browse recorded runs meanwhile.`);
      } else setError(typeof body.detail === "string" ? body.detail : "AI provider unavailable; try a recorded trace.");
    } catch {
      setError("AI provider unavailable; try a recorded trace.");
    } finally {
      setSeconds(null);
    }
  }

  return (
    <>
      <h1>Playground</h1>
      <p className="text-muted">Run the agent live and see the graded trace. Runs are stored and visible to others, so do not type personal information.</p>
      <Card className="space-y-3">
        <div className="flex flex-wrap gap-2" aria-label="Suggested cases">
          {SUGGESTED.map((id) => (
            <button key={id} type="button" className={`btn font-mono ${caseId === id ? "border-accent" : ""}`}
              aria-pressed={caseId === id} onClick={() => { setCaseId(id); setQuestion(""); }}>
              {id}
            </button>
          ))}
        </div>
        <label className="block text-sm text-muted">
          Pick a suite case (type to search)
          <input className="field mt-1" list="suite-cases" placeholder="e.g. refund" value={caseId}
            onChange={(e) => { setCaseId(e.target.value); setQuestion(""); }} />
          <datalist id="suite-cases">
            {cases.map((c) => <option key={c.id} value={c.id}>{c.question}</option>)}
          </datalist>
        </label>
        {selected && <p className="text-sm">{selected.question}</p>}
        <label className="block text-sm text-muted">
          Or ask your own question ({question.length}/500)
          <textarea className="field mt-1" rows={2} maxLength={500} value={question}
            onChange={(e) => { setQuestion(e.target.value); setCaseId(""); }} />
        </label>
        <button type="button" className="btn-primary" onClick={run} disabled={running || (!selected && !question.trim())}>
          {running ? <Loader2 size={16} aria-hidden className="animate-spin" /> : <Play size={16} aria-hidden />}
          {running ? "Running" : "Run"}
        </button>
      </Card>

      <div aria-live="polite" className="space-y-4">
        {running && <p className="text-muted">Running the agent, {seconds}s elapsed…</p>}
        {error && (
          <Card className="border-fail/50">
            <p>{error}</p>
            <p className="mt-2"><Link className="link" href="/runs">Browse recorded runs</Link></p>
          </Card>
        )}
        {outcome && (
          <>
            <Card className="space-y-2">
              <p className="flex flex-wrap items-center gap-2">
                <StatusBadge status={outcome.result.status} />
                {outcome.result.failure_type && <Badge tone="fail">{outcome.result.failure_type}</Badge>}
                <span className="text-sm text-muted">{outcome.remaining} runs left today</span>
              </p>
              {outcome.note && <p className="text-sm text-warn">{outcome.note}</p>}
              <p>{outcome.result.final_answer?.answer_text ?? "The agent did not submit an answer."}</p>
              {outcome.result.judge && (
                <p className="text-sm text-muted">Judge {outcome.result.judge.score}/5: {outcome.result.judge.rationale}</p>
              )}
              {outcome.run_id && (
                <p><Link className="link" href={`/runs/${outcome.run_id}/cases/${encodeURIComponent(outcome.result.case_id)}`}>Permanent link to this trace</Link></p>
              )}
            </Card>
            <StepTimeline steps={outcome.result.steps} />
          </>
        )}
      </div>
    </>
  );
}
