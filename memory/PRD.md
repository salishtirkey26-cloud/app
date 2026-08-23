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
- Analytics: `/api/youtube/analytics?range=` → channel, overview, timeseries, topVideos.
- Frontend: ConnectScreen (with exact redirect URI + setup steps), Dashboard (header, KpiPanel, ViewsChart, TopVideosTable, range selector, refresh, disconnect).
- Verified: connect screen UI, backend endpoint status codes. NOT yet verified end-to-end (needs user's live Google credentials + consent).

## Backlog
- P0: Add user's GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET to backend/.env, then verify connected flow.
- P1: Historical snapshot storage for growth deltas; per-video CTR/impressions.
- P2: Multi-user accounts; CSV export; traffic-source breakdown.
