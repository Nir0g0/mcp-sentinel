"""Read/write REST endpoints that the dashboard calls."""
from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.db import get_sessionmaker
from sentinel.models import AnomalyEvent, AuditLog, Policy

router = APIRouter(prefix="/api", tags=["dashboard"])


class CallEntry(BaseModel):
    id: str
    ts: datetime
    client_id: str | None
    tool_name: str
    method: str
    status: str
    latency_ms: int | None
    error_msg: str | None


class ToolStats(BaseModel):
    tool_name: str
    count: int
    error_count: int
    error_rate: float
    p50_latency_ms: float | None
    p95_latency_ms: float | None
    mean_latency_ms: float | None


class StatsResponse(BaseModel):
    window: str
    since: datetime
    total_calls: int
    error_count: int
    flagged_count: int
    by_tool: list[ToolStats]


class AnomalyEntry(BaseModel):
    id: str
    audit_log_id: str
    ts: datetime
    detector: str
    signal: str
    severity: str


class PolicyEntry(BaseModel):
    id: str
    client_id: str
    tool_name: str
    action: str
    created_at: datetime


class PolicyCreate(BaseModel):
    client_id: str = Field(min_length=1, max_length=255)
    tool_name: str = Field(min_length=1, max_length=255)
    action: str = Field(pattern="^(allow|deny)$")


_WINDOW_TO_DELTA = {
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "1h": timedelta(hours=1),
    "6h": timedelta(hours=6),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
}


def _percentile(values: list[int], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


async def _session() -> AsyncSession:
    sm = get_sessionmaker()
    return sm()


@router.get("/calls", response_model=list[CallEntry])
async def list_calls(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    sm = get_sessionmaker()
    async with sm() as session:
        stmt = select(AuditLog).order_by(AuditLog.ts.desc()).limit(limit).offset(offset)
        rows = (await session.execute(stmt)).scalars().all()
        return [
            CallEntry(
                id=r.id,
                ts=r.ts,
                client_id=r.client_id,
                tool_name=r.tool_name,
                method=r.method,
                status=r.status,
                latency_ms=r.latency_ms,
                error_msg=r.error_msg,
            )
            for r in rows
        ]


@router.get("/calls/stats", response_model=StatsResponse)
async def call_stats(window: str = Query("1h")):
    if window not in _WINDOW_TO_DELTA:
        raise HTTPException(status_code=400, detail=f"unsupported window: {window}")

    since = datetime.now(timezone.utc) - _WINDOW_TO_DELTA[window]

    sm = get_sessionmaker()
    async with sm() as session:
        rows = (
            await session.execute(select(AuditLog).where(AuditLog.ts >= since))
        ).scalars().all()

    by_tool: dict[str, list[AuditLog]] = defaultdict(list)
    for r in rows:
        by_tool[r.tool_name].append(r)

    tool_stats: list[ToolStats] = []
    for tool, calls in by_tool.items():
        latencies = [c.latency_ms for c in calls if c.latency_ms is not None]
        errors = sum(1 for c in calls if c.status == "error")
        tool_stats.append(
            ToolStats(
                tool_name=tool,
                count=len(calls),
                error_count=errors,
                error_rate=errors / len(calls) if calls else 0.0,
                p50_latency_ms=_percentile(latencies, 0.5),
                p95_latency_ms=_percentile(latencies, 0.95),
                mean_latency_ms=statistics.mean(latencies) if latencies else None,
            )
        )

    tool_stats.sort(key=lambda s: s.count, reverse=True)
    return StatsResponse(
        window=window,
        since=since,
        total_calls=len(rows),
        error_count=sum(1 for r in rows if r.status == "error"),
        flagged_count=sum(1 for r in rows if r.status == "flagged"),
        by_tool=tool_stats,
    )


@router.get("/anomalies", response_model=list[AnomalyEntry])
async def list_anomalies(limit: int = Query(20, ge=1, le=200)):
    sm = get_sessionmaker()
    async with sm() as session:
        stmt = select(AnomalyEvent).order_by(AnomalyEvent.ts.desc()).limit(limit)
        rows = (await session.execute(stmt)).scalars().all()
        return [
            AnomalyEntry(
                id=r.id,
                audit_log_id=r.audit_log_id,
                ts=r.ts,
                detector=r.detector,
                signal=r.signal,
                severity=r.severity,
            )
            for r in rows
        ]


@router.get("/policies", response_model=list[PolicyEntry])
async def list_policies():
    sm = get_sessionmaker()
    async with sm() as session:
        rows = (
            await session.execute(select(Policy).order_by(Policy.created_at.desc()))
        ).scalars().all()
        return [
            PolicyEntry(
                id=r.id,
                client_id=r.client_id,
                tool_name=r.tool_name,
                action=r.action,
                created_at=r.created_at,
            )
            for r in rows
        ]


@router.post("/policies", response_model=PolicyEntry, status_code=201)
async def create_policy(body: PolicyCreate):
    sm = get_sessionmaker()
    async with sm() as session:
        policy = Policy(
            client_id=body.client_id,
            tool_name=body.tool_name,
            action=body.action,
        )
        session.add(policy)
        await session.commit()
        await session.refresh(policy)
        return PolicyEntry(
            id=policy.id,
            client_id=policy.client_id,
            tool_name=policy.tool_name,
            action=policy.action,
            created_at=policy.created_at,
        )
