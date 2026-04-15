# MCP Sentinel — Spec

## Problem

MCP (Model Context Protocol) lets LLM agents call tools on remote servers. That's powerful. It's also a blind spot: most teams deploying MCP have no idea what tools their agents are calling, with what inputs, or whether those calls are authorized. The official MCP 2026 roadmap explicitly flags "audit trails and observability" and "enterprise auth" as the two biggest open gaps in the ecosystem. When an agent goes wrong in production — and they do — you need to know what it did.

## Solution

MCP Sentinel is a transparent proxy that sits between any MCP client and server. It logs every tool call with full context, enforces OAuth 2.0 auth policies, detects prompt injection attempts in tool descriptions and inputs, and surfaces everything in a live React dashboard. Drop it in front of any existing MCP server with one config change — no modifications to client or server required.

## User Stories

- As a platform engineer, I want every MCP tool call logged with timestamp, tool name, input hash, output hash, and latency so I have a complete audit trail
- As a security engineer, I want unauthenticated requests rejected before they reach the MCP server so unauthorized clients can never call tools
- As an ML engineer, I want prompt injection attempts in tool inputs flagged automatically so I know when an agent is being manipulated
- As a team lead, I want a live dashboard showing call volume, error rates, and anomalies per tool so I can monitor agent behavior without reading logs
- As an ops engineer, I want to define allow/deny policies per tool per client in a config file so I can restrict which agents can use which tools

## Architecture

```
┌─────────────────┐         ┌──────────────────────────┐         ┌─────────────────┐
│   MCP Client    │──JSON──▶│       MCP Sentinel        │──JSON──▶│   MCP Server    │
│ (Claude, agent) │◀──JSON──│   (FastAPI proxy layer)   │◀──JSON──│  (any server)   │
└─────────────────┘         └──────────┬───────────────┘         └─────────────────┘
                                        │
                          ┌─────────────▼──────────────┐
                          │       PostgreSQL            │
                          │  (audit_logs, policies,     │
                          │   anomaly_events)           │
                          └─────────────┬──────────────┘
                                        │
                          ┌─────────────▼──────────────┐
                          │     React Dashboard         │
                          │  (live feed, metrics,       │
                          │   anomaly alerts)           │
                          └────────────────────────────┘
```

**Components:**
- **Proxy layer** (`sentinel/proxy.py`): FastAPI app that forwards MCP JSON-RPC calls, intercepts at tool call boundaries
- **Auth middleware** (`sentinel/auth.py`): Validates OAuth 2.0 Bearer tokens, rejects unauthorized requests
- **Injection detector** (`sentinel/detector.py`): Heuristic + optional LLM-based analysis of tool inputs/descriptions
- **Audit logger** (`sentinel/audit.py`): Writes structured log entries to PostgreSQL
- **Policy engine** (`sentinel/policy.py`): Evaluates allow/deny rules from config file
- **Dashboard** (`dashboard/`): React + Vite app consuming a REST API over the audit DB

## Tech Stack

- **Python / FastAPI** — proxy and API layer; async-native, fits the streaming nature of MCP
- **MCP Python SDK** (`mcp`) — parse and re-emit MCP JSON-RPC messages correctly
- **PostgreSQL** — structured audit logs with queryable fields; TimescaleDB-compatible schema for time-series metrics
- **SQLAlchemy + Alembic** — ORM and migrations
- **React + Vite + Tailwind** — dashboard; Recharts for time-series graphs
- **httpx** — async HTTP client for forwarding to upstream MCP server
- **python-jose** — JWT/OAuth token validation
- **Docker Compose** — one-command local setup

## Data Model

```sql
-- Core audit log
audit_logs (
  id          UUID PRIMARY KEY,
  ts          TIMESTAMPTZ NOT NULL,
  client_id   TEXT,           -- extracted from OAuth token
  tool_name   TEXT NOT NULL,
  method      TEXT NOT NULL,  -- 'tools/call', 'tools/list', etc.
  input_hash  TEXT,           -- SHA-256 of raw input JSON
  output_hash TEXT,           -- SHA-256 of raw output JSON
  latency_ms  INTEGER,
  status      TEXT,           -- 'ok', 'error', 'rejected', 'flagged'
  error_msg   TEXT
)

-- Anomaly/injection events
anomaly_events (
  id           UUID PRIMARY KEY,
  audit_log_id UUID REFERENCES audit_logs(id),
  ts           TIMESTAMPTZ NOT NULL,
  detector     TEXT,          -- 'heuristic', 'llm'
  signal       TEXT,          -- what triggered it
  severity     TEXT           -- 'low', 'medium', 'high'
)

-- Per-tool access policies
policies (
  id         UUID PRIMARY KEY,
  client_id  TEXT NOT NULL,
  tool_name  TEXT NOT NULL,   -- '*' for wildcard
  action     TEXT NOT NULL,   -- 'allow' or 'deny'
  created_at TIMESTAMPTZ DEFAULT NOW()
)
```

## API / Interface

**Proxy endpoints (transparent forwarding):**
- `POST /mcp` — main MCP JSON-RPC endpoint; all requests pass through here

**Dashboard REST API:**
- `GET /api/calls?limit=50&offset=0` — paginated audit log
- `GET /api/calls/stats?window=1h` — call volume, error rate, latency p50/p95 per tool
- `GET /api/anomalies?limit=20` — recent anomaly events
- `GET /api/policies` — list current policies
- `POST /api/policies` — create/update a policy

**Dashboard UI screens:**
1. **Live Feed** — streaming table of recent tool calls, color-coded by status
2. **Metrics** — per-tool call volume, latency, error rate over time (Recharts)
3. **Anomalies** — flagged events with detector reasoning
4. **Policies** — read/write config for allow/deny rules

## Out of Scope

- Support for MCP transports other than HTTP/SSE (stdio transport is not proxied)
- Multi-tenant SaaS deployment (single-team local/self-hosted only)
- LLM-based detection enabled by default (requires API key; heuristic-only is the default)
- Storing raw inputs/outputs in DB (hashes only, for privacy)
- Rate limiting (out of scope for v1)

## Success Criteria

- Proxy correctly forwards all MCP JSON-RPC methods without modification
- Auth middleware rejects requests with missing/invalid tokens (unit tested)
- Audit log captures every proxied call with all required fields
- Heuristic injection detector flags known-bad patterns with <1% false positive rate on test corpus
- Dashboard loads and displays live call feed within 2s of a tool call occurring
- Full setup via `docker-compose up` in under 5 minutes

## Milestones

1. **Project scaffold** — repo structure, Dockerfile, docker-compose, pyproject.toml, env config (~2h)
2. **Database schema + migrations** — SQLAlchemy models, Alembic setup, seed script (~2h)
3. **Core proxy** — FastAPI app that forwards MCP JSON-RPC calls to upstream server, e2e test (~3h)
4. **Auth middleware** — OAuth Bearer token validation, reject unauthorized, unit tests (~2h)
5. **Audit logger** — write structured log entries on every proxied call, integration test (~2h)
6. **Policy engine** — YAML config file, allow/deny evaluation, unit tests (~2h)
7. **Injection detector** — heuristic rules (keyword patterns, suspicious structures), unit tests (~3h)
8. **Dashboard API** — REST endpoints over audit DB, Pydantic response models (~2h)
9. **React dashboard** — Vite scaffold, live feed table, metrics charts, anomalies tab (~4h)
10. **Docker + README** — complete docker-compose, full README with setup/usage/architecture (~2h)
