"use client";

import { ArrowDown, ArrowUp } from "lucide-react";
import { useState } from "react";

type Sort<T> = { key: keyof T; asc: boolean } | null;

export function useSort<T>(rows: T[]) {
  const [sort, setSort] = useState<Sort<T>>(null);
  const sorted = sort
    ? [...rows].sort((a, b) => {
        const x = a[sort.key] ?? "";
        const y = b[sort.key] ?? "";
        const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
        return sort.asc ? order : -order;
      })
    : rows;
  const toggle = (key: keyof T) => setSort({ key, asc: sort?.key === key ? !sort.asc : true });
  return { sorted, sort, toggle };
}

// A module-level component, so React keeps the button (and its keyboard focus) across re-sorts.
export function SortHeader<T>({ field, sort, toggle, children }: {
  field: keyof T; sort: Sort<T>; toggle: (key: keyof T) => void; children: string;
}) {
  const active = sort?.key === field;
  return (
    <th scope="col" aria-sort={active ? (sort.asc ? "ascending" : "descending") : "none"}>
      <button type="button" className="inline-flex min-h-8 items-center gap-1" onClick={() => toggle(field)}>
        {children}
        {active && (sort.asc ? <ArrowUp size={12} aria-hidden /> : <ArrowDown size={12} aria-hidden />)}
      </button>
    </th>
  );
}
