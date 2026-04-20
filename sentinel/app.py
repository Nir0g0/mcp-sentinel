from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Request

from sentinel import __version__
from sentinel.audit import extract_method_and_tool, record_call
from sentinel.auth import require_auth
from sentinel.config import get_settings
from sentinel.db import get_sessionmaker
from sentinel.proxy import build_response, forward, select_request_headers


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http_client = httpx.AsyncClient()
    try:
        yield
    finally:
        await app.state.http_client.aclose()


app = FastAPI(
    title="MCP Sentinel",
    version=__version__,
    description="Security and observability proxy for MCP servers",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/mcp")
async def mcp_proxy(request: Request, claims: dict = Depends(require_auth)):
    settings = get_settings()
    client: httpx.AsyncClient = request.app.state.http_client

    body = await request.body()
    headers = select_request_headers(request)
    method, tool_name = extract_method_and_tool(body)

    result = await forward(
        body=body,
        headers=headers,
        upstream_url=settings.upstream_url,
        client=client,
        timeout=settings.request_timeout_seconds,
    )

    status_label = (
        "error" if result.upstream_error else ("ok" if result.status_code < 400 else "error")
    )
    sm = get_sessionmaker()
    async with sm() as session:
        await record_call(
            session,
            client_id=claims.get("client_id"),
            method=method,
            tool_name=tool_name,
            input_body=body,
            output_body=result.body,
            latency_ms=result.latency_ms,
            status=status_label,
            error_msg=result.upstream_error,
        )

    return build_response(result)
