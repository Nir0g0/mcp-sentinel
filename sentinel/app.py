from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Request

from sentinel import __version__
from sentinel.auth import require_auth
from sentinel.config import get_settings
from sentinel.proxy import build_response, forward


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
    result = await forward(
        request,
        upstream_url=settings.upstream_url,
        client=client,
        timeout=settings.request_timeout_seconds,
    )
    request.state.client_id = claims.get("client_id")
    return build_response(result)
