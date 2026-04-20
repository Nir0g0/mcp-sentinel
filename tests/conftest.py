import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio

from sentinel import db as db_module
from sentinel.config import get_settings


@pytest_asyncio.fixture
async def temp_db(monkeypatch):
    """Provide a fresh aiosqlite database with schema created from models."""
    tmpdir = tempfile.mkdtemp()
    db_path = Path(tmpdir) / "test.db"
    url = f"sqlite+aiosqlite:///{db_path.as_posix()}"

    monkeypatch.setenv("SENTINEL_DATABASE_URL", url)
    get_settings.cache_clear()
    await db_module.reset_engine()

    from sentinel.db import Base, get_engine

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Dispose the engine so each TestClient loop creates its own bound to that loop.
    # Required because aiosqlite connections are loop-bound.
    await db_module.reset_engine()

    yield url

    await db_module.reset_engine()
    get_settings.cache_clear()
    try:
        os.remove(db_path)
    except OSError:
        pass
