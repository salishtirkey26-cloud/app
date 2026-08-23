from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import asyncio
import logging
import secrets
from pathlib import Path
from datetime import datetime, timezone, date, timedelta
from urllib.parse import urlencode

import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request as GoogleRequest
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")

# ---- Google OAuth config ----
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')
OAUTH_REDIRECT_URI = os.environ.get('OAUTH_REDIRECT_URI', '')
APP_BASE_URL = os.environ.get('APP_BASE_URL', '')

AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
TOKEN_DOC_ID = "singleton"  # single-user app

TRAFFIC_LABELS = {
    "YT_SEARCH": "YouTube search",
    "RELATED_VIDEO": "Suggested videos",
    "EXTERNAL_URL": "External",
    "NO_LINK_OTHER": "Direct / unknown",
    "NO_LINK_EMBEDDED": "Embedded players",
    "SUBSCRIBER": "Browse / feed",
    "YT_CHANNEL": "Channel pages",
    "PLAYLIST": "Playlists",
    "YT_PLAYLIST_PAGE": "Playlist pages",
    "NOTIFICATION": "Notifications",
    "ADVERTISING": "Advertising",
    "PROMOTED": "Promoted",
    "YT_OTHER_PAGE": "Other YouTube",
    "SHORTS": "Shorts feed",
    "HASHTAGS": "Hashtags",
    "END_SCREEN": "End screens",
    "ANNOTATION": "Cards & end screens",
    "SOUND_PAGE": "Sound page",
    "IMMERSIVE": "Shorts (immersive)",
    "CAMPAIGN_CARD": "Campaign cards",
    "LIVE_REDIRECT": "Live redirects",
}

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def credentials_configured() -> bool:
    return bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET and OAUTH_REDIRECT_URI)


async def save_token(token_data: dict):
    token_data["_id"] = TOKEN_DOC_ID
    token_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.youtube_tokens.replace_one({"_id": TOKEN_DOC_ID}, token_data, upsert=True)


async def load_token() -> dict | None:
    return await db.youtube_tokens.find_one({"_id": TOKEN_DOC_ID})


async def get_credentials() -> Credentials:
    doc = await load_token()
    if not doc or not doc.get("refresh_token"):
        raise HTTPException(status_code=401, detail="not_connected")

    creds = Credentials(
        token=doc.get("access_token"),
        refresh_token=doc.get("refresh_token"),
        token_uri=TOKEN_ENDPOINT,
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        scopes=SCOPES,
    )
    if not creds.valid:
        try:
            await asyncio.to_thread(creds.refresh, GoogleRequest())
            doc["access_token"] = creds.token
            await save_token(doc)
        except Exception as e:
            logger.error(f"Token refresh failed: {e}")
            raise HTTPException(status_code=401, detail="reauth_required")
    return creds


def _fmt(d: date) -> str:
    return d.strftime("%Y-%m-%d")


# ---- Blocking helpers (run via asyncio.to_thread to keep the event loop free) ----
def _exchange_code(code: str):
    return requests.post(TOKEN_ENDPOINT, data={
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": OAUTH_REDIRECT_URI,
        "grant_type": "authorization_code",
    }, timeout=30)


