"""
Regression tests for the STUCK SPINNER bug: the backend must not block the
single-worker event loop. Fire concurrent requests at the read endpoints and
assert they all return 200 quickly (i.e. served in parallel, not serialized).
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import requests
from dotenv import dotenv_values

BACKEND_ENV = dotenv_values("/app/backend/.env")
EXPECTED_REDIRECT_URI = (BACKEND_ENV.get("OAUTH_REDIRECT_URI") or "").strip('"').strip()
if not EXPECTED_REDIRECT_URI:
    raise RuntimeError("OAUTH_REDIRECT_URI missing from /app/backend/.env")
BASE_URL = EXPECTED_REDIRECT_URI.split("/api/")[0].rstrip("/")


def _get(path, **kwargs):
    return requests.get(f"{BASE_URL}{path}", timeout=30, **kwargs)


class TestEventLoopNotBlocked:
    def test_10_concurrent_config_requests(self):
        started = time.time()
        with ThreadPoolExecutor(max_workers=10) as ex:
            futures = [ex.submit(_get, "/api/youtube/config") for _ in range(10)]
            results = [f.result() for f in futures]
        elapsed = time.time() - started
        assert all(r.status_code == 200 for r in results), [r.status_code for r in results]
        for r in results:
            body = r.json()
            assert body["credentials_configured"] is True
            assert body["redirect_uri"] == EXPECTED_REDIRECT_URI
        assert elapsed < 5, f"10 concurrent /config took {elapsed:.2f}s (event loop likely blocked)"

    def test_mixed_concurrent_config_and_status(self):
        paths = ["/api/youtube/config", "/api/youtube/status"] * 5
        started = time.time()
        with ThreadPoolExecutor(max_workers=10) as ex:
            results = list(ex.map(_get, paths))
        elapsed = time.time() - started
        assert all(r.status_code == 200 for r in results), [r.status_code for r in results]
        assert elapsed < 5, f"mixed concurrency took {elapsed:.2f}s"

    def test_status_single_latency(self):
        started = time.time()
        r = _get("/api/youtube/status")
        elapsed = time.time() - started
        assert r.status_code == 200
        data = r.json()
        assert data.get("credentials_configured") is True
        assert isinstance(data.get("connected"), bool)
        assert elapsed < 2, f"/status took {elapsed:.2f}s"

    def test_analytics_is_fast(self):
        """Connected -> 200, disconnected -> 401; either way it must be fast."""
        started = time.time()
        r = _get("/api/youtube/analytics")
        elapsed = time.time() - started
        assert r.status_code in (200, 401), f"{r.status_code}: {r.text[:300]}"
        if r.status_code == 401:
            assert r.json().get("detail") == "not_connected"
        assert elapsed < 15, f"/analytics took {elapsed:.2f}s"

    def test_callback_no_code_redirects_fast(self):
        started = time.time()
        r = _get("/api/youtube/callback", allow_redirects=False)
        elapsed = time.time() - started
        assert r.status_code in (302, 307), r.status_code
        assert "connected=0" in r.headers.get("location", "")
        assert elapsed < 3, f"/callback took {elapsed:.2f}s"

    def test_analytics_does_not_block_status(self):
        """A concurrent analytics call (401 path) must not delay /status."""
        with ThreadPoolExecutor(max_workers=6) as ex:
            futures = [ex.submit(_get, "/api/youtube/analytics") for _ in range(3)]
            started = time.time()
            status_futures = [ex.submit(_get, "/api/youtube/status") for _ in range(3)]
            status_results = [f.result() for f in status_futures]
            elapsed = time.time() - started
            [f.result() for f in futures]
        assert all(r.status_code == 200 for r in status_results)
        assert elapsed < 5, f"/status blocked for {elapsed:.2f}s during analytics load"
