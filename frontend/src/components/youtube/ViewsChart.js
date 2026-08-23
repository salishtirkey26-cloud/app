import { useState } from "react";
import {
  AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from "recharts";
import { DASHBOARD } from "@/constants/testIds";
import { fmtNum, fmtDate, fmtFull } from "@/lib/youtube";

const METRICS = [
  { key: "views", label: "Views" },
  { key: "subscribers", label: "Subscribers" },
  { key: "watchTimeMinutes", label: "Watch time" },
];

const ChartTooltip = ({ active, payload, label, metricLabel }) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-md border border-white/15 bg-[hsl(240_5%_10%)] px-3 py-2 shadow-xl backdrop-blur">
      <p className="mb-1 font-mono-num text-[11px] uppercase tracking-wider text-white/45">{fmtDate(label)}</p>
      <p className="font-mono-num text-sm font-semibold text-white">
        {fmtFull(payload[0].value)} <span className="text-white/50">{metricLabel.toLowerCase()}</span>
      </p>
    </div>
  );
};

export const ViewsChart = ({ data }) => {
  const [metric, setMetric] = useState("views");
  const active = METRICS.find((m) => m.key === metric);

  return (
    <div
      data-testid={DASHBOARD.mainChart}
      className="flex h-full flex-col rounded-lg border border-white/10 bg-[hsl(240_5%_8%)] p-5 sm:p-6"
    >
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="font-display text-base font-bold text-white">Performance over time</h3>
          <p className="mt-0.5 text-xs text-white/45">Daily {active.label.toLowerCase()} across the selected range</p>
        </div>
        <div
          data-testid={DASHBOARD.metricToggle}
          className="flex items-center gap-1 rounded-full border border-white/10 bg-black/30 p-1"
        >
          {METRICS.map((m) => (
            <button
              key={m.key}
              onClick={() => setMetric(m.key)}
              className={`rounded-full px-3 py-1 font-mono-num text-xs transition-colors duration-200 ${
                metric === m.key ? "bg-primary text-white" : "text-white/50 hover:text-white/80"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      <div className="h-[300px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 4, right: 4, left: -12, bottom: 0 }}>
            <defs>
              <linearGradient id="grad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#FF0000" stopOpacity={0.45} />
                <stop offset="100%" stopColor="#FF0000" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#27272A" vertical={false} />
            <XAxis
              dataKey="date"
              tickFormatter={fmtDate}
              tick={{ fill: "#71717A", fontSize: 11, fontFamily: "JetBrains Mono" }}
              axisLine={false}
              tickLine={false}
              minTickGap={40}
            />
            <YAxis
              tickFormatter={fmtNum}
              tick={{ fill: "#71717A", fontSize: 11, fontFamily: "JetBrains Mono" }}
              axisLine={false}
              tickLine={false}
              width={48}
            />
            <Tooltip content={<ChartTooltip metricLabel={active.label} />} cursor={{ stroke: "#FF0000", strokeOpacity: 0.3 }} />
            <Area
              type="monotone"
              dataKey={metric}
              stroke="#FF0000"
              strokeWidth={2}
              fill="url(#grad)"
              activeDot={{ r: 4, fill: "#FF0000", stroke: "#fff", strokeWidth: 1 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
