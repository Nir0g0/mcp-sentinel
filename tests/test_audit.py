import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from sentinel.app import app
from sentinel.audit import extract_method_and_tool, sha256_hex
from sentinel.config import get_settings
from sentinel.db import get_sessionmaker
from sentinel.models import AuditLog


@pytest.fixture
def proxy_setup(monkeypatch, temp_db):
    monkeypatch.setenv("SENTINEL_UPSTREAM_URL", "http://upstream.test/mcp")
    monkeypatch.setenv("SENTINEL_AUTH_ENABLED", "false")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_extract_method_and_tool_for_tools_call():
    body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "search.query", "arguments": {"q": "x"}},
        }
    ).encode()
    method, tool = extract_method_and_tool(body)
    assert method == "tools/call"
    assert tool == "search.query"


def test_extract_method_and_tool_for_tools_list():
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()
    method, tool = extract_method_and_tool(body)
    assert method == "tools/list"
    assert tool is None


def test_extract_method_and_tool_handles_garbage():
    method, tool = extract_method_and_tool(b"not-json")
    assert method == "-"
    assert tool is None


def test_sha256_hex_is_deterministic():
    assert sha256_hex(b"abc") == sha256_hex(b"abc")
    assert len(sha256_hex(b"x")) == 64


@pytest.mark.asyncio
async def test_proxy_writes_audit_log_on_success(httpx_mock, proxy_setup):
    request_body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "search.query", "arguments": {"q": "MCP roadmap"}},
    }
    upstream_response = {"jsonrpc": "2.0", "id": 1, "result": {"hits": 7}}
    httpx_mock.add_response(
        url="http://upstream.test/mcp",
        method="POST",
        json=upstream_response,
        status_code=200,
    )

    with TestClient(app) as client:
        response = client.post("/mcp", json=request_body)
    assert response.status_code == 200

    sm = get_sessionmaker()
    async with sm() as session:
        rows = (await session.execute(select(AuditLog))).scalars().all()
        assert len(rows) == 1
        log = rows[0]
        assert log.method == "tools/call"
        assert log.tool_name == "search.query"
        assert log.status == "ok"
        assert log.client_id == "anonymous"
        assert log.input_hash is not None and len(log.input_hash) == 64
        assert log.output_hash is not None and len(log.output_hash) == 64
        assert log.latency_ms is not None and log.latency_ms >= 0


@pytest.mark.asyncio
async def test_proxy_writes_audit_log_on_upstream_failure(httpx_mock, proxy_setup):
    import httpx

    httpx_mock.add_exception(
        httpx.ConnectError("nope"), url="http://upstream.test/mcp", method="POST"
    )

    with TestClient(app) as client:
        response = client.post(
            "/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        )
    assert response.status_code == 502

    sm = get_sessionmaker()
    async with sm() as session:
        rows = (await session.execute(select(AuditLog))).scalars().all()
        assert len(rows) == 1
        assert rows[0].status == "error"
        assert rows[0].error_msg is not None
