"""
Iteration 6 backend tests: scope-refresh regression + Playlist Assign feature.

Covers:
- REGRESSION: get_credentials()/_creds_from() must use the token's GRANTED scope
  (doc.scope) instead of the full SCOPES list -> no invalid_scope 500s.
- GET /api/youtube/playlists
- POST /api/youtube/upload with optional playlistId form field
- content-type check ordering (400 before 403)
- GET /api/youtube/status can_upload flag + auth/url scopes
- regression: generate-metadata, uploads list
"""
import io
import json

import pytest
import requests
from dotenv import dotenv_values
from urllib.parse import urlparse, parse_qs

FRONTEND_ENV = dotenv_values("/app/frontend/.env")
BASE_URL = (FRONTEND_ENV.get("REACT_APP_BACKEND_URL") or "").strip().strip('"').rstrip("/")
if not BASE_URL:
    raise RuntimeError("REACT_APP_BACKEND_URL missing from /app/frontend/.env")

UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
MANAGE_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"
YT_READONLY = "https://www.googleapis.com/auth/youtube.readonly"
YTA_READONLY = "https://www.googleapis.com/auth/yt-analytics.readonly"


@pytest.fixture(scope="session")
def api():
    s = requests.Session()
    s.headers.update({"Accept": "application/json"})
    return s


@pytest.fixture(scope="session")
def status_payload(api):
    r = api.get(f"{BASE_URL}/api/youtube/status", timeout=60)
    assert r.status_code == 200, f"status {r.status_code}: {r.text[:300]}"
    return r.json()


