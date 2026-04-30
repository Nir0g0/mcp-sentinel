# MCP Sentinel

A reverse proxy that sits in front of any MCP server. Every tool call gets logged with input/output hashes, latency, and client identity. Bearer tokens are validated before the request reaches the upstream. A YAML policy file decides who can call what. A heuristic detector flags obvious prompt-injection attempts. A small React dashboard shows it all.

> Built because the MCP 2026 roadmap calls out audit trails and enterprise auth as the two biggest gaps in the ecosystem, and most teams running agents in production have no idea what their tools are actually being asked to do.

## Quickstart

```bash
cp .env.example .env
docker compose up --build
```

Then:

- `http://localhost:8000/mcp` — point your MCP client here instead of the upstream
- `http://localhost:8000/api/calls` — raw audit JSON
- `http://localhost:5173` — dashboard

The default config proxies to `http://upstream-mcp:8080/mcp`. Change `SENTINEL_UPSTREAM_URL` in `.env` to point at your own server.

## What it does

| Feature | Where |
|---|---|
| Forwards MCP JSON-RPC verbatim, captures latency | `sentinel/proxy.py` |
| Validates JWT bearer tokens, audience + issuer checked | `sentinel/auth.py` |
| Writes one row per call (input/output hashes only — never raw payloads) | `sentinel/audit.py` |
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

Sentinel is a single FastAPI app. Every `/mcp` POST runs through auth → policy → forward → detector → audit, then returns the upstream's response unchanged. Hashes go to the DB; raw bodies don't, so the audit table can't leak credentials embedded in tool inputs.

## Local development

```bash
python -m venv .venv && source .venv/bin/activate    # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"
pytest
uvicorn sentinel.app:app --reload
```

The default `SENTINEL_DATABASE_URL` is sqlite — no Postgres required for tests. To run migrations:

```bash
alembic upgrade head
```

The dashboard runs on its own:

```bash
cd dashboard
npm install
npm run dev
```

## Configuration

All settings come from `SENTINEL_*` environment variables (see `.env.example`).

| Var | Default | Notes |
|---|---|---|
| `SENTINEL_UPSTREAM_URL` | `http://localhost:8080/mcp` | The server you're putting Sentinel in front of |
| `SENTINEL_AUTH_ENABLED` | `true` | Set `false` to bypass JWT checks (dev only) |
| `SENTINEL_JWT_SECRET` | `change-me` | HS256 secret. **Replace this.** |
| `SENTINEL_JWT_AUDIENCE` | `mcp-sentinel` | Required `aud` claim |
| `SENTINEL_JWT_ISSUER` | `local-dev` | Required `iss` claim |
| `SENTINEL_POLICY_FILE` | `""` | Path to YAML policies; empty = allow-all |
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

First match wins. `*` is a literal wildcard (no glob — that was deliberate, fewer surprises). When no rule matches, `default_action` decides.

## Tests

```bash
pytest
```

43 tests covering each milestone. The DB tests use aiosqlite with a per-test temp file. Proxy tests mock the upstream via `pytest-httpx`.

## Limitations

- HTTP/SSE transport only. stdio transport isn't proxied; that's a different problem.
- The injection detector is regex heuristics. It catches the obvious cases. The optional LLM-based detector is intentionally not wired up by default — needs an API key, and false positives on real tool inputs were too noisy to ship as a default.
- Single tenant. No per-team isolation.
- No rate limiting. Pair Sentinel with whatever your platform uses for that.

## Layout

```
sentinel/       FastAPI app, auth, audit, detector, policy, proxy
dashboard/      Vite + React + Tailwind, four tabs polling /api/*
alembic/        Migrations
tests/          pytest suite
config/         Default policies.yml
SPEC.md         Full design doc with all ten milestones
```