def _creds_from(token_data: dict) -> Credentials:
    return Credentials(
        token=token_data.get("access_token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri=TOKEN_ENDPOINT,
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        scopes=SCOPES,
    )


def _fetch_channel_identity(token_data: dict):
    creds = _creds_from(token_data)
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    ch = yt.channels().list(part="snippet,statistics", mine=True).execute()
    if not ch.get("items"):
        return None
    item = ch["items"][0]
    return {
        "id": item["id"],
        "title": item["snippet"]["title"],
        "thumbnail": item["snippet"]["thumbnails"]["default"]["url"],
        "subscribers": int(item["statistics"].get("subscriberCount", 0)),
        "views": int(item["statistics"].get("viewCount", 0)),
        "videos": int(item["statistics"].get("videoCount", 0)),
    }


def _fetch_analytics_sync(creds: Credentials, range: int):
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    yta = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)

    ch = yt.channels().list(part="snippet,statistics", mine=True).execute()
    if not ch.get("items"):
        return None
    item = ch["items"][0]
    channel = {
        "id": item["id"],
        "title": item["snippet"]["title"],
        "thumbnail": item["snippet"]["thumbnails"]["high"]["url"],
        "subscribers": int(item["statistics"].get("subscriberCount", 0)),
        "totalViews": int(item["statistics"].get("viewCount", 0)),
        "videoCount": int(item["statistics"].get("videoCount", 0)),
    }

    end = date.today()
    start = end - timedelta(days=range)

    totals = yta.reports().query(
        ids="channel==MINE",
        startDate=_fmt(start),
        endDate=_fmt(end),
        metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost,averageViewDuration",
    ).execute()
    t_row = totals.get("rows", [[0, 0, 0, 0, 0]])[0]
    overview = {
        "views": int(t_row[0]),
        "watchTimeMinutes": int(t_row[1]),
        "subscribersGained": int(t_row[2]),
        "subscribersLost": int(t_row[3]),
        "netSubscribers": int(t_row[2]) - int(t_row[3]),
        "avgViewDurationSeconds": int(t_row[4]),
    }

    ts = yta.reports().query(
        ids="channel==MINE",
        startDate=_fmt(start),
        endDate=_fmt(end),
        metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost",
        dimensions="day",
        sort="day",
    ).execute()
    timeseries = []
    for row in ts.get("rows", []):
        timeseries.append({
            "date": row[0],
            "views": int(row[1]),
            "watchTimeMinutes": int(row[2]),
            "subscribers": int(row[3]) - int(row[4]),
        })

    top = yta.reports().query(
        ids="channel==MINE",
        startDate=_fmt(start),
        endDate=_fmt(end),
        metrics="views,estimatedMinutesWatched,averageViewDuration,likes",
        dimensions="video",
        sort="-views",
        maxResults=10,
    ).execute()
    top_rows = top.get("rows", [])
    video_ids = [r[0] for r in top_rows]
    details = {}
    if video_ids:
        vids = yt.videos().list(part="snippet", id=",".join(video_ids)).execute()
        for v in vids.get("items", []):
            details[v["id"]] = {
                "title": v["snippet"]["title"],
                "thumbnail": v["snippet"]["thumbnails"]["medium"]["url"],
                "publishedAt": v["snippet"]["publishedAt"],
            }
    top_videos = []
    for r in top_rows:
        vid = r[0]
        d = details.get(vid, {})
        top_videos.append({
            "videoId": vid,
            "title": d.get("title", vid),
            "thumbnail": d.get("thumbnail"),
            "publishedAt": d.get("publishedAt"),
            "views": int(r[1]),
            "watchTimeMinutes": int(r[2]),
            "avgViewDurationSeconds": int(r[3]),
            "likes": int(r[4]),
        })

    # Previous equal-length period (immediately preceding) for growth deltas
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=range)
    prev = yta.reports().query(
        ids="channel==MINE",
        startDate=_fmt(prev_start),
        endDate=_fmt(prev_end),
        metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost,averageViewDuration",
    ).execute()
    p_row = prev.get("rows", [[0, 0, 0, 0, 0]])[0]
    prev_net = int(p_row[2]) - int(p_row[3])

    def _delta(cur, prv):
        if prv == 0:
            return None
        return round((cur - prv) / abs(prv) * 100, 1)

    overview["deltas"] = {
        "views": _delta(overview["views"], int(p_row[0])),
        "watchTimeMinutes": _delta(overview["watchTimeMinutes"], int(p_row[1])),
        "netSubscribers": _delta(overview["netSubscribers"], prev_net),
        "avgViewDurationSeconds": _delta(overview["avgViewDurationSeconds"], int(p_row[4])),
    }

    # Traffic sources breakdown
    traffic = yta.reports().query(
        ids="channel==MINE",
        startDate=_fmt(start),
        endDate=_fmt(end),
        metrics="views",
        dimensions="insightTrafficSourceType",
        sort="-views",
    ).execute()
    traffic_rows = traffic.get("rows", [])
    traffic_total = sum(int(r[1]) for r in traffic_rows) or 1
    traffic_sources = []
    for r in traffic_rows:
        code = r[0]
        views = int(r[1])
        traffic_sources.append({
            "source": code,
            "label": TRAFFIC_LABELS.get(code, code.replace("_", " ").title()),
            "views": views,
            "pct": round(views / traffic_total * 100, 1),
        })

    return {
        "range": range,
        "channel": channel,
        "overview": overview,
        "timeseries": timeseries,
        "topVideos": top_videos,
        "trafficSources": traffic_sources,
    }