# ---------------- Status / auth url ----------------
class TestStatus:
    def test_connected_and_cannot_upload(self, status_payload):
        assert status_payload.get("credentials_configured") is True
        assert status_payload.get("connected") is True, f"expected connected token: {status_payload}"
        assert status_payload.get("can_upload") is False, (
            "read-only token should not report can_upload=true"
        )
        ch = status_payload.get("channel")
        assert isinstance(ch, dict) and ch.get("title"), f"channel identity missing: {ch}"

    def test_auth_url_includes_all_four_scopes(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/auth/url", timeout=60)
        assert r.status_code == 200, r.text[:300]
        url = r.json()["url"]
        scopes = parse_qs(urlparse(url).query)["scope"][0].split()
        for s in (YT_READONLY, YTA_READONLY, UPLOAD_SCOPE, MANAGE_SCOPE):
            assert s in scopes, f"{s} missing from auth url scopes: {scopes}"

    def test_config_scopes(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/config", timeout=60)
        assert r.status_code == 200
        assert MANAGE_SCOPE in r.json().get("scopes", [])


# ---------------- REGRESSION: invalid_scope on refresh ----------------
class TestScopeRefreshRegression:
    def test_analytics_200_after_scope_widening(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/analytics?range=28", timeout=120)
        assert r.status_code == 200, f"analytics {r.status_code}: {r.text[:500]}"
        data = r.json()
        assert data["range"] == 28
        assert data["channel"]["title"]
        assert isinstance(data["overview"]["views"], int)
        assert isinstance(data["timeseries"], list)
        assert isinstance(data["topVideos"], list)
        assert isinstance(data["trafficSources"], list)
        assert "_id" not in json.dumps(data)

    @pytest.mark.parametrize("rng", [28, 90, 365])
    def test_analytics_all_ranges(self, api, rng):
        r = api.get(f"{BASE_URL}/api/youtube/analytics?range={rng}", timeout=120)
        assert r.status_code == 200, f"range={rng} -> {r.status_code}: {r.text[:300]}"
        assert r.json()["range"] == rng


# ---------------- Playlists ----------------
class TestPlaylists:
    def test_playlists_200_shape(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/playlists", timeout=120)
        assert r.status_code == 200, f"playlists {r.status_code}: {r.text[:500]}"
        body = r.json()
        assert isinstance(body.get("playlists"), list), body
        for p in body["playlists"]:
            assert set(["id", "title", "count"]).issubset(p.keys()), p
            assert isinstance(p["id"], str) and p["id"]
            assert isinstance(p["title"], str)
            assert isinstance(p["count"], int)

    def test_playlists_stable_on_repeat(self, api):
        first = api.get(f"{BASE_URL}/api/youtube/playlists", timeout=120)
        second = api.get(f"{BASE_URL}/api/youtube/playlists", timeout=120)
        assert first.status_code == 200 and second.status_code == 200
        assert first.json() == second.json()


# ---------------- Upload endpoint (scope-gated) ----------------
def _video_part(name="TEST_clip.mp4"):
    return ("file", (name, io.BytesIO(b"\x00\x00\x00\x18ftypmp42" + b"0" * 2048), "video/mp4"))


class TestUploadPlaylistField:
    def test_upload_with_playlist_id_returns_403_scope_gate(self, api):
        r = api.post(
            f"{BASE_URL}/api/youtube/upload",
            files=[_video_part()],
            data={"title": "TEST_playlist_field", "playlistId": "PLxxxx"},
            timeout=120,
        )
        assert r.status_code == 403, f"expected 403 upload_scope_missing, got {r.status_code}: {r.text[:400]}"
        assert r.json().get("detail") == "upload_scope_missing"

    def test_upload_full_form_with_playlist_and_thumbnail(self, api):
        r = api.post(
            f"{BASE_URL}/api/youtube/upload",
            files=[
                _video_part(),
                ("thumbnail", ("TEST_thumb.jpg", io.BytesIO(b"\xff\xd8\xff" + b"0" * 512), "image/jpeg")),
            ],
            data={
                "title": "TEST_full_form",
                "description": "d",
                "tags": "a, b",
                "privacyStatus": "unlisted",
                "playlistId": "PL1",
            },
            timeout=120,
        )
        assert r.status_code == 403, f"got {r.status_code}: {r.text[:400]}"
        assert r.json().get("detail") == "upload_scope_missing"

    def test_upload_without_playlist_id_still_403(self, api):
        r = api.post(
            f"{BASE_URL}/api/youtube/upload",
            files=[_video_part()],
            data={"title": "TEST_no_playlist"},
            timeout=120,
        )
        assert r.status_code == 403, f"got {r.status_code}: {r.text[:400]}"

    def test_invalid_file_type_400_before_scope_check(self, api):
        r = api.post(
            f"{BASE_URL}/api/youtube/upload",
            files=[("file", ("TEST_notes.txt", io.BytesIO(b"hello"), "text/plain"))],
            data={"title": "TEST_bad_type", "playlistId": "PL1"},
            timeout=120,
        )
        assert r.status_code == 400, f"expected 400 invalid_file_type, got {r.status_code}: {r.text[:400]}"
        assert r.json().get("detail") == "invalid_file_type"

    def test_missing_title_422(self, api):
        r = api.post(f"{BASE_URL}/api/youtube/upload", files=[_video_part()], timeout=120)
        assert r.status_code == 422, f"got {r.status_code}: {r.text[:300]}"

    def test_missing_file_422(self, api):
        r = api.post(f"{BASE_URL}/api/youtube/upload", data={"title": "TEST_x"}, timeout=120)
        assert r.status_code == 422, f"got {r.status_code}: {r.text[:300]}"


# ---------------- Regressions ----------------
class TestRegressions:
    def test_uploads_list_clean(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/uploads", timeout=60)
        assert r.status_code == 200, r.text[:300]
        body = r.json()
        assert isinstance(body.get("uploads"), list)
        assert "_id" not in json.dumps(body)

    def test_generate_metadata(self, api):
        r = api.post(
            f"{BASE_URL}/api/youtube/generate-metadata",
            json={"topic": "TEST_ chemotherapy side effects for beginners"},
            timeout=180,
        )
        assert r.status_code == 200, f"metadata {r.status_code}: {r.text[:400]}"
        d = r.json()
        assert isinstance(d["title"], str) and 0 < len(d["title"]) <= 100
        assert isinstance(d["description"], str) and d["description"]
        assert isinstance(d["tags"], list) and len(d["tags"]) >= 3
        assert all(isinstance(t, str) for t in d["tags"])

    def test_generate_metadata_empty_topic_400(self, api):
        r = api.post(f"{BASE_URL}/api/youtube/generate-metadata", json={"topic": "   "}, timeout=60)
        assert r.status_code == 400
        assert r.json().get("detail") == "topic_required"
