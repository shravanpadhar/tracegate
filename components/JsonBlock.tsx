"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

export default function JsonBlock({ label, value, open = false }: { label: string; value: unknown; open?: boolean }) {
  const [copied, setCopied] = useState(false);
  const text = JSON.stringify(value, null, 2) ?? "null";

  async function copy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <details open={open} className="rounded-lg border border-border bg-bg">
      <summary className="flex min-h-11 cursor-pointer items-center px-3 text-sm text-muted">{label}</summary>
      <div className="border-t border-border p-3">
        <button type="button" className="btn mb-2" onClick={copy}>
          {copied ? <Check size={14} aria-hidden /> : <Copy size={14} aria-hidden />}
          {copied ? "Copied" : "Copy"}
        </button>
        <pre tabIndex={0} className="max-h-72 overflow-auto whitespace-pre-wrap break-words font-mono text-xs">{text}</pre>
      </div>
    </details>
  );
}