# ---------------- Routes ----------------
@api_router.get("/")
async def root():
    return {"message": "YouTube Analytics API"}


@api_router.get("/youtube/config")
async def youtube_config():
    """Expose the exact redirect URI so the UI can display setup instructions."""
    return {
        "credentials_configured": credentials_configured(),
        "redirect_uri": OAUTH_REDIRECT_URI,
        "scopes": SCOPES,
    }


@api_router.get("/youtube/status")
async def youtube_status():
    if not credentials_configured():
        return {"connected": False, "credentials_configured": False}
    doc = await load_token()
    if not doc or not doc.get("refresh_token"):
        return {"connected": False, "credentials_configured": True}
    return {
        "connected": True,
        "credentials_configured": True,
        "channel": doc.get("channel"),
    }


@api_router.get("/youtube/auth/url")
async def youtube_auth_url():
    if not credentials_configured():
        raise HTTPException(status_code=400, detail="credentials_not_configured")
    state = secrets.token_urlsafe(16)
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": OAUTH_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    return {"url": f"{AUTH_ENDPOINT}?{urlencode(params)}"}


@api_router.get("/youtube/callback")
async def youtube_callback(code: str | None = None, error: str | None = None, state: str | None = None):
    redirect_base = APP_BASE_URL or "/"
    if error or not code:
        return RedirectResponse(url=f"{redirect_base}/?connected=0&reason={error or 'no_code'}")

    try:
        resp = await asyncio.to_thread(_exchange_code, code)
    except Exception as e:
        logger.error(f"Token exchange request failed: {e}")
        return RedirectResponse(url=f"{redirect_base}/?connected=0&reason=token_exchange")

    if resp.status_code != 200:
        logger.error(f"Token exchange failed: {resp.text}")
        return RedirectResponse(url=f"{redirect_base}/?connected=0&reason=token_exchange")

    tok = resp.json()
    token_data = {
        "access_token": tok.get("access_token"),
        "refresh_token": tok.get("refresh_token"),
        "scope": tok.get("scope"),
    }

    # Fetch channel identity to store alongside the token (best-effort)
    try:
        channel = await asyncio.to_thread(_fetch_channel_identity, token_data)
        if channel:
            token_data["channel"] = channel
    except Exception as e:
        logger.error(f"Failed to fetch channel on callback: {e}")

    await save_token(token_data)
    return RedirectResponse(url=f"{redirect_base}/?connected=1")


@api_router.post("/youtube/disconnect")
async def youtube_disconnect():
    await db.youtube_tokens.delete_one({"_id": TOKEN_DOC_ID})
    return {"connected": False}


@api_router.get("/youtube/analytics")
async def youtube_analytics(range: int = 28):
    if range not in (28, 90, 365):
        range = 28
    creds = await get_credentials()
    try:
        result = await asyncio.to_thread(_fetch_analytics_sync, creds, range)
    except HttpError as e:
        logger.error(f"YouTube API error: {e}")
        raise HTTPException(status_code=502, detail="youtube_api_error")
    if result is None:
        raise HTTPException(status_code=404, detail="channel_not_found")
    return result


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
