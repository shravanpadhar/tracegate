"use client";

import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

type Point = { label: string; passRate: number };

export default function PassRateTrend({ data, baseline }: { data: Point[]; baseline: number | null }) {
  const summary = data.length ? `latest ${data[data.length - 1].passRate}% over ${data.length} runs` : "no runs";
  return (
    <figure aria-label={`Pass rate trend: ${summary}`}>
      <div aria-hidden className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ left: -16, right: 8, top: 8 }}>
            <CartesianGrid stroke="rgb(var(--border))" vertical={false} />
            <XAxis dataKey="label" tick={{ fill: "rgb(var(--muted))", fontSize: 11 }} minTickGap={24} />
            <YAxis domain={[0, 100]} unit="%" tick={{ fill: "rgb(var(--muted))", fontSize: 11 }} />
            <Tooltip contentStyle={{ background: "rgb(var(--surface))", border: "1px solid rgb(var(--border))" }} />
            {baseline != null && (
              <ReferenceLine y={baseline} stroke="rgb(var(--warn))" strokeDasharray="4 4" />
            )}
            <Line type="monotone" dataKey="passRate" name="Pass rate" stroke="rgb(var(--accent))" strokeWidth={2}
              isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <table className="sr-only">
        <caption>Pass rate per run</caption>
        <thead><tr><th scope="col">Run</th><th scope="col">Pass rate</th></tr></thead>
        <tbody>{data.map((d, i) => <tr key={i}><th scope="row">{d.label}</th><td>{d.passRate}%</td></tr>)}</tbody>
      </table>
    </figure>
  );
}
