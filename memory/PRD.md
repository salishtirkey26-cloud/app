# YouTube Analytics Dashboard — PRD

## Original Problem Statement
"Wire up real YouTube OAuth for this Analytics dashboard, replacing the mocked data. Tell me exactly what redirect URI to add in Google Cloud Console, and let me know when you need my Client ID and Client Secret."

Note: project started as blank Emergent boilerplate (no prior dashboard/mocked data existed). Built full dashboard + real OAuth.

## Architecture
- Backend: FastAPI (`/app/backend/server.py`), MongoDB for token storage (`youtube_tokens`, single-user singleton doc).
- Real Google OAuth 2.0 authorization-code flow (manual token exchange + google-auth for refresh).
- YouTube Data API v3 (channel + video details) and YouTube Analytics API v2 (metrics).
- Frontend: React + Recharts + Tailwind/shadcn, dark "cinematic data terminal" theme.

## User Persona
- Single YouTube creator viewing their own channel analytics.

## Core Requirements (static)
- Connect/disconnect channel via OAuth.
- Overview KPIs, time-series charts, top videos table.
- Range selector: 28 / 90 / 365 days (default 28).

## Implemented (2026-06)
- OAuth: `/api/youtube/config`, `/status`, `/auth/url`, `/callback`, `/disconnect`.
- Analytics: `/api/youtube/analytics?range=` → channel, overview (+ growth deltas vs previous equal period), timeseries, topVideos, trafficSources.
- All blocking IO offloaded via asyncio.to_thread (fixed event-loop-blocking spinner bug).
- Frontend: ConnectScreen, Dashboard (header, KpiPanel w/ growth deltas, ViewsChart, TopVideosTable, TrafficSources panel, range selector, refresh, CSV export, disconnect), resilient error/retry states.
- CSV export is client-side (`/app/frontend/src/lib/csv.js`): overview+deltas, daily series, traffic sources, top videos.
- Video uploads (manual): `youtube.upload` scope + reconnect flow; AI metadata (gpt-5.4 via Emergent LLM key); endpoints `/generate-metadata`, `/upload` (multipart, resumable), `/uploads`; UploadDialog UI with file picker, AI draft, privacy select, progress.
- Verified: 41/41 automated tests pass (iteration_4). Metadata gen (real LLM), upload scope-gating, uploads listing, Enable-uploads redirect all confirmed. NOT automatable: interactive reconnect for upload scope + real video publish (need channel owner).

## Backlog
- P0: User clicks "Enable uploads" (reconnect) → then a real video publish to verify end-to-end.
- P1: Upload history UI (GET /uploads); server-side max-size/MIME guard; per-video CTR/impressions.
- P2: Scheduled/bulk uploads; multi-user accounts; device/geography breakdowns.
