import { useEffect, useState, useCallback } from "react";
import { Youtube, LogOut, RefreshCw, Users, Loader2, AlertTriangle, Download, UploadCloud, KeyRound } from "lucide-react";
import { DASHBOARD } from "@/constants/testIds";
import { yt, fmtNum, fmtFull } from "@/lib/youtube";
import { exportAnalyticsCsv } from "@/lib/csv";
import { ConnectScreen } from "@/components/youtube/ConnectScreen";
import { KpiPanel } from "@/components/youtube/KpiPanel";
import { ViewsChart } from "@/components/youtube/ViewsChart";
import { TopVideosTable } from "@/components/youtube/TopVideosTable";
import { TrafficSources } from "@/components/youtube/TrafficSources";
import { UploadDialog } from "@/components/youtube/UploadDialog";
import { UploadHistory } from "@/components/youtube/UploadHistory";

const RANGES = [
  { value: 28, label: "28D" },
  { value: 90, label: "90D" },
  { value: 365, label: "1Y" },
];

const RangeSelector = ({ range, onChange }) => (
  <div data-testid={DASHBOARD.rangeSelector} className="flex items-center gap-1 rounded-full border border-white/10 bg-black/30 p-1">
    {RANGES.map((r) => (
      <button
        key={r.value}
        data-testid={`${DASHBOARD.rangeOption}-${r.value}`}
        onClick={() => onChange(r.value)}
        className={`rounded-full px-3.5 py-1.5 font-mono-num text-xs transition-colors duration-200 ${
          range === r.value ? "bg-white text-black" : "text-white/50 hover:text-white/80"
        }`}
      >
        {r.label}
      </button>
    ))}
  </div>
);

const LoadingState = () => (
  <div data-testid={DASHBOARD.loading} className="flex min-h-[60vh] flex-col items-center justify-center gap-3 text-white/50">
    <Loader2 className="h-6 w-6 animate-spin text-primary" />
    <p className="font-mono-num text-sm">Loading analytics…</p>
  </div>
);

const ErrorState = ({ message, onRetry }) => (
  <div data-testid="yt-error-state" className="relative z-10 flex min-h-[70vh] flex-col items-center justify-center gap-4 px-6 text-center">
    <div className="flex h-12 w-12 items-center justify-center rounded-full border border-red-500/30 bg-red-500/10">
      <AlertTriangle className="h-5 w-5 text-red-400" />
    </div>
    <div className="space-y-1">
      <p className="font-display text-lg font-bold text-white">Something went wrong</p>
      <p className="max-w-sm text-sm text-white/55">{message}</p>
    </div>
    <button
      data-testid="yt-error-retry"
      onClick={onRetry}
      className="flex items-center gap-2 rounded-md bg-primary px-5 py-2.5 font-display text-sm font-semibold text-white transition-colors duration-200 hover:bg-[hsl(0_100%_42%)]"
    >
      <RefreshCw className="h-4 w-4" /> Try again
    </button>
  </div>
);

