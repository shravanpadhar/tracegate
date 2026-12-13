import { AlertTriangle, Check, CircleSlash, Database, HelpCircle, Inbox, X } from "lucide-react";
import type { ReactNode } from "react";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`card ${className}`}>{children}</div>;
}

const TONES = {
  pass: "border-pass/50 text-pass", fail: "border-fail/50 text-fail", warn: "border-warn/50 text-warn",
  info: "border-info/50 text-info", muted: "border-border text-muted",
};
export type Tone = keyof typeof TONES;

export function Badge({ tone = "muted", icon, children }: { tone?: Tone; icon?: ReactNode; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${TONES[tone]}`}>
      {icon}
      {children}
    </span>
  );
}

// Status is never shown by colour alone: icon + word.
const STATUS: Record<string, [Tone, typeof Check, string]> = {
  passed: ["pass", Check, "Passed"], failed: ["fail", X, "Failed"],
  errored: ["warn", AlertTriangle, "Errored"], skipped_budget: ["muted", CircleSlash, "Skipped"],
};

export function StatusBadge({ status }: { status: string }) {
  const [tone, Icon, word] = STATUS[status] ?? ["muted", HelpCircle, status];
  return <Badge tone={tone} icon={<Icon size={12} aria-hidden />}>{word}</Badge>;
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center gap-2 py-10 text-center">
      <Inbox aria-hidden className="text-muted" />
      <p className="font-medium">{title}</p>
      {children && <div className="text-sm text-muted">{children}</div>}
    </div>
  );
}

export function NoDatabase() {
  return (
    <div className="card flex flex-col items-center gap-2 py-10 text-center">
      <Database aria-hidden className="text-muted" />
      <p className="font-medium">No database configured</p>
      <p className="text-sm text-muted">Set DATABASE_URL to show recorded runs.</p>
    </div>
  );
}

export function Skeleton({ className = "h-24" }: { className?: string }) {
  return <div aria-hidden className={`skeleton ${className}`} />;
}

export function PageSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading" className="space-y-4">
      <Skeleton className="h-10 w-2/3" />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => <Skeleton key={i} />)}
      </div>
      <Skeleton className="h-64" />
    </div>
  );
}

/** Opens on hover, focus and tap, so nothing is hover-only. */
export function Tooltip({ text, children }: { text: string; children: ReactNode }) {
  return (
    <details className="group relative inline-block">
      <summary className="cursor-help list-none">{children}</summary>
      <span role="note" className="absolute left-0 top-full z-10 mt-1 w-56 rounded-lg border border-border bg-bg p-2 text-xs text-muted">
        {text}
      </span>
    </details>
  );
}
