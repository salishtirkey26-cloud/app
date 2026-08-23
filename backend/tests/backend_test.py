"""
Backend tests for the single-user YouTube Analytics dashboard OAuth initiation flow.

Focus: prove the backend emits a correct, self-consistent redirect_uri so that a
Google-side `redirect_uri_mismatch` can be isolated to the Google Cloud Console
registration (user action) rather than the app.

Interactive Google consent is intentionally NOT automated.
"""
import os
from urllib.parse import urlparse, parse_qs

import pytest
import requests
from dotenv import dotenv_values

BACKEND_ENV = dotenv_values("/app/backend/.env")
FRONTEND_ENV = dotenv_values("/app/frontend/.env")

# The external preview URL declared by the main agent / registered in Google console
EXPECTED_REDIRECT_URI = BACKEND_ENV.get("OAUTH_REDIRECT_URI", "").strip('"').strip()
if not EXPECTED_REDIRECT_URI:
    raise RuntimeError("OAUTH_REDIRECT_URI missing from /app/backend/.env")

# Call the API through the same public host that the redirect URI points at.
BASE_URL = EXPECTED_REDIRECT_URI.split("/api/")[0].rstrip("/")
EXPECTED_CLIENT_ID_PREFIX = "76258994269-"
SCOPE_YT_READONLY = "https://www.googleapis.com/auth/youtube.readonly"
SCOPE_YTA_READONLY = "https://www.googleapis.com/auth/yt-analytics.readonly"


@pytest.fixture(scope="session")
def api():
    s = requests.Session()
    s.headers.update({"Accept": "application/json"})
    return s


@pytest.fixture(scope="session")
def config_payload(api):
    r = api.get(f"{BASE_URL}/api/youtube/config", timeout=30)
    assert r.status_code == 200, f"config returned {r.status_code}: {r.text[:300]}"
    return r.json()


@pytest.fixture(scope="session")
def auth_url_payload(api):
    r = api.get(f"{BASE_URL}/api/youtube/auth/url", timeout=30)
    assert r.status_code == 200, f"auth/url returned {r.status_code}: {r.text[:300]}"
    return r.json()


# ---------------- Health ----------------
class TestHealth:
    def test_api_root(self, api):
        r = api.get(f"{BASE_URL}/api/", timeout=30)
        assert r.status_code == 200
        assert "message" in r.json()

    def test_no_mongo_object_id_leak(self, config_payload):
        assert "_id" not in config_payload


# ---------------- GET /api/youtube/config ----------------
class TestYoutubeConfig:
    def test_credentials_configured_true(self, config_payload):
        assert config_payload.get("credentials_configured") is True

    def test_redirect_uri_exact_value(self, config_payload):
        assert config_payload.get("redirect_uri") == EXPECTED_REDIRECT_URI

    def test_redirect_uri_shape(self, config_payload):
        uri = config_payload["redirect_uri"]
        p = urlparse(uri)
        assert p.scheme == "https"
        assert p.path == "/api/youtube/callback"
        assert not uri.endswith("/"), "redirect_uri must not have a trailing slash"
        assert p.query == "" and p.fragment == ""

    def test_scopes_exposed(self, config_payload):
        scopes = config_payload.get("scopes")
        assert isinstance(scopes, list)
        assert set(scopes) == {
            SCOPE_YT_READONLY,
            SCOPE_YTA_READONLY,
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.force-ssl",
        }


