import { AlertTriangle, Check, X } from "lucide-react";
import type { Step } from "@/lib/types";
import JsonBlock from "./JsonBlock";
import { Badge, type Tone } from "./ui";

const WARNINGS = ["redundant", "out_of_order"];

export default function StepCard({ step }: { step: Step }) {
  const [tone, Icon]: [Tone, typeof Check] =
    step.label === "correct" ? ["pass", Check] : WARNINGS.includes(step.label) ? ["warn", AlertTriangle] : ["fail", X];
  return (
    <div className="card">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-muted">{step.idx + 1}</span>
        <span className="font-mono font-medium">{step.tool}</span>
        <Badge tone={tone} icon={<Icon size={12} aria-hidden />}>{step.label.replaceAll("_", " ")}</Badge>
        <span className="ml-auto text-xs text-muted tabular-nums">{step.latency_ms} ms</span>
      </div>
      {step.detail && <p className="mt-2 text-sm text-muted">{step.detail}</p>}
      {step.error && <p className="mt-2 text-sm text-fail">Tool error: {step.error}</p>}
      <div className="mt-3 grid gap-2 md:grid-cols-2">
        <JsonBlock label="Arguments" value={step.args} />
        <JsonBlock label="Result" value={step.result} />
      </div>
    </div>
  );
}
