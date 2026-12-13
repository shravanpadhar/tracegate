"use client";

import { AlertTriangle } from "lucide-react";

export default function ErrorState({ reset }: { error: Error; reset: () => void }) {
  return (
    <div role="alert" className="card flex flex-col items-center gap-3 py-10 text-center">
      <AlertTriangle aria-hidden className="text-warn" />
      <p className="font-medium">Couldn&apos;t reach the database (it may be waking up).</p>
      <button type="button" className="btn" onClick={reset}>Retry</button>
    </div>
  );
}
