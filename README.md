# MCP Sentinel

Security and observability proxy for MCP (Model Context Protocol) servers. Logs every tool call, enforces OAuth, detects prompt injection, and surfaces it all in a live React dashboard.

> Status: in active development. See `SPEC.md` for the full design and milestone plan.

## Quickstart

```bash
cp .env.example .env
docker compose up --build
```

- Proxy: http://localhost:8000
- Dashboard: http://localhost:5173

## Local development

```bash
pip install -e ".[dev]"
pytest
uvicorn sentinel.app:app --reload
```

## Layout

```
sentinel/   FastAPI proxy, auth, audit, policy, detector
dashboard/  React + Vite UI
alembic/    DB migrations
tests/      pytest suite
config/     YAML policy file
```
