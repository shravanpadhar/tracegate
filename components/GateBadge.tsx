import { AlertTriangle, Check, Info, X } from "lucide-react";
import type { GateStatus } from "@/lib/types";
import { Badge } from "./ui";

export default function GateBadge({ status }: { status: GateStatus | null }) {
  if (status === "pass") return <Badge tone="pass" icon={<Check size={12} aria-hidden />}>Gate passed</Badge>;
  if (status === "fail") return <Badge tone="fail" icon={<X size={12} aria-hidden />}>Gate failed</Badge>;
  if (status === "inconclusive")
    return <Badge tone="warn" icon={<AlertTriangle size={12} aria-hidden />}>Inconclusive</Badge>;
  return <Badge tone="info" icon={<Info size={12} aria-hidden />}>Not gated</Badge>;
}