export default function Dashboard() {
  const [config, setConfig] = useState(null);
  const [status, setStatus] = useState(null);
  const [data, setData] = useState(null);
  const [range, setRange] = useState(28);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploads, setUploads] = useState([]);

  const canUpload = status?.can_upload;

  const loadUploads = useCallback(async () => {
    try {
      const res = await yt.uploads();
      setUploads(res.uploads || []);
    } catch (e) { /* non-blocking */ }
  }, []);

  const enableUploads = async () => {
    const { url } = await yt.authUrl();
    window.location.href = url;
  };

  const loadData = useCallback(async (r) => {
    const analytics = await yt.analytics(r);
    setData(analytics);
  }, []);

  const init = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cfg, st] = await Promise.all([yt.config(), yt.status()]);
      setConfig(cfg);
      setStatus(st);
      if (st.connected) {
        loadUploads();
        try {
          await loadData(range);
        } catch (e) {
          if (e?.response?.status === 401) {
            setStatus({ ...st, connected: false });
          } else {
            setError("We couldn't load your analytics. YouTube may be rate-limiting, or the channel has no data in this range yet.");
          }
        }
      }
    } catch (e) {
      setError("Couldn't reach the server. Please try again in a moment.");
    } finally {
      setLoading(false);
    }
  }, [loadData, range, loadUploads]);

  useEffect(() => {
    // clean the ?connected=1 query param after OAuth redirect
    if (window.location.search) {
      window.history.replaceState({}, "", window.location.pathname);
    }
    init();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const changeRange = async (r) => {
    setRange(r);
    setRefreshing(true);
    setError(null);
    try {
      await loadData(r);
    } catch (e) {
      setError("Couldn't load analytics for this range. Please try again.");
    } finally {
      setRefreshing(false);
    }
  };

  const refresh = async () => {
    setRefreshing(true);
    setError(null);
    try {
      await loadData(range);
    } catch (e) {
      setError("Couldn't refresh analytics. Please try again.");
    } finally {
      setRefreshing(false);
    }
  };

  const disconnect = async () => {
    await yt.disconnect();
    setStatus({ ...status, connected: false });
    setData(null);
    setError(null);
  };

  if (loading) return <LoadingState />;

  if (!status?.connected) {
    if (error) return <ErrorState message={error} onRetry={init} />;
    return <ConnectScreen config={config} />;
  }

  const ch = data?.channel;

  return (
    <div data-testid={DASHBOARD.root} className="relative z-10 mx-auto w-full max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <header className="animate-fade-up mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-6">
        <div className="flex items-center gap-4">
          <div className="relative">
            {ch?.thumbnail ? (
              <img
                src={ch.thumbnail}
                alt={ch.title}
                className="h-12 w-12 rounded-full object-cover ring-1 ring-white/20"
              />
            ) : (
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary/15 ring-1 ring-white/20">
                <Youtube className="h-5 w-5 text-primary" />
              </div>
            )}
          </div>
          <div>
            <h1 data-testid={DASHBOARD.channelName} className="font-display text-xl font-bold leading-tight text-white">
              {ch?.title || status?.channel?.title || "Your channel"}
            </h1>
            <p className="mt-0.5 flex items-center gap-1.5 font-mono-num text-xs text-white/50">
              <Users className="h-3 w-3" /> {fmtFull(ch?.subscribers ?? status?.channel?.subscribers ?? 0)} subscribers
              {ch && <span className="text-white/25">·</span>}
              {ch && <span>{fmtNum(ch.videoCount)} videos</span>}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <RangeSelector range={range} onChange={changeRange} />
          {canUpload ? (
            <button
              data-testid={DASHBOARD.uploadOpenButton}
              onClick={() => setUploadOpen(true)}
              className="flex items-center gap-1.5 rounded-md bg-primary px-3 py-2 text-xs font-semibold text-white transition-colors duration-200 hover:bg-[hsl(0_100%_42%)]"
            >
              <UploadCloud className="h-3.5 w-3.5" /> Upload
            </button>
          ) : (
            <button
              data-testid={DASHBOARD.enableUploadsButton}
              onClick={enableUploads}
              className="flex items-center gap-1.5 rounded-md border border-primary/40 bg-primary/15 px-3 py-2 text-xs font-semibold text-white transition-colors duration-200 hover:bg-primary/25"
              title="Reconnect to grant upload permission"
            >
              <KeyRound className="h-3.5 w-3.5" /> Enable uploads
            </button>
          )}
          <button
            data-testid={DASHBOARD.exportButton}
            onClick={() => data && exportAnalyticsCsv(data)}
            disabled={!data}
            className="flex items-center gap-1.5 rounded-md border border-white/10 bg-white/5 px-3 py-2 text-xs font-medium text-white/60 transition-colors duration-200 hover:bg-white/10 hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
            title="Export CSV"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
          <button
            data-testid={DASHBOARD.refreshButton}
            onClick={refresh}
            className="flex h-9 w-9 items-center justify-center rounded-md border border-white/10 bg-white/5 text-white/60 transition-colors duration-200 hover:bg-white/10 hover:text-white"
            title="Refresh"
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`} />
          </button>
          <button
            data-testid={DASHBOARD.disconnectButton}
            onClick={disconnect}
            className="flex items-center gap-1.5 rounded-md border border-white/10 bg-white/5 px-3 py-2 text-xs font-medium text-white/60 transition-colors duration-200 hover:border-red-500/30 hover:bg-red-500/10 hover:text-red-300"
          >
            <LogOut className="h-3.5 w-3.5" /> Disconnect
          </button>
        </div>
      </header>

      {data ? (
        <div className="space-y-6">
          <div className="animate-fade-up" style={{ animationDelay: "0.05s" }}>
            <KpiPanel overview={data.overview} />
          </div>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="animate-fade-up lg:col-span-8" style={{ animationDelay: "0.1s" }}>
              <ViewsChart data={data.timeseries} />
            </div>
            <div className="animate-fade-up lg:col-span-4" style={{ animationDelay: "0.15s" }}>
              <TopVideosTable videos={data.topVideos} />
            </div>
            <div className="animate-fade-up lg:col-span-12" style={{ animationDelay: "0.2s" }}>
              <TrafficSources sources={data.trafficSources} />
            </div>
            {uploads.length > 0 && (
              <div className="animate-fade-up lg:col-span-12" style={{ animationDelay: "0.25s" }}>
                <UploadHistory uploads={uploads} />
              </div>
            )}
          </div>
        </div>
      ) : error ? (
        <ErrorState message={error} onRetry={refresh} />
      ) : (
        <LoadingState />
      )}

      <UploadDialog open={uploadOpen} onOpenChange={setUploadOpen} onUploaded={() => { refresh(); loadUploads(); }} />
    </div>
  );
}
