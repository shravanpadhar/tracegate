import type { Step } from "@/lib/types";
import StepCard from "./StepCard";

export default function StepTimeline({ steps }: { steps: Step[] }) {
  return (
    <ol className="space-y-3 border-l-2 border-border pl-3 md:pl-5">
      {steps.map((step) => (
        <li key={step.idx}><StepCard step={step} /></li>
      ))}
    </ol>
  );
}
