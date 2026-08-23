"""Tests for optional custom-thumbnail multipart field on POST /api/youtube/upload
and the uploads-history listing endpoint."""
import os

import pytest
import requests
from dotenv import dotenv_values

FRONTEND_ENV = dotenv_values("/app/frontend/.env")
_base = os.environ.get("REACT_APP_BACKEND_URL") or FRONTEND_ENV.get("REACT_APP_BACKEND_URL")
if not _base:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = _base.strip('"').rstrip("/")

# 1x1 transparent PNG
PNG_BYTES = bytes.fromhex(
    "89504e470d0a1a0a0000000d494844520000000100000001080600000"
    "01f15c4890000000a49444154789c6300010000050001"
    "0d0a2db40000000049454e44ae426082"
)


@pytest.fixture(scope="module")
def api():
    return requests.Session()


# ---------------- POST /api/youtube/upload : thumbnail field parsing ----------------
class TestUploadThumbnailField:
    def test_upload_with_thumbnail_still_scope_gated(self, api):
        """Extra optional 'thumbnail' part must not break parsing (no 422/500)."""
        r = api.post(
            f"{BASE_URL}/api/youtube/upload",
            files={
                "file": ("TEST_dummy.mp4", b"\x00" * 2048, "video/mp4"),
                "thumbnail": ("TEST_thumb.png", PNG_BYTES, "image/png"),
            },
            data={"title": "TEST_thumb_title", "description": "d", "tags": "a,b",
                  "privacyStatus": "private"},
            timeout=90,
        )
        assert r.status_code == 403, f"{r.status_code}: {r.text[:600]}"
        assert r.json().get("detail") == "upload_scope_missing"

    def test_upload_without_thumbnail_still_scope_gated(self, api):
        r = api.post(
            f"{BASE_URL}/api/youtube/upload",
            files={"file": ("TEST_dummy.mp4", b"\x00" * 2048, "video/mp4")},
            data={"title": "TEST_no_thumb"},
            timeout=90,
        )
        assert r.status_code == 403, f"{r.status_code}: {r.text[:600]}"
        assert r.json().get("detail") == "upload_scope_missing"

    def test_upload_empty_thumbnail_part_not_500(self, api):
        """Sending an empty thumbnail part (browser sends this when none picked)."""
        r = api.post(
            f"{BASE_URL}/api/youtube/upload",
            files={
                "file": ("TEST_dummy.mp4", b"\x00" * 1024, "video/mp4"),
                "thumbnail": ("", b"", "application/octet-stream"),
            },
            data={"title": "TEST_empty_thumb"},
            timeout=90,
        )
        assert r.status_code < 500, f"server error: {r.status_code} {r.text[:400]}"
        assert r.status_code == 403, f"{r.status_code}: {r.text[:400]}"

    def test_non_video_file_returns_invalid_file_type(self, api):
        """Spec: non-video 'file' -> 400 invalid_file_type."""
        r = api.post(
            f"{BASE_URL}/api/youtube/upload",
            files={"file": ("TEST_notes.txt", b"hello world", "text/plain")},
            data={"title": "TEST_bad_type"},
            timeout=90,
        )
        assert r.status_code == 400, f"expected 400 invalid_file_type, got {r.status_code}: {r.text[:400]}"
        assert r.json().get("detail") == "invalid_file_type"


# ---------------- GET /api/youtube/uploads ----------------
class TestUploadsHistory:
    def test_uploads_shape_and_no_id_leak(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/uploads", timeout=60)
        assert r.status_code == 200, r.text[:400]
        d = r.json()
        assert isinstance(d.get("uploads"), list), d
        for u in d["uploads"]:
            assert "_id" not in u
            assert u.get("privacy") in ("public", "unlisted", "private")
            assert isinstance(u.get("video_id"), str)
            assert isinstance(u.get("url"), str) and u["url"].startswith("http")

    def test_uploads_no_mongo_objectid_string_in_raw_body(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/uploads", timeout=60)
        assert '"_id"' not in r.text
