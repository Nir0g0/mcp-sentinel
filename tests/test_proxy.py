import json

import pytest
from fastapi.testclient import TestClient

from sentinel.app import app
from sentinel.config import get_settings


@pytest.fixture
def upstream_url(monkeypatch, temp_db):
    url = "http://upstream.test/mcp"
    monkeypatch.setenv("SENTINEL_UPSTREAM_URL", url)
    monkeypatch.setenv("SENTINEL_AUTH_ENABLED", "false")
    get_settings.cache_clear()
    yield url
    get_settings.cache_clear()


def test_proxy_forwards_request_body_to_upstream(httpx_mock, upstream_url):
    request_body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list",
        "params": {},
    }
    upstream_response = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"tools": [{"name": "search.query"}]},
    }
    httpx_mock.add_response(
        url=upstream_url, method="POST", json=upstream_response, status_code=200
    )

    with TestClient(app) as client:
        response = client.post("/mcp", json=request_body)

    assert response.status_code == 200
    assert response.json() == upstream_response

    forwarded = httpx_mock.get_request()
    assert forwarded is not None
    assert json.loads(forwarded.content) == request_body


def test_proxy_returns_502_when_upstream_unreachable(httpx_mock, upstream_url):
    import httpx

    httpx_mock.add_exception(httpx.ConnectError("nope"), url=upstream_url, method="POST")

    with TestClient(app) as client:
        response = client.post("/mcp", json={"jsonrpc": "2.0", "method": "tools/list", "id": 1})

    assert response.status_code == 502
    assert response.json()["error"] == "upstream unreachable"


def test_proxy_propagates_upstream_error_status(httpx_mock, upstream_url):
    httpx_mock.add_response(
        url=upstream_url,
        method="POST",
        status_code=500,
        json={"jsonrpc": "2.0", "id": 1, "error": {"code": -32000, "message": "boom"}},
    )

    with TestClient(app) as client:
        response = client.post("/mcp", json={"jsonrpc": "2.0", "method": "tools/list", "id": 1})

    assert response.status_code == 500
    assert response.json()["error"]["message"] == "boom"
