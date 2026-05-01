# MCP Sentinel

A reverse proxy for MCP servers. Logs every tool call (with input/output hashes, latency, client identity), validates bearer tokens, enforces an allow/deny policy file, flags obvious prompt-injection patterns, and surfaces it all in a small React dashboard.

I built this because the MCP 2026 roadmap calls out audit trails and enterprise auth as the two biggest gaps in the ecosystem, and most teams running agents in prod have no real visibility into what their tools are being asked to do.

## Quickstart

```bash
cp .env.example .env
docker compose up --build
```

- `http://localhost:8000/mcp` is the proxy endpoint (point your MCP client here)
- `http://localhost:8000/api/calls` for raw audit JSON
- `http://localhost:5173` for the dashboard

Default config proxies to `http://upstream-mcp:8080/mcp`. Change `SENTINEL_UPSTREAM_URL` in `.env` to point at your own server.

## What it does

| Feature | Where |
|---|---|
| Forwards MCP JSON-RPC verbatim, captures latency | `sentinel/proxy.py` |
| Validates JWT bearer tokens (aud + iss checked) | `sentinel/auth.py` |
| Writes one row per call. Hashes only, never raw payloads | `sentinel/audit.py` |
| First-match-wins allow/deny rules from YAML | `sentinel/policy.py` |
| Regex heuristics for "ignore previous instructions", role override, chat-template injection, long base64 blobs | `sentinel/detector.py` |
| Live feed, per-tool p50/p95 latency, anomaly list, policy CRUD | `dashboard/` |

## Architecture

```
client ─▶ sentinel ─▶ upstream MCP server
              │
              ├─ auth         (reject before forward)
              ├─ policy       (reject before forward)
              ├─ detector     (flag, still forward)
              └─ audit log ──▶ Postgres ──▶ /api/* ──▶ dashboard
```

Single FastAPI app. Every `/mcp` POST runs auth, policy, forward, detector, audit, then returns the upstream response unchanged. Hashes go to the DB, raw bodies don't, so the audit table can't leak credentials that happen to be embedded in tool inputs.

## Local dev

```bash
python -m venv .venv && source .venv/bin/activate    # .venv\Scripts\activate on Windows
pip install -e ".[dev]"
pytest
uvicorn sentinel.app:app --reload
```

`SENTINEL_DATABASE_URL` defaults to sqlite, so no Postgres needed for tests. To run migrations:

```bash
alembic upgrade head
```

Dashboard separately:

```bash
cd dashboard
npm install
npm run dev
```

## Configuration

All settings via `SENTINEL_*` env vars (see `.env.example`).

| Var | Default | Notes |
|---|---|---|
| `SENTINEL_UPSTREAM_URL` | `http://localhost:8080/mcp` | The server you're putting Sentinel in front of |
| `SENTINEL_AUTH_ENABLED` | `true` | Set `false` to bypass JWT checks (dev only) |
| `SENTINEL_JWT_SECRET` | `change-me` | HS256 secret. **Replace this.** |
| `SENTINEL_JWT_AUDIENCE` | `mcp-sentinel` | Required `aud` claim |
| `SENTINEL_JWT_ISSUER` | `local-dev` | Required `iss` claim |
| `SENTINEL_POLICY_FILE` | `""` | Path to YAML policies. Empty = allow-all. |
| `SENTINEL_DETECTOR_ENABLED` | `true` | Heuristic injection detector |

## Policy file

```yaml
default_action: deny
policies:
  - client_id: "*"
    tool_name: "shell.exec"
    action: deny
  - client_id: "agent-readonly"
    tool_name: "*"
    action: allow
```

First match wins. `*` is a literal wildcard (no glob, on purpose, fewer surprises). When no rule matches, `default_action` decides.

## Tests

```bash
pytest
```

43 tests. The DB tests use aiosqlite with a per-test temp file. Proxy tests mock the upstream via `pytest-httpx`.

## Limitations

- HTTP/SSE transport only. stdio isn't proxied (that's a different problem).
- The injection detector is regex heuristics. Catches the obvious cases. There's a hook for an LLM-based detector but it's off by default; the false positive rate on real tool inputs was too noisy to ship enabled.
- Single tenant. No per-team isolation.
- No rate limiting. Use whatever your platform already does for that.

## Layout

```
sentinel/       FastAPI app, auth, audit, detector, policy, proxy
dashboard/      Vite + React + Tailwind. Four tabs polling /api/*.
alembic/        Migrations
tests/          pytest suite
config/         Default policies.yml
SPEC.md         Design doc, ten milestones
```
