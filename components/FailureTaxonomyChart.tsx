"use client";

import { Bar, BarChart, LabelList, ResponsiveContainer, XAxis, YAxis } from "recharts";

export default function FailureTaxonomyChart({ data }: { data: { type: string; count: number }[] }) {
  const sorted = [...data].sort((a, b) => b.count - a.count);
  return (
    <figure aria-label={`Failure types: ${sorted.map((d) => `${d.type} ${d.count}`).join(", ")}`}>
      <div aria-hidden style={{ height: Math.max(120, sorted.length * 34) }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={sorted} layout="vertical" margin={{ right: 32 }}>
            <XAxis type="number" hide allowDecimals={false} />
            <YAxis type="category" dataKey="type" width={170} axisLine={false} tickLine={false}
              tick={{ fill: "rgb(var(--muted))", fontSize: 11 }} />
            <Bar dataKey="count" fill="rgb(var(--fail))" radius={4} isAnimationActive={false}>
              <LabelList dataKey="count" position="right" fill="rgb(var(--text))" fontSize={12} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <table className="sr-only">
        <caption>Failed cases by failure type</caption>
        <thead><tr><th scope="col">Type</th><th scope="col">Cases</th></tr></thead>
        <tbody>{sorted.map((d) => <tr key={d.type}><th scope="row">{d.type}</th><td>{d.count}</td></tr>)}</tbody>
      </table>
    </figure>
  );
}
