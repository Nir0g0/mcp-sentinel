from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from sentinel import __version__
from sentinel.api import router as api_router
from sentinel.audit import extract_method_and_tool, record_call
from sentinel.auth import require_auth
from sentinel.config import get_settings
from sentinel.db import get_sessionmaker
from sentinel.detector import analyze as analyze_for_injection
from sentinel.policy import load_policies
from sentinel.proxy import build_response, forward, select_request_headers


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http_client = httpx.AsyncClient()
    app.state.policies = load_policies(get_settings().policy_file)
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(api_router)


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
    client_id = claims.get("client_id")

    sm = get_sessionmaker()
    policies = request.app.state.policies

    decision = policies.evaluate(client_id=client_id, tool_name=tool_name)
    if decision == "deny":
        async with sm() as session:
            await record_call(
                session,
                client_id=client_id,
                method=method,
                tool_name=tool_name,
                input_body=body,
                output_body=b"",
                latency_ms=0,
                status="rejected",
                error_msg=f"policy denied {tool_name or method}",
            )
        return JSONResponse(
            status_code=403,
            content={"error": "policy denied", "tool": tool_name, "method": method},
        )

    signals = (
        analyze_for_injection(body.decode("utf-8", errors="replace"))
        if settings.detector_enabled
        else []
    )

    result = await forward(
        body=body,
        headers=headers,
        upstream_url=settings.upstream_url,
        client=client,
        timeout=settings.request_timeout_seconds,
    )

    if result.upstream_error:
        status_label = "error"
    elif result.status_code >= 400:
        status_label = "error"
    elif signals:
        status_label = "flagged"
    else:
        status_label = "ok"

    async with sm() as session:
        await record_call(
            session,
            client_id=client_id,
            method=method,
            tool_name=tool_name,
            input_body=body,
            output_body=result.body,
            latency_ms=result.latency_ms,
            status=status_label,
            error_msg=result.upstream_error,
            signals=signals,
        )

    return build_response(result)
