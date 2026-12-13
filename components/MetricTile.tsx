import { Info } from "lucide-react";
import { Tooltip } from "./ui";

export default function MetricTile({ label, value, delta, hint }: {
  label: string; value: string; delta?: string; hint?: string;
}) {
  return (
    <div className="card">
      <div className="flex items-center gap-1 text-sm text-muted">
        {label}
        {hint && (
          <Tooltip text={hint}>
            <Info size={14} aria-label={`About ${label}`} />
          </Tooltip>
        )}
      </div>
      <div className="mt-1 font-mono text-2xl tabular-nums md:text-3xl">{value}</div>
      {delta && <div className="mt-1 text-xs text-muted">{delta}</div>}
    </div>
  );
}
