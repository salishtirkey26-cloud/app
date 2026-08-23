import { useState } from "react";
import { Youtube, Copy, Check, ArrowRight, ShieldCheck, KeyRound, Loader2 } from "lucide-react";
import { DASHBOARD } from "@/constants/testIds";
import { yt } from "@/lib/youtube";

const Step = ({ n, title, children }) => (
  <div className="flex gap-4">
    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-white/15 bg-white/5 font-mono-num text-xs text-white/70">
      {n}
    </div>
    <div className="space-y-1.5 pt-0.5">
      <p className="font-display text-sm font-semibold text-white/90">{title}</p>
      <div className="text-sm leading-relaxed text-white/55">{children}</div>
    </div>
  </div>
);

export const ConnectScreen = ({ config }) => {
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(false);
  const ready = config?.credentials_configured;
  const redirectUri = config?.redirect_uri || "";

  const copy = () => {
    navigator.clipboard.writeText(redirectUri);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const connect = async () => {
    setLoading(true);
    try {
      const { url } = await yt.authUrl();
      window.location.href = url;
    } catch (e) {
      setLoading(false);
    }
  };

  return (
    <div
      data-testid={DASHBOARD.connectScreen}
      className="relative z-10 mx-auto grid min-h-[calc(100vh-1px)] w-full max-w-6xl grid-cols-1 items-center gap-10 px-6 py-16 lg:grid-cols-2 lg:gap-16"
    >
      {/* Left: pitch + CTA */}
      <div className="animate-fade-up space-y-8">
        <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs uppercase tracking-[0.2em] text-white/50">
          <span className="h-1.5 w-1.5 rounded-full bg-primary" /> Analytics Terminal
        </div>
        <div className="space-y-4">
          <h1 className="font-display text-4xl font-extrabold leading-[1.05] tracking-tight text-white sm:text-5xl lg:text-6xl">
            Your channel,<br />
            <span className="text-primary">measured in real time.</span>
          </h1>
          <p className="max-w-md text-base leading-relaxed text-white/55">
            Connect your YouTube account to pull live views, watch time, subscriber
            growth and top-performing videos straight from the YouTube Analytics API.
          </p>
        </div>

        <div className="tracing-glow inline-block rounded-lg">
          <button
            data-testid={DASHBOARD.connectButton}
            onClick={connect}
            disabled={!ready || loading}
            className="group flex items-center gap-3 rounded-lg bg-primary px-6 py-3.5 font-display text-sm font-semibold text-white transition-[background-color,transform] duration-200 hover:bg-[hsl(0_100%_42%)] hover:shadow-lg hover:shadow-red-500/25 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Youtube className="h-5 w-5" />}
            Connect YouTube
            {!loading && <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />}
          </button>
        </div>

        <div className="flex items-center gap-2 text-xs text-white/40">
          <ShieldCheck className="h-3.5 w-3.5" /> Read-only access · yt-analytics.readonly · youtube.readonly
        </div>
      </div>

      {/* Right: setup instructions */}
      <div
        data-testid={DASHBOARD.setupBanner}
        className="animate-fade-up rounded-xl border border-white/10 bg-[hsl(240_5%_8%)] p-6 sm:p-8"
        style={{ animationDelay: "0.1s" }}
      >
        <div className="mb-6 flex items-center gap-2.5">
          <KeyRound className="h-4 w-4 text-primary" />
          <h2 className="font-display text-lg font-bold text-white">Google Cloud setup</h2>
        </div>

        <div className="space-y-6">
          <Step n="1" title="Enable the APIs">
            In Google Cloud Console enable <span className="text-white/80">YouTube Data API v3</span> and{" "}
            <span className="text-white/80">YouTube Analytics API</span>, then configure the OAuth consent screen.
          </Step>

          <Step n="2" title="Add this Authorized redirect URI">
            Create an <span className="text-white/80">OAuth 2.0 Client ID (Web application)</span> and paste this
            exact URI under <span className="text-white/80">Authorized redirect URIs</span>:
            <div className="mt-2.5 flex items-stretch overflow-hidden rounded-md border border-white/15 bg-black/40">
              <code
                data-testid={DASHBOARD.redirectUri}
                className="flex-1 overflow-x-auto whitespace-nowrap px-3 py-2.5 font-mono-num text-xs text-emerald-300"
              >
                {redirectUri || "loading…"}
              </code>
              <button
                data-testid={DASHBOARD.copyRedirect}
                onClick={copy}
                className="flex items-center gap-1.5 border-l border-white/15 bg-white/5 px-3 text-xs text-white/70 transition-colors hover:bg-white/10"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
          </Step>

          <Step n="3" title={ready ? "You're all set" : "Send me your credentials"}>
            {ready ? (
              <span className="text-emerald-300/90">
                Client ID &amp; Client Secret are configured — hit <span className="text-white/80">Connect YouTube</span> to sign in and load your live data.
              </span>
            ) : (
              <>
                Share your <span className="text-white/80">Client ID</span> and{" "}
                <span className="text-white/80">Client Secret</span> — I'll add them securely to the server config so
                the button on the left goes live.
              </>
            )}
          </Step>
        </div>

        {!ready && (
          <div className="mt-6 rounded-md border border-amber-500/25 bg-amber-500/10 px-3.5 py-3 text-xs leading-relaxed text-amber-200/90">
            Waiting for Client ID & Client Secret. The Connect button activates automatically once they're configured.
          </div>
        )}
      </div>
    </div>
  );
};
