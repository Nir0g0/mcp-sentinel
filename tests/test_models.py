import pytest
from sqlalchemy import select

from sentinel.db import get_sessionmaker
from sentinel.models import AnomalyEvent, AuditLog, Policy


@pytest.mark.asyncio
async def test_audit_log_round_trip(temp_db):
    sm = get_sessionmaker()
    async with sm() as session:
        log = AuditLog(
            tool_name="search.query",
            method="tools/call",
            input_hash="abc",
            output_hash="def",
            latency_ms=42,
            status="ok",
        )
        session.add(log)
        await session.commit()
        log_id = log.id

    async with sm() as session:
        result = await session.execute(select(AuditLog).where(AuditLog.id == log_id))
        loaded = result.scalar_one()
        assert loaded.tool_name == "search.query"
        assert loaded.latency_ms == 42
        assert loaded.status == "ok"


@pytest.mark.asyncio
async def test_anomaly_cascade_delete(temp_db):
    sm = get_sessionmaker()
    async with sm() as session:
        log = AuditLog(tool_name="t", method="tools/call")
        session.add(log)
        await session.flush()
        session.add(
            AnomalyEvent(
                audit_log_id=log.id, detector="heuristic", signal="ignore_previous", severity="high"
            )
        )
        await session.commit()
        log_id = log.id

    async with sm() as session:
        log = await session.get(AuditLog, log_id)
        await session.delete(log)
        await session.commit()

        remaining = (await session.execute(select(AnomalyEvent))).scalars().all()
        assert remaining == []


@pytest.mark.asyncio
async def test_policy_persisted(temp_db):
    sm = get_sessionmaker()
    async with sm() as session:
        session.add(Policy(client_id="agent-1", tool_name="shell.exec", action="deny"))
        await session.commit()

    async with sm() as session:
        policies = (await session.execute(select(Policy))).scalars().all()
        assert len(policies) == 1
        assert policies[0].action == "deny"
