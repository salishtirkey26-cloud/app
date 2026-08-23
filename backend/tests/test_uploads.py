"""Tests for the manual video upload feature: AI metadata, scope gating, uploads list."""
import os
from urllib.parse import urlparse, parse_qs

import pytest
import requests
from dotenv import dotenv_values

FRONTEND_ENV = dotenv_values("/app/frontend/.env")
_base = os.environ.get("REACT_APP_BACKEND_URL") or FRONTEND_ENV.get("REACT_APP_BACKEND_URL")
if not _base:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = _base.strip('"').rstrip("/")

UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
READONLY_SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


@pytest.fixture(scope="module")
def api():
    s = requests.Session()
    return s


# ---------------- GET /api/youtube/status ----------------
class TestStatus:
    def test_status_connected_and_can_upload_flag(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/status", timeout=60)
        assert r.status_code == 200, r.text[:400]
        d = r.json()
        assert d["credentials_configured"] is True
        assert d["connected"] is True, f"expected connected token, got {d}"
        assert "can_upload" in d, "can_upload flag missing from status"
        assert d["can_upload"] is False, (
            f"expected can_upload False (read-only token), got {d['can_upload']}"
        )
        assert isinstance(d.get("channel"), dict) and d["channel"].get("title")


# ---------------- GET /api/youtube/auth/url ----------------
class TestAuthUrlScopes:
    def test_auth_url_requests_upload_scope(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/auth/url", timeout=60)
        assert r.status_code == 200, r.text[:400]
        url = r.json()["url"]
        assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth"), url
        q = parse_qs(urlparse(url).query)
        scopes = q["scope"][0].split(" ")
        assert UPLOAD_SCOPE in scopes, f"upload scope missing: {scopes}"
        for s in READONLY_SCOPES:
            assert s in scopes, f"{s} missing from {scopes}"
        assert q["access_type"][0] == "offline"
        assert q["prompt"][0] == "consent"


# ---------------- POST /api/youtube/generate-metadata (real LLM gpt-5.4) ----------------
class TestGenerateMetadata:
    def test_generate_metadata_success(self, api):
        r = api.post(
            f"{BASE_URL}/api/youtube/generate-metadata",
            json={"topic": "beginners guide to chemotherapy side effects"},
            timeout=180,
        )
        assert r.status_code == 200, f"{r.status_code}: {r.text[:600]}"
        d = r.json()
        assert isinstance(d.get("title"), str) and d["title"].strip(), d
        assert len(d["title"]) <= 100, f"title too long: {len(d['title'])}"
        assert isinstance(d.get("description"), str) and d["description"].strip(), d
        assert isinstance(d.get("tags"), list) and len(d["tags"]) > 0, d
        assert all(isinstance(t, str) and t.strip() for t in d["tags"]), d["tags"]

    def test_generate_metadata_empty_topic(self, api):
        r = api.post(f"{BASE_URL}/api/youtube/generate-metadata", json={"topic": ""}, timeout=60)
        assert r.status_code == 400, f"{r.status_code}: {r.text[:300]}"
        assert r.json().get("detail") == "topic_required"

    def test_generate_metadata_whitespace_topic(self, api):
        r = api.post(f"{BASE_URL}/api/youtube/generate-metadata", json={"topic": "   "}, timeout=60)
        assert r.status_code == 400
        assert r.json().get("detail") == "topic_required"

    def test_generate_metadata_missing_field(self, api):
        r = api.post(f"{BASE_URL}/api/youtube/generate-metadata", json={}, timeout=60)
        assert r.status_code == 422


# ---------------- POST /api/youtube/upload (scope gating) ----------------
class TestUploadScopeGating:
    def test_upload_rejected_without_scope(self, api, tmp_path):
        f = tmp_path / "TEST_dummy.mp4"
        f.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 512)
        with open(f, "rb") as fh:
            r = api.post(
                f"{BASE_URL}/api/youtube/upload",
                files={"file": ("TEST_dummy.mp4", fh, "video/mp4")},
                data={"title": "Test", "description": "x", "tags": "a,b", "privacyStatus": "private"},
                timeout=120,
            )
        assert r.status_code == 403, f"{r.status_code}: {r.text[:600]}"
        assert r.json().get("detail") == "upload_scope_missing"

    def test_upload_missing_file_returns_422(self, api):
        r = api.post(f"{BASE_URL}/api/youtube/upload", data={"title": "Test"}, timeout=60)
        assert r.status_code == 422, f"{r.status_code}: {r.text[:300]}"

    def test_upload_missing_title_returns_422(self, api, tmp_path):
        f = tmp_path / "TEST_dummy2.mp4"
        f.write_bytes(b"\x00" * 128)
        with open(f, "rb") as fh:
            r = api.post(
                f"{BASE_URL}/api/youtube/upload",
                files={"file": ("TEST_dummy2.mp4", fh, "video/mp4")},
                timeout=60,
            )
        assert r.status_code == 422, f"{r.status_code}: {r.text[:300]}"


# ---------------- GET /api/youtube/uploads ----------------
class TestUploadsList:
    def test_uploads_list(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/uploads", timeout=60)
        assert r.status_code == 200, r.text[:400]
        d = r.json()
        assert isinstance(d.get("uploads"), list), d
        for u in d["uploads"]:
            assert "_id" not in u, "MongoDB _id leaked in response"
            for k in ("video_id", "title", "privacy", "url", "created_at"):
                assert k in u, f"{k} missing in upload record {u}"
