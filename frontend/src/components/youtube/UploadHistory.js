import { History, ExternalLink, Lock, Globe, LinkIcon } from "lucide-react";
import { DASHBOARD } from "@/constants/testIds";

const PRIVACY_BADGE = {
  public: { icon: Globe, label: "Public", cls: "text-emerald-300 border-emerald-500/30 bg-emerald-500/10" },
  unlisted: { icon: LinkIcon, label: "Unlisted", cls: "text-sky-300 border-sky-500/30 bg-sky-500/10" },
  private: { icon: Lock, label: "Private", cls: "text-white/60 border-white/15 bg-white/5" },
};

const fmtWhen = (iso) => {
  try {
    return new Date(iso).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  } catch { return ""; }
};

export const UploadHistory = ({ uploads }) => {
  if (!uploads || uploads.length === 0) return null;
  return (
    <div
      data-testid={DASHBOARD.uploadHistory}
      className="flex h-full flex-col rounded-lg border border-white/10 bg-[hsl(240_5%_8%)]"
    >
      <div className="flex items-center gap-2.5 border-b border-white/10 px-5 py-4">
        <History className="h-4 w-4 text-primary" />
        <h3 className="font-display text-base font-bold text-white">Your uploads</h3>
        <span className="ml-auto font-mono-num text-xs text-white/40">{uploads.length} from this dashboard</span>
      </div>
      <div className="divide-y divide-white/[0.06]">
        {uploads.map((u) => {
          const badge = PRIVACY_BADGE[u.privacy] || PRIVACY_BADGE.private;
          const Icon = badge.icon;
          return (
            <a
              key={u.video_id}
              data-testid={DASHBOARD.uploadHistoryRow}
              href={u.url}
              target="_blank"
              rel="noopener noreferrer"
              className="group flex items-center gap-4 px-4 py-3 transition-[background-color,transform] duration-200 hover:-translate-y-0.5 hover:bg-[hsl(240_4%_11%)]"
            >
              <div className="relative h-11 w-20 shrink-0 overflow-hidden rounded border border-white/10 bg-black">
                {u.thumbnail_url && (
                  <img src={u.thumbnail_url} alt={u.title} className="h-full w-full object-cover" loading="lazy" />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-white/90 group-hover:text-white">{u.title}</p>
                <p className="mt-0.5 font-mono-num text-[11px] text-white/40">{fmtWhen(u.created_at)}</p>
              </div>
              <span className={`hidden shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] sm:flex ${badge.cls}`}>
                <Icon className="h-3 w-3" /> {badge.label}
              </span>
              <ExternalLink className="h-4 w-4 shrink-0 text-white/30 group-hover:text-white/70" />
            </a>
          );
        })}
      </div>
    </div>
  );
};
