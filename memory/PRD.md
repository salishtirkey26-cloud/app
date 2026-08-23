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
- Verified live: connect screen UI, backend endpoint states, concurrency (iteration_3, 100%). NOT yet verified end-to-end: connected dashboard render, growth deltas, traffic sources, CSV (require user's interactive Google consent).

## Backlog
- P0: User completes Google consent → verify connected dashboard + new features with real data.
- P1: Persist/validate OAuth `state` (CSRF); per-video CTR/impressions.
- P2: Multi-user accounts; geography/device breakdowns.
