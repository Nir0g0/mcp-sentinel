"""Transparent forwarder for MCP JSON-RPC requests."""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx
from fastapi import Request, Response
from fastapi.responses import JSONResponse

# Hop-by-hop per RFC 7230, plus content-encoding/content-length which httpx already
# handles on the way out.
_HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "content-encoding",
    "content-length",
}

_FORWARDED_REQUEST_HEADERS = {"content-type", "accept", "authorization", "mcp-protocol-version"}


@dataclass
class ProxyResult:
    status_code: int
    body: bytes
    latency_ms: int
    upstream_error: str | None = None


def select_request_headers(request: Request) -> dict[str, str]:
    headers = {
        k: v for k, v in request.headers.items() if k.lower() in _FORWARDED_REQUEST_HEADERS
    }
    headers.setdefault("content-type", "application/json")
    return headers


async def forward(
    body: bytes,
    headers: dict[str, str],
    upstream_url: str,
    client: httpx.AsyncClient,
    timeout: float = 30.0,
) -> ProxyResult:
    start = time.perf_counter()
    try:
        upstream_response = await client.post(
            upstream_url, content=body, headers=headers, timeout=timeout
        )
    except httpx.HTTPError as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return ProxyResult(
            status_code=502,
            body=b'{"error":"upstream unreachable"}',
            latency_ms=elapsed_ms,
            upstream_error=str(exc),
        )

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return ProxyResult(
        status_code=upstream_response.status_code,
        body=upstream_response.content,
        latency_ms=elapsed_ms,
    )


def build_response(result: ProxyResult) -> Response:
    if result.upstream_error is not None:
        return JSONResponse(
            status_code=result.status_code,
            content={"error": "upstream unreachable", "detail": result.upstream_error},
        )
    return Response(
        content=result.body,
        status_code=result.status_code,
        media_type="application/json",
    )
