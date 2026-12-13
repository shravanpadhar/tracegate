"use client";

import { SunMoon } from "lucide-react";

export default function ThemeToggle() {
  function toggle() {
    const root = document.documentElement;
    const next = root.dataset.theme === "light" ? "dark" : "light";
    root.dataset.theme = next;
    try {
      localStorage.setItem("theme", next);
    } catch {
      // private mode: the choice just is not remembered
    }
  }
  return (
    <button type="button" className="btn w-11 px-0" onClick={toggle} aria-label="Switch light or dark theme">
      <SunMoon size={18} aria-hidden />
    </button>
  );
}
