import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from sentinel.app import app
from sentinel.config import get_settings
from sentinel.db import get_sessionmaker
from sentinel.models import AuditLog
from sentinel.policy import PolicyRule, PolicySet, load_policies, parse_policies


def test_parse_policies_returns_allow_all_when_empty():
    p = parse_policies({})
    assert p.evaluate(client_id="a", tool_name="b") == "allow"


def test_parse_policies_rejects_invalid_action():
    with pytest.raises(ValueError):
        parse_policies({"policies": [{"client_id": "*", "tool_name": "*", "action": "maybe"}]})


def test_evaluate_first_match_wins():
    rules = (
        PolicyRule(client_id="*", tool_name="shell.exec", action="deny"),
        PolicyRule(client_id="*", tool_name="*", action="allow"),
    )
    p = PolicySet(rules=rules, default_action="deny")
    assert p.evaluate(client_id="agent-1", tool_name="shell.exec") == "deny"
    assert p.evaluate(client_id="agent-1", tool_name="search.query") == "allow"


def test_evaluate_specific_client_overrides_wildcard():
    rules = (
        PolicyRule(client_id="agent-bad", tool_name="*", action="deny"),
        PolicyRule(client_id="*", tool_name="*", action="allow"),
    )
    p = PolicySet(rules=rules, default_action="deny")
    assert p.evaluate(client_id="agent-bad", tool_name="anything") == "deny"
    assert p.evaluate(client_id="agent-good", tool_name="anything") == "allow"


def test_evaluate_default_when_no_rules_match():
    rules = (PolicyRule(client_id="agent-only", tool_name="*", action="allow"),)
    p = PolicySet(rules=rules, default_action="deny")
    assert p.evaluate(client_id="other-agent", tool_name="x") == "deny"


def test_load_policies_reads_yaml(tmp_path: Path):
    cfg = tmp_path / "policies.yml"
    cfg.write_text(
        """
policies:
  - client_id: "*"
    tool_name: "shell.exec"
    action: deny
  - client_id: "*"
    tool_name: "*"
    action: allow
""".strip()
    )
    p = load_policies(str(cfg))
    assert p.evaluate(client_id="x", tool_name="shell.exec") == "deny"
    assert p.evaluate(client_id="x", tool_name="search.query") == "allow"


def test_load_policies_with_missing_file_returns_allow_all(tmp_path: Path):
    p = load_policies(str(tmp_path / "nope.yml"))
    assert p.evaluate(client_id="x", tool_name="y") == "allow"


@pytest.fixture
def deny_setup(monkeypatch, temp_db, tmp_path: Path):
    cfg = tmp_path / "policies.yml"
    cfg.write_text(
        'policies:\n  - {client_id: "*", tool_name: "shell.exec", action: deny}\n'
        '  - {client_id: "*", tool_name: "*", action: allow}\n'
    )
    monkeypatch.setenv("SENTINEL_POLICY_FILE", str(cfg))
    monkeypatch.setenv("SENTINEL_UPSTREAM_URL", "http://upstream.test/mcp")
    monkeypatch.setenv("SENTINEL_AUTH_ENABLED", "false")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_proxy_rejects_denied_tool_with_403(deny_setup):
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "shell.exec", "arguments": {"cmd": "ls"}},
    }
    with TestClient(app) as client:
        response = client.post("/mcp", json=body)
    assert response.status_code == 403
    assert response.json()["error"] == "policy denied"

    sm = get_sessionmaker()
    async with sm() as session:
        rows = (await session.execute(select(AuditLog))).scalars().all()
        assert len(rows) == 1
        assert rows[0].status == "rejected"
        assert rows[0].tool_name == "shell.exec"


@pytest.mark.asyncio
async def test_proxy_allows_other_tools(httpx_mock, deny_setup):
    httpx_mock.add_response(
        url="http://upstream.test/mcp",
        method="POST",
        json={"jsonrpc": "2.0", "id": 1, "result": {}},
    )
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "search.query", "arguments": {}},
    }
    with TestClient(app) as client:
        response = client.post("/mcp", json=body)
    assert response.status_code == 200
