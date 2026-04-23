from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from jose import jwt

from sentinel.app import app
from sentinel.auth import AuthError, _extract_bearer, decode_token
from sentinel.config import Settings, get_settings


@pytest.fixture
def auth_settings(monkeypatch, temp_db):
    monkeypatch.setenv("SENTINEL_AUTH_ENABLED", "true")
    monkeypatch.setenv("SENTINEL_JWT_SECRET", "test-secret-not-for-prod")
    monkeypatch.setenv("SENTINEL_JWT_AUDIENCE", "mcp-sentinel")
    monkeypatch.setenv("SENTINEL_JWT_ISSUER", "test-issuer")
    monkeypatch.setenv("SENTINEL_UPSTREAM_URL", "http://upstream.test/mcp")
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


def _make_token(settings: Settings, **overrides) -> str:
    claims = {
        "sub": "agent-1",
        "aud": settings.jwt_audience,
        "iss": settings.jwt_issuer,
        "exp": datetime.now(tz=timezone.utc) + timedelta(minutes=10),
        **overrides,
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def test_extract_bearer_rejects_missing_header():
    with pytest.raises(AuthError):
        _extract_bearer(None)


def test_extract_bearer_rejects_non_bearer_scheme():
    with pytest.raises(AuthError):
        _extract_bearer("Basic abc")


def test_decode_token_round_trip(auth_settings):
    token = _make_token(auth_settings)
    claims = decode_token(token, auth_settings)
    assert claims["sub"] == "agent-1"


def test_decode_token_rejects_wrong_secret(auth_settings):
    bad = jwt.encode(
        {
            "sub": "x",
            "aud": auth_settings.jwt_audience,
            "iss": auth_settings.jwt_issuer,
        },
        "different-secret",
        algorithm=auth_settings.jwt_algorithm,
    )
    with pytest.raises(AuthError):
        decode_token(bad, auth_settings)


def test_decode_token_rejects_wrong_audience(auth_settings):
    token = jwt.encode(
        {"sub": "x", "aud": "someone-else", "iss": auth_settings.jwt_issuer},
        auth_settings.jwt_secret,
        algorithm=auth_settings.jwt_algorithm,
    )
    with pytest.raises(AuthError):
        decode_token(token, auth_settings)


def test_proxy_rejects_request_without_token(httpx_mock, auth_settings):
    with TestClient(app) as client:
        response = client.post("/mcp", json={"jsonrpc": "2.0", "method": "tools/list", "id": 1})
    assert response.status_code == 401
    assert response.headers.get("www-authenticate", "").lower().startswith("bearer")


def test_proxy_accepts_valid_token(httpx_mock, auth_settings):
    httpx_mock.add_response(
        url="http://upstream.test/mcp",
        method="POST",
        json={"jsonrpc": "2.0", "id": 1, "result": {}},
    )
    token = _make_token(auth_settings, client_id="agent-42")

    with TestClient(app) as client:
        response = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "tools/list", "id": 1},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200
