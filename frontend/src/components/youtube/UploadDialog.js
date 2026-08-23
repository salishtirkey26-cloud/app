import { useState, useRef, useEffect } from "react";
import { toast } from "sonner";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription,
} from "@/components/ui/dialog";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  UploadCloud, Sparkles, Loader2, FileVideo, X, CheckCircle2, ExternalLink, Image as ImageIcon,
} from "lucide-react";
import { DASHBOARD } from "@/constants/testIds";
import { yt } from "@/lib/youtube";

const PRIVACY = [
  { value: "public", label: "Public — anyone can watch" },
  { value: "unlisted", label: "Unlisted — only with the link" },
  { value: "private", label: "Private — only you" },
];

export const UploadDialog = ({ open, onOpenChange, onUploaded }) => {
  const [file, setFile] = useState(null);
  const [thumb, setThumb] = useState(null);
  const [thumbPreview, setThumbPreview] = useState(null);
  const [topic, setTopic] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [tags, setTags] = useState("");
  const [privacy, setPrivacy] = useState("private");
  const [playlistId, setPlaylistId] = useState("none");
  const [playlists, setPlaylists] = useState([]);
  const [generating, setGenerating] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [done, setDone] = useState(null);
  const inputRef = useRef(null);
  const thumbRef = useRef(null);

  useEffect(() => {
    if (open) {
      yt.playlists().then((r) => setPlaylists(r.playlists || [])).catch(() => {});
    }
  }, [open]);

  const reset = () => {
    setFile(null); setThumb(null); setThumbPreview(null); setTopic(""); setTitle("");
    setDescription(""); setTags(""); setPrivacy("private"); setPlaylistId("none"); setProgress(0);
    setDone(null); setUploading(false); setGenerating(false);
  };

  const close = (v) => {
    if (uploading) return;
    if (!v) reset();
    onOpenChange(v);
  };

  const pickFile = (f) => {
    if (!f) return;
    if (!f.type.startsWith("video/")) {
      toast.error("Please choose a video file.");
      return;
    }
    setFile(f);
    if (!topic) setTopic(f.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " "));
  };

  const pickThumb = (f) => {
    if (!f) return;
    if (!f.type.startsWith("image/")) {
      toast.error("Thumbnail must be an image (JPG/PNG).");
      return;
    }
    setThumb(f);
    setThumbPreview(URL.createObjectURL(f));
  };

  const generate = async () => {
    if (!topic.trim()) {
      toast.error("Add a short topic first so AI knows what to write about.");
      return;
    }
    setGenerating(true);
    try {
      const m = await yt.generateMetadata(topic.trim());
      setTitle(m.title || "");
      setDescription(m.description || "");
      setTags((m.tags || []).join(", "));
      toast.success("AI drafted your title, description & tags.");
    } catch (e) {
      toast.error("Couldn't generate metadata. Try again.");
    } finally {
      setGenerating(false);
    }
  };

  const upload = async () => {
    if (!file) return toast.error("Choose a video file first.");
    if (!title.trim()) return toast.error("A title is required.");
    setUploading(true);
    setProgress(0);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", title.trim());
    fd.append("description", description);
    fd.append("tags", tags);
    fd.append("privacyStatus", privacy);
    if (playlistId && playlistId !== "none") fd.append("playlistId", playlistId);
    if (thumb) fd.append("thumbnail", thumb);
    try {
      const res = await yt.upload(fd, (e) => {
        if (e.total) setProgress(Math.round((e.loaded / e.total) * 100));
      });
      setDone(res);
      toast.success("Video uploaded to YouTube!");
      if (thumb && res.thumbnail_status === "failed") {
        toast.warning("Video is up, but the custom thumbnail needs a verified channel.");
      }
      if (playlistId !== "none" && res.playlist_status === "failed") {
        toast.warning("Video uploaded, but couldn't be added to the playlist.");
      }
      onUploaded?.();
    } catch (e) {
      const detail = e?.response?.data?.detail;
      toast.error(detail === "upload_scope_missing"
        ? "Upload permission missing — reconnect to enable uploads."
        : "Upload failed. Please try again.");
      setUploading(false);
      setProgress(0);
    }
  };

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent
        data-testid={DASHBOARD.uploadDialog}
        className="max-h-[90vh] overflow-y-auto border-white/10 bg-[hsl(240_5%_8%)] text-white sm:max-w-lg"
      >
        <DialogHeader>
          <DialogTitle className="font-display text-xl font-bold">Upload a video</DialogTitle>
          <DialogDescription className="text-white/50">
            Pick a file, let AI draft the details, and publish to your channel.
          </DialogDescription>
        </DialogHeader>

        {done ? (
          <div className="flex flex-col items-center gap-4 py-8 text-center">
            <CheckCircle2 className="h-12 w-12 text-emerald-400" />
            <div>
              <p className="font-display text-lg font-semibold">Uploaded successfully</p>
              <p className="mt-1 text-sm text-white/50">"{done.title}" is now on your channel ({done.privacy}).</p>
            </div>
            <div className="flex gap-2">
              <a
                href={done.url} target="_blank" rel="noopener noreferrer"
                className="flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-[hsl(0_100%_42%)]"
              >
                <ExternalLink className="h-4 w-4" /> View on YouTube
              </a>
              <button
                onClick={() => { reset(); }}
                className="rounded-md border border-white/15 bg-white/5 px-4 py-2 text-sm text-white/70 hover:bg-white/10"
              >
                Upload another
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {/* File picker */}
            <div
              onClick={() => !uploading && inputRef.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => { e.preventDefault(); pickFile(e.dataTransfer.files?.[0]); }}
              data-testid={DASHBOARD.uploadDropzone}
              className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-white/20 bg-black/30 px-4 py-6 text-center transition-colors hover:border-primary/50"
            >
              <input
                ref={inputRef} type="file" accept="video/*" className="hidden"
                data-testid={DASHBOARD.uploadFileInput}
                onChange={(e) => pickFile(e.target.files?.[0])}
              />
              {file ? (
                <div className="flex items-center gap-2 text-sm text-white/90">
                  <FileVideo className="h-4 w-4 text-primary" />
                  <span className="max-w-[280px] truncate">{file.name}</span>
                  {!uploading && (
                    <X className="h-4 w-4 text-white/40 hover:text-white" onClick={(e) => { e.stopPropagation(); setFile(null); }} />
                  )}
                </div>
              ) : (
                <>
                  <UploadCloud className="h-7 w-7 text-white/40" />
                  <p className="text-sm text-white/60">Click or drag a video file here</p>
                </>
              )}
            </div>

            {/* AI topic */}
            <div className="space-y-1.5">
              <label className="text-xs uppercase tracking-wider text-white/40">Topic (for AI)</label>
              <div className="flex gap-2">
                <input
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g. Beginner's guide to chemotherapy side effects"
                  data-testid={DASHBOARD.uploadTopic}
                  className="flex-1 rounded-md border border-white/15 bg-black/40 px-3 py-2 text-sm text-white placeholder:text-white/30 focus:border-primary/60 focus:outline-none"
                />
                <button
                  onClick={generate}
                  disabled={generating}
                  data-testid={DASHBOARD.generateMetaButton}
                  className="flex shrink-0 items-center gap-1.5 rounded-md border border-primary/40 bg-primary/15 px-3 py-2 text-sm font-medium text-white transition-colors hover:bg-primary/25 disabled:opacity-50"
                >
                  {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                  AI draft
                </button>
              </div>
            </div>

            {/* Title */}
            <div className="space-y-1.5">
              <label className="text-xs uppercase tracking-wider text-white/40">Title</label>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                maxLength={100}
                data-testid={DASHBOARD.uploadTitle}
                className="w-full rounded-md border border-white/15 bg-black/40 px-3 py-2 text-sm text-white placeholder:text-white/30 focus:border-primary/60 focus:outline-none"
                placeholder="Video title"
              />
            </div>

            {/* Description */}
            <div className="space-y-1.5">
              <label className="text-xs uppercase tracking-wider text-white/40">Description</label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={4}
                data-testid={DASHBOARD.uploadDescription}
                className="w-full resize-none rounded-md border border-white/15 bg-black/40 px-3 py-2 text-sm text-white placeholder:text-white/30 focus:border-primary/60 focus:outline-none"
                placeholder="Video description"
              />
            </div>

            {/* Tags */}
            <div className="space-y-1.5">
              <label className="text-xs uppercase tracking-wider text-white/40">Tags (comma-separated)</label>
              <input
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                data-testid={DASHBOARD.uploadTags}
                className="w-full rounded-md border border-white/15 bg-black/40 px-3 py-2 text-sm text-white placeholder:text-white/30 focus:border-primary/60 focus:outline-none"
                placeholder="oncology, chemotherapy, health"
              />
            </div>

            {/* Privacy */}
            <div className="space-y-1.5">
              <label className="text-xs uppercase tracking-wider text-white/40">Privacy</label>
              <Select value={privacy} onValueChange={setPrivacy}>
                <SelectTrigger data-testid={DASHBOARD.uploadPrivacy} className="border-white/15 bg-black/40 text-white">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="border-white/10 bg-[hsl(240_5%_10%)] text-white">
                  {PRIVACY.map((p) => (
                    <SelectItem key={p.value} value={p.value} className="text-white focus:bg-white/10 focus:text-white">
                      {p.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {/* Playlist (optional) */}
            <div className="space-y-1.5">
              <label className="text-xs uppercase tracking-wider text-white/40">Add to playlist (optional)</label>
              <Select value={playlistId} onValueChange={setPlaylistId}>
                <SelectTrigger data-testid={DASHBOARD.uploadPlaylist} className="border-white/15 bg-black/40 text-white">
                  <SelectValue placeholder="Don't add to a playlist" />
                </SelectTrigger>
                <SelectContent className="border-white/10 bg-[hsl(240_5%_10%)] text-white">
                  <SelectItem value="none" className="text-white focus:bg-white/10 focus:text-white">
                    Don't add to a playlist
                  </SelectItem>
                  {playlists.length === 0 && (
                    <div className="px-2 py-1.5 text-xs text-white/35">No playlists on this channel yet</div>
                  )}
                  {playlists.map((p) => (
                    <SelectItem key={p.id} value={p.id} className="text-white focus:bg-white/10 focus:text-white">
                      {p.title} ({p.count})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {/* Thumbnail (optional) */}
            <div className="space-y-1.5">
              <label className="text-xs uppercase tracking-wider text-white/40">Custom thumbnail (optional)</label>
              <div
                onClick={() => !uploading && thumbRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => { e.preventDefault(); pickThumb(e.dataTransfer.files?.[0]); }}
                data-testid={DASHBOARD.uploadThumbZone}
                className="flex cursor-pointer items-center gap-3 rounded-md border border-dashed border-white/20 bg-black/30 px-3 py-2.5 transition-colors hover:border-primary/50"
              >
                <input
                  ref={thumbRef} type="file" accept="image/*" className="hidden"
                  data-testid={DASHBOARD.uploadThumbInput}
                  onChange={(e) => pickThumb(e.target.files?.[0])}
                />
                {thumbPreview ? (
                  <>
                    <img src={thumbPreview} alt="thumbnail" className="h-10 w-[72px] rounded object-cover" />
                    <span className="flex-1 truncate text-sm text-white/70">{thumb?.name}</span>
                    {!uploading && (
                      <X className="h-4 w-4 text-white/40 hover:text-white" onClick={(e) => { e.stopPropagation(); setThumb(null); setThumbPreview(null); }} />
                    )}
                  </>
                ) : (
                  <>
                    <ImageIcon className="h-4 w-4 text-white/40" />
                    <span className="text-sm text-white/50">Click to add a JPG/PNG (needs a verified channel)</span>
                  </>
                )}
              </div>
            </div>

            {/* Progress */}
            {uploading && (
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs text-white/50">
                  <span>Uploading to YouTube…</span>
                  <span className="font-mono-num">{progress}%</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                  <div className="h-full bg-primary transition-[width] duration-200" style={{ width: `${progress}%` }} />
                </div>
                {progress >= 100 && <p className="text-xs text-white/40">Processing on YouTube…</p>}
              </div>
            )}

            <button
              onClick={upload}
              disabled={uploading || !file}
              data-testid={DASHBOARD.uploadSubmit}
              className="flex w-full items-center justify-center gap-2 rounded-md bg-primary py-3 font-display text-sm font-semibold text-white transition-colors hover:bg-[hsl(0_100%_42%)] disabled:cursor-not-allowed disabled:opacity-40"
            >
              {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <UploadCloud className="h-4 w-4" />}
              {uploading ? "Uploading…" : "Upload to YouTube"}
            </button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
};
