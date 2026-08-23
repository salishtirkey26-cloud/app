import { Eye, Clock, Users, Timer, TrendingUp, TrendingDown } from "lucide-react";
import { DASHBOARD } from "@/constants/testIds";
import { fmtNum, fmtFull, fmtWatchTime, fmtDuration } from "@/lib/youtube";

const Cell = ({ testid, icon: Icon, label, value, sub, positive, className }) => (
  <div
    data-testid={testid}
    className={`group relative flex flex-col justify-between gap-6 p-6 transition-colors duration-200 hover:bg-[hsl(240_4%_11%)] ${className}`}
  >
    <div className="flex items-center justify-between">
      <span className="text-xs uppercase tracking-[0.15em] text-white/40">{label}</span>
      <Icon className="h-4 w-4 text-white/30 transition-colors duration-200 group-hover:text-primary" />
    </div>
    <div className="space-y-1">
      <div className="font-mono-num text-3xl font-bold tracking-tight text-white">{value}</div>
      {sub && (
        <div
          className={`flex items-center gap-1 font-mono-num text-xs ${
            positive === undefined ? "text-white/40" : positive ? "text-emerald-400" : "text-red-400"
          }`}
        >
          {positive !== undefined && (positive ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />)}
          {sub}
        </div>
      )}
    </div>
  </div>
);

export const KpiPanel = ({ overview }) => {
  const net = overview.netSubscribers;
  return (
    <div className="overflow-hidden rounded-lg border border-white/10 bg-[hsl(240_5%_8%)]">
      <div className="grid grid-cols-1 divide-y divide-white/10 sm:grid-cols-2 sm:divide-y-0 lg:grid-cols-4">
        <Cell
          testid={DASHBOARD.kpiViews}
          icon={Eye}
          label="Views"
          value={fmtNum(overview.views)}
          sub={fmtFull(overview.views) + " total"}
          className="border-white/10 sm:border-r sm:border-b lg:border-b-0"
        />
        <Cell
          testid={DASHBOARD.kpiWatchTime}
          icon={Clock}
          label="Watch time"
          value={fmtWatchTime(overview.watchTimeMinutes)}
          sub={fmtFull(overview.watchTimeMinutes) + " min"}
          className="border-white/10 sm:border-b lg:border-r lg:border-b-0"
        />
        <Cell
          testid={DASHBOARD.kpiSubscribers}
          icon={Users}
          label="Subscribers"
          value={(net >= 0 ? "+" : "") + fmtNum(net)}
          sub={`+${fmtFull(overview.subscribersGained)} / -${fmtFull(overview.subscribersLost)}`}
          positive={net >= 0}
          className="border-white/10 sm:border-r"
        />
        <Cell
          testid={DASHBOARD.kpiAvgDuration}
          icon={Timer}
          label="Avg view duration"
          value={fmtDuration(overview.avgViewDurationSeconds)}
          sub="mm:ss per view"
        />
      </div>
    </div>
  );
};
