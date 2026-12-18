"""Fixtures for the Phase 2 integration suite.

Every test runs against a throw-away PostgreSQL database created on the same
server as ``settings.SQLALCHEMY_DATABASE_URI`` (never the configured live
database), mirroring the Phase 1 migration-test isolation strategy.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.shared.infrastructure.outbox_model import OutboxEventModel

PROBE_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS phase2_atomic_probe (
    id SERIAL PRIMARY KEY,
    label VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""

NOTIFICATIONS_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    category VARCHAR(50) NOT NULL DEFAULT 'SYSTEM',
    level VARCHAR(50) NOT NULL DEFAULT 'INFO',
    action_url VARCHAR(500),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    task_type VARCHAR(50),
    task_id INTEGER,
    reminder_stage VARCHAR(50),
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE
)
"""


def _admin_engine(base_url: URL) -> Engine:
    return create_engine(
        base_url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 10},
    )


@pytest.fixture
def phase2_database_url() -> Iterator[URL]:
    """Create an isolated PostgreSQL database and drop it afterwards."""
    base_url = make_url(str(settings.SQLALCHEMY_DATABASE_URI))
    database_name = f"phase2_test_{uuid.uuid4().hex[:12]}"
    admin_engine = _admin_engine(base_url)

    try:
        with admin_engine.connect() as connection:
            connection.execute(
                text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
            )
            connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    except Exception as exc:  # pragma: no cover - environment dependent
        admin_engine.dispose()
        pytest.skip(f"PostgreSQL server unavailable: {exc}")

    try:
        yield base_url.set(database=database_name)
    finally:
        with admin_engine.connect() as connection:
            connection.execute(
                text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
            )
        admin_engine.dispose()


@pytest_asyncio.fixture
async def phase2_engine(
    phase2_database_url: URL,
) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(phase2_database_url)
    async with engine.begin() as connection:
        # Only the Phase 2 tables, independent of whichever business ORM models
        # happen to be registered by other test modules in the same session.
        await connection.run_sync(
            lambda sync_connection: OutboxEventModel.__table__.create(
                sync_connection, checkfirst=True
            )
        )
        await connection.execute(text("DROP TABLE IF EXISTS notifications CASCADE"))
        await connection.execute(text(PROBE_TABLE_DDL))
        await connection.execute(text(NOTIFICATIONS_TABLE_DDL))
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def session_factory(
    phase2_engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(phase2_engine, expire_on_commit=False)


async def fetch_scalar(factory: async_sessionmaker[AsyncSession], sql: str,
                       params: dict[str, Any] | None = None) -> Any:
    async with factory() as session:
        return (await session.execute(text(sql), params or {})).scalar_one()


__all__ = [
    "NOTIFICATIONS_TABLE_DDL",
    "PROBE_TABLE_DDL",
    "fetch_scalar",
    "phase2_database_url",
    "phase2_engine",
    "session_factory",
]