# ---------------- GET /api/youtube/auth/url ----------------
class TestYoutubeAuthUrl:
    def test_url_present_and_google_endpoint(self, auth_url_payload):
        url = auth_url_payload.get("url")
        assert isinstance(url, str) and url
        p = urlparse(url)
        assert f"{p.scheme}://{p.netloc}{p.path}" == "https://accounts.google.com/o/oauth2/v2/auth"

    def test_redirect_uri_matches_config_exactly(self, auth_url_payload, config_payload):
        q = parse_qs(urlparse(auth_url_payload["url"]).query)
        assert "redirect_uri" in q
        decoded = q["redirect_uri"][0]  # parse_qs already URL-decodes
        assert decoded == config_payload["redirect_uri"], (
            f"auth URL redirect_uri {decoded!r} != config redirect_uri "
            f"{config_payload['redirect_uri']!r}"
        )
        assert decoded == EXPECTED_REDIRECT_URI

    def test_client_id(self, auth_url_payload):
        q = parse_qs(urlparse(auth_url_payload["url"]).query)
        cid = q["client_id"][0]
        assert cid.startswith(EXPECTED_CLIENT_ID_PREFIX)
        assert cid.endswith(".apps.googleusercontent.com")

    def test_oauth_params(self, auth_url_payload):
        q = parse_qs(urlparse(auth_url_payload["url"]).query)
        assert q["response_type"][0] == "code"
        assert q["access_type"][0] == "offline"
        assert q["prompt"][0] == "consent"
        assert q.get("state") and len(q["state"][0]) >= 16

    def test_scopes_in_auth_url(self, auth_url_payload):
        q = parse_qs(urlparse(auth_url_payload["url"]).query)
        scope = q["scope"][0]
        assert SCOPE_YT_READONLY in scope
        assert SCOPE_YTA_READONLY in scope

    def test_state_is_unique_per_call(self, api, auth_url_payload):
        r = api.get(f"{BASE_URL}/api/youtube/auth/url", timeout=30)
        assert r.status_code == 200
        s1 = parse_qs(urlparse(auth_url_payload["url"]).query)["state"][0]
        s2 = parse_qs(urlparse(r.json()["url"]).query)["state"][0]
        assert s1 != s2


# ---------------- GET /api/youtube/status ----------------
class TestYoutubeStatus:
    def test_status_shape(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/status", timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert data.get("credentials_configured") is True
        assert isinstance(data.get("connected"), bool)
        if data["connected"]:
            assert isinstance(data.get("can_upload"), bool)
        assert "_id" not in data


# ---------------- GET /api/youtube/analytics ----------------
class TestYoutubeAnalytics:
    def test_analytics_state_dependent(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/analytics", timeout=60)
        assert r.status_code in (200, 401), f"got {r.status_code}: {r.text[:300]}"
        if r.status_code == 401:
            assert r.json().get("detail") == "not_connected"

    @pytest.mark.parametrize("rng", [28, 90, 365, 7, -1])
    def test_analytics_range_param(self, api, rng):
        r = api.get(f"{BASE_URL}/api/youtube/analytics", params={"range": rng}, timeout=60)
        assert r.status_code in (200, 401), f"got {r.status_code}: {r.text[:300]}"
        if r.status_code == 401:
            assert r.json().get("detail") == "not_connected"

    def test_analytics_invalid_range_type(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/analytics", params={"range": "abc"}, timeout=60)
        assert r.status_code == 422


# ---------------- GET /api/youtube/callback (error paths only) ----------------
class TestCallbackErrorPaths:
    def test_callback_without_code_redirects(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/callback", allow_redirects=False, timeout=30)
        assert r.status_code in (302, 307), f"got {r.status_code}"
        loc = r.headers.get("location", "")
        assert "connected=0" in loc and "no_code" in loc

    def test_callback_with_access_denied_redirects(self, api):
        r = api.get(f"{BASE_URL}/api/youtube/callback", params={"error": "access_denied"},
                    allow_redirects=False, timeout=30)
        assert r.status_code in (302, 307)
        assert "reason=access_denied" in r.headers.get("location", "")


# ---------------- Consistency between code paths / env ----------------
class TestRedirectUriConsistency:
    def test_server_uses_single_env_var(self):
        src = open("/app/backend/server.py", encoding="utf-8").read()
        # config, auth/url and callback must all reference OAUTH_REDIRECT_URI
        assert src.count('"redirect_uri": OAUTH_REDIRECT_URI') >= 3, (
            "All of config/auth-url/callback must use the same OAUTH_REDIRECT_URI value"
        )
        assert 'os.environ.get(\'OAUTH_REDIRECT_URI\'' in src

    def test_frontend_backend_url_host_matches_redirect_host(self):
        fe = (FRONTEND_ENV.get("REACT_APP_BACKEND_URL") or "").strip('"').rstrip("/")
        assert fe, "REACT_APP_BACKEND_URL missing in /app/frontend/.env"
        assert urlparse(fe).netloc == urlparse(EXPECTED_REDIRECT_URI).netloc, (
            f"Frontend calls {urlparse(fe).netloc} but OAUTH_REDIRECT_URI points to "
            f"{urlparse(EXPECTED_REDIRECT_URI).netloc}"
        )

    def test_redirect_uri_reachable_on_its_own_host(self, api):
        """The registered redirect URI must be served by this deployment."""
        r = api.get(EXPECTED_REDIRECT_URI, allow_redirects=False, timeout=30)
        assert r.status_code in (302, 307), f"redirect target not served: {r.status_code}"
