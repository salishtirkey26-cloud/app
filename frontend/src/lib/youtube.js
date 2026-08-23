import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

export const yt = {
  config: () => axios.get(`${API}/youtube/config`).then((r) => r.data),
  status: () => axios.get(`${API}/youtube/status`).then((r) => r.data),
  authUrl: () => axios.get(`${API}/youtube/auth/url`).then((r) => r.data),
  disconnect: () => axios.post(`${API}/youtube/disconnect`).then((r) => r.data),
  analytics: (range) =>
    axios.get(`${API}/youtube/analytics`, { params: { range } }).then((r) => r.data),
  generateMetadata: (topic) =>
    axios.post(`${API}/youtube/generate-metadata`, { topic }).then((r) => r.data),
  upload: (formData, onProgress) =>
    axios
      .post(`${API}/youtube/upload`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: onProgress,
      })
      .then((r) => r.data),
  uploads: () => axios.get(`${API}/youtube/uploads`).then((r) => r.data),
  playlists: () => axios.get(`${API}/youtube/playlists`).then((r) => r.data),
};

export const fmtNum = (n) => {
  if (n === null || n === undefined) return "—";
  if (Math.abs(n) >= 1_000_000) return (n / 1_000_000).toFixed(1).replace(/\.0$/, "") + "M";
  if (Math.abs(n) >= 1_000) return (n / 1_000).toFixed(1).replace(/\.0$/, "") + "K";
  return n.toLocaleString("en-US");
};

export const fmtFull = (n) => (n ?? 0).toLocaleString("en-US");

export const fmtWatchTime = (minutes) => {
  const h = Math.floor(minutes / 60);
  if (h >= 1000) return fmtNum(h) + " hrs";
  return h.toLocaleString("en-US") + " hrs";
};

export const fmtDuration = (seconds) => {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
};

export const fmtDate = (iso) => {
  const d = new Date(iso.length === 8 ? `${iso.slice(0, 4)}-${iso.slice(4, 6)}-${iso.slice(6, 8)}` : iso);
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
};
