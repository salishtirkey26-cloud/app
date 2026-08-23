import { Radio } from "lucide-react";
import { DASHBOARD } from "@/constants/testIds";
import { fmtNum } from "@/lib/youtube";

const BAR_COLORS = [
  "#FF0000", "#F97316", "#EAB308", "#10B981",
  "#06B6D4", "#8B5CF6", "#EC4899", "#64748B",
];

export const TrafficSources = ({ sources }) => {
  const top = (sources || []).slice(0, 8);
  return (
    <div
      data-testid={DASHBOARD.trafficSources}
      className="flex h-full flex-col rounded-lg border border-white/10 bg-[hsl(240_5%_8%)]"
    >
      <div className="flex items-center gap-2.5 border-b border-white/10 px-5 py-4">
        <Radio className="h-4 w-4 text-primary" />
        <h3 className="font-display text-base font-bold text-white">Traffic sources</h3>
        <span className="ml-auto font-mono-num text-xs text-white/40">by views</span>
      </div>

      {top.length === 0 ? (
        <div className="flex flex-1 items-center justify-center p-10 text-sm text-white/40">
          No traffic data for this range yet.
        </div>
      ) : (
        <div className="flex flex-col gap-4 p-5">
          {top.map((s, i) => (
            <div key={s.source} data-testid={DASHBOARD.trafficRow} className="space-y-1.5">
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-2 text-white/80">
                  <span className="h-2 w-2 rounded-full" style={{ backgroundColor: BAR_COLORS[i % BAR_COLORS.length] }} />
                  {s.label}
                </span>
                <span className="font-mono-num text-white/55">
                  {fmtNum(s.views)} <span className="text-white/35">· {s.pct}%</span>
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
                <div
                  className="h-full rounded-full transition-[width] duration-500"
                  style={{ width: `${Math.max(s.pct, 1.5)}%`, backgroundColor: BAR_COLORS[i % BAR_COLORS.length] }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
