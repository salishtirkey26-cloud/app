import { fmtDuration } from "@/lib/youtube";

const esc = (v) => {
  const s = String(v ?? "");
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

const rows = (arr) => arr.map((r) => r.map(esc).join(",")).join("\n");

export const exportAnalyticsCsv = (data) => {
  const { channel, overview, timeseries, topVideos, trafficSources, range } = data;
  const d = overview.deltas || {};
  const blocks = [];

  blocks.push(rows([
    [`YouTube Analytics Export`],
    [`Channel`, channel.title],
    [`Range (days)`, range],
    [`Generated`, new Date().toISOString()],
  ]));

  blocks.push(rows([
    [],
    ["Overview", "Value", "Change vs previous period (%)"],
    ["Views", overview.views, d.views ?? "n/a"],
    ["Watch time (minutes)", overview.watchTimeMinutes, d.watchTimeMinutes ?? "n/a"],
    ["Net subscribers", overview.netSubscribers, d.netSubscribers ?? "n/a"],
    ["Subscribers gained", overview.subscribersGained, ""],
    ["Subscribers lost", overview.subscribersLost, ""],
    ["Avg view duration", fmtDuration(overview.avgViewDurationSeconds), d.avgViewDurationSeconds ?? "n/a"],
  ]));

  blocks.push(rows([
    [],
    ["Daily", "Views", "Watch time (min)", "Net subscribers"],
    ...timeseries.map((t) => [t.date, t.views, t.watchTimeMinutes, t.subscribers]),
  ]));

  blocks.push(rows([
    [],
    ["Traffic source", "Views", "Share (%)"],
    ...(trafficSources || []).map((s) => [s.label, s.views, s.pct]),
  ]));

  blocks.push(rows([
    [],
    ["Top video", "Video ID", "Views", "Watch time (min)", "Avg duration", "Likes"],
    ...topVideos.map((v) => [v.title, v.videoId, v.views, v.watchTimeMinutes, fmtDuration(v.avgViewDurationSeconds), v.likes]),
  ]));

  const csv = blocks.join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const safe = channel.title.replace(/[^a-z0-9]+/gi, "-").toLowerCase();
  a.href = url;
  a.download = `${safe}-youtube-analytics-${range}d.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
};
