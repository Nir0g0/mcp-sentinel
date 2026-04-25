"""Persist a structured record for every proxied MCP call."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.detector import Signal
from sentinel.models import AnomalyEvent, AuditLog


def sha256_hex(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def extract_method_and_tool(raw_body: bytes) -> tuple[str, str | None]:
    """Pull the JSON-RPC method and (if applicable) the called tool's name.

    Returns ('-', None) if the body isn't parseable JSON. The proxy still records
    the call — we just lose method-level granularity.
    """
    if not raw_body:
        return "-", None
    try:
        parsed: dict[str, Any] = json.loads(raw_body)
    except (ValueError, json.JSONDecodeError):
        return "-", None

    method = str(parsed.get("method", "-"))
    tool_name: str | None = None
    if method == "tools/call":
        params = parsed.get("params") or {}
        if isinstance(params, dict):
            name = params.get("name")
            if isinstance(name, str):
                tool_name = name
    return method, tool_name


async def record_call(
    session: AsyncSession,
    *,
    client_id: str | None,
    method: str,
    tool_name: str | None,
    input_body: bytes,
    output_body: bytes,
    latency_ms: int,
    status: str,
    error_msg: str | None = None,
    signals: list[Signal] | None = None,
) -> AuditLog:
    log = AuditLog(
        client_id=client_id,
        tool_name=tool_name or "-",
        method=method,
        input_hash=sha256_hex(input_body) if input_body else None,
        output_hash=sha256_hex(output_body) if output_body else None,
        latency_ms=latency_ms,
        status=status,
        error_msg=error_msg,
    )
    session.add(log)
    await session.flush()  # populate log.id for FK below
    if signals:
        for s in signals:
            session.add(
                AnomalyEvent(
                    audit_log_id=log.id,
                    detector="heuristic",
                    signal=f"{s.name}: {s.excerpt}",
                    severity=s.severity,
                )
            )
    await session.commit()
    await session.refresh(log)
    return log
