from fastapi import FastAPI, APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import RedirectResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
import os
import asyncio
import logging
import secrets
import json
import re
import tempfile
from pathlib import Path
from datetime import datetime, timezone, date, timedelta
from urllib.parse import urlencode

import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request as GoogleRequest
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload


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
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY', '')

AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
MANAGE_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    UPLOAD_SCOPE,
    MANAGE_SCOPE,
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
        scopes=(doc.get("scope") or "").split() or None,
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
        scopes=(token_data.get("scope") or "").split() or None,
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


def _upload_video_sync(creds: Credentials, path: str, title: str, description: str,
                       tags: list, privacy: str, category_id: str = "22"):
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags,
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(path, chunksize=-1, resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response


def _set_thumbnail_sync(creds: Credentials, video_id: str, path: str):
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    media = MediaFileUpload(path)
    yt.thumbnails().set(videoId=video_id, media_body=media).execute()


def _fetch_playlists_sync(creds: Credentials):
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    res = yt.playlists().list(part="snippet,contentDetails", mine=True, maxResults=50).execute()
    return [
        {
            "id": it["id"],
            "title": it["snippet"]["title"],
            "count": it.get("contentDetails", {}).get("itemCount", 0),
        }
        for it in res.get("items", [])
    ]


def _add_to_playlist_sync(creds: Credentials, playlist_id: str, video_id: str):
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    yt.playlistItems().insert(
        part="snippet",
        body={"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}},
    ).execute()


def _build_metadata_chat(topic: str):
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"yt-meta-{secrets.token_hex(6)}",
        system_message="You are a YouTube growth and SEO expert. You always reply with a single valid JSON object and nothing else.",
    ).with_model("openai", "gpt-5.4")
    prompt = (
        f"Write SEO-optimized YouTube metadata for a video about: \"{topic}\".\n"
        "Return ONLY a JSON object with exactly these keys:\n"
        '- "title": a catchy, click-worthy title, max 100 characters.\n'
        '- "description": 2-3 short paragraphs, starts with a strong hook, includes relevant context and a call to action.\n'
        '- "tags": an array of 8-15 lowercase keyword strings.\n'
        "Do not wrap the JSON in markdown fences."
    )
    return chat, UserMessage(text=prompt)


async def _generate_metadata(topic: str) -> dict:
    chat, message = _build_metadata_chat(topic)
    raw = await chat.send_message(message)
    text = raw if isinstance(raw, str) else str(raw)
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    data = json.loads(match.group(0) if match else text)
    tags = data.get("tags", [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    return {
        "title": str(data.get("title", ""))[:100],
        "description": str(data.get("description", "")),
        "tags": tags,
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
        "can_upload": UPLOAD_SCOPE in (doc.get("scope") or "") or MANAGE_SCOPE in (doc.get("scope") or ""),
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


class MetadataRequest(BaseModel):
    topic: str


@api_router.post("/youtube/generate-metadata")
async def youtube_generate_metadata(req: MetadataRequest):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(status_code=400, detail="llm_key_missing")
    if not req.topic.strip():
        raise HTTPException(status_code=400, detail="topic_required")
    try:
        return await _generate_metadata(req.topic.strip())
    except Exception as e:
        logger.error(f"Metadata generation failed: {e}")
        raise HTTPException(status_code=502, detail="metadata_generation_failed")


@api_router.get("/youtube/playlists")
async def youtube_playlists():
    creds = await get_credentials()
    try:
        playlists = await asyncio.to_thread(_fetch_playlists_sync, creds)
    except HttpError as e:
        logger.error(f"Playlist fetch error: {e}")
        raise HTTPException(status_code=502, detail="playlist_fetch_failed")
    return {"playlists": playlists}


@api_router.post("/youtube/upload")
async def youtube_upload(
    file: UploadFile = File(...),
    title: str = Form(...),
    description: str = Form(""),
    tags: str = Form(""),
    privacyStatus: str = Form("private"),
    playlistId: str = Form(""),
    thumbnail: UploadFile = File(None),
):
    if file.content_type and not file.content_type.startswith("video/"):
        raise HTTPException(status_code=400, detail="invalid_file_type")
    creds = await get_credentials()
    doc = await load_token()
    scope = doc.get("scope") or ""
    if UPLOAD_SCOPE not in scope and MANAGE_SCOPE not in scope:
        raise HTTPException(status_code=403, detail="upload_scope_missing")
    if privacyStatus not in ("public", "unlisted", "private"):
        privacyStatus = "private"

    suffix = os.path.splitext(file.filename or "")[1] or ".mp4"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    thumb_tmp = None
    try:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            tmp.write(chunk)
        tmp.close()

        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        try:
            resp = await asyncio.to_thread(
                _upload_video_sync, creds, tmp.name, title, description, tag_list, privacyStatus
            )
        except HttpError as e:
            logger.error(f"YouTube upload error: {e}")
            raise HTTPException(status_code=502, detail="upload_failed")

        video_id = resp.get("id")

        # Optional custom thumbnail (requires a verified channel)
        thumbnail_status = None
        if thumbnail is not None and (thumbnail.content_type or "").startswith("image/"):
            thumbnail_status = "failed"
            t_suffix = os.path.splitext(thumbnail.filename or "")[1] or ".jpg"
            thumb_tmp = tempfile.NamedTemporaryFile(delete=False, suffix=t_suffix)
            thumb_tmp.write(await thumbnail.read())
            thumb_tmp.close()
            try:
                await asyncio.to_thread(_set_thumbnail_sync, creds, video_id, thumb_tmp.name)
                thumbnail_status = "set"
            except Exception as e:
                logger.warning(f"Thumbnail set failed (channel may be unverified): {e}")

        # Optional: add to a playlist
        playlist_status = None
        if playlistId:
            playlist_status = "failed"
            try:
                await asyncio.to_thread(_add_to_playlist_sync, creds, playlistId, video_id)
                playlist_status = "added"
            except Exception as e:
                logger.warning(f"Add to playlist failed: {e}")
    finally:
        for p in (tmp.name, thumb_tmp.name if thumb_tmp else None):
            if p:
                try:
                    os.unlink(p)
                except OSError:
                    pass

    record = {
        "video_id": video_id,
        "title": title[:100],
        "privacy": privacyStatus,
        "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
        "thumbnail_status": thumbnail_status,
        "playlist_status": playlist_status,
        "url": f"https://youtu.be/{video_id}",
        "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.youtube_uploads.insert_one({**record})
    record.pop("_id", None)
    return record


@api_router.get("/youtube/uploads")
async def youtube_uploads():
    docs = await db.youtube_uploads.find().sort("created_at", -1).to_list(length=50)
    for d in docs:
        d.pop("_id", None)
    return {"uploads": docs}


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
