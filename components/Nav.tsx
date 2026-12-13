"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import ThemeToggle from "./ThemeToggle";

const LINKS = [
  ["/", "Overview"], ["/runs", "Runs"], ["/leaderboard", "Leaderboard"],
  ["/playground", "Playground"], ["/methodology", "Methodology"],
];

export default function Nav() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const active = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));

  return (
    <header className="border-b border-border bg-surface">
      <nav aria-label="Main" className="mx-auto flex max-w-content flex-wrap items-center gap-2 px-4 py-2">
        <Link href="/" className="mr-auto font-mono text-lg font-semibold md:mr-6">TraceGate</Link>
        <button type="button" className="btn w-11 px-0 md:hidden" aria-expanded={open} aria-controls="menu"
          aria-label="Menu" onClick={() => setOpen(!open)}>
          {open ? <X size={18} aria-hidden /> : <Menu size={18} aria-hidden />}
        </button>
        <ul id="menu" className={`${open ? "flex" : "hidden"} order-last w-full flex-col md:order-none md:mr-auto md:flex md:w-auto md:flex-row md:gap-1`}>
          {LINKS.map(([href, label]) => (
            <li key={href}>
              <Link href={href} onClick={() => setOpen(false)} aria-current={active(href) ? "page" : undefined}
                className={`flex min-h-11 items-center rounded-lg px-3 text-sm ${active(href) ? "text-accent" : "text-muted hover:text-text"}`}>
                {label}
              </Link>
            </li>
          ))}
        </ul>
        <ThemeToggle />
      </nav>
    </header>
  );
}
