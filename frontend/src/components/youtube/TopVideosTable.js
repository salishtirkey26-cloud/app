import { PlaySquare } from "lucide-react";
import { DASHBOARD } from "@/constants/testIds";
import { fmtNum, fmtWatchTime, fmtDuration } from "@/lib/youtube";

export const TopVideosTable = ({ videos }) => {
  return (
    <div className="flex h-full flex-col rounded-lg border border-white/10 bg-[hsl(240_5%_8%)]">
      <div className="flex items-center gap-2.5 border-b border-white/10 px-5 py-4">
        <PlaySquare className="h-4 w-4 text-primary" />
        <h3 className="font-display text-base font-bold text-white">Top videos</h3>
        <span className="ml-auto font-mono-num text-xs text-white/40">by views</span>
      </div>

      {videos.length === 0 ? (
        <div className="flex flex-1 items-center justify-center p-10 text-sm text-white/40">
          No video data for this range yet.
        </div>
      ) : (
        <div data-testid={DASHBOARD.topVideosTable} className="divide-y divide-white/[0.06]">
          {videos.map((v, i) => (
            <a
              key={v.videoId}
              data-testid={DASHBOARD.topVideoRow}
              href={`https://youtube.com/watch?v=${v.videoId}`}
              target="_blank"
              rel="noopener noreferrer"
              className="group flex items-center gap-4 px-4 py-3 transition-[background-color,transform] duration-200 hover:-translate-y-0.5 hover:bg-[hsl(240_4%_11%)]"
            >
              <span className="w-4 shrink-0 font-mono-num text-xs text-white/30">{i + 1}</span>
              <div className="relative h-11 w-20 shrink-0 overflow-hidden rounded border border-white/10 bg-black">
                {v.thumbnail && (
                  <img src={v.thumbnail} alt={v.title} className="h-full w-full object-cover" loading="lazy" />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-white/90 group-hover:text-white">{v.title}</p>
                <p className="mt-0.5 font-mono-num text-[11px] text-white/40">
                  {fmtDuration(v.avgViewDurationSeconds)} avg · {fmtWatchTime(v.watchTimeMinutes)}
                </p>
              </div>
              <div className="shrink-0 text-right">
                <p className="font-mono-num text-sm font-semibold text-white">{fmtNum(v.views)}</p>
                <p className="font-mono-num text-[11px] text-white/40">views</p>
              </div>
            </a>
          ))}
        </div>
      )}
    </div>
  );
};
