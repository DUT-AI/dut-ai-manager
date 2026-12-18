"""Fixtures for the Phase 3 identity/RBAC/team integration suite.

Every test runs against a throw-away PostgreSQL database created on the same
server as ``settings.SQLALCHEMY_DATABASE_URI`` (never the configured live
database), mirroring the Phase 1/2 isolation strategy.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Session, sessionmaker
from starlette.testclient import TestClient

from app.auth.infrastructure.model import AccountModel
from app.core.config import settings
from app.main import create_app
from app.rbac.infrastructure.model import RoleModel, UserRoleModel
from app.shared.infrastructure.base_model import Base
from app.shared.infrastructure.email_service import EmailService
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.team.infrastructure.model import TeamMemberModel, TeamModel
from app.user.domain.entity import UserStatus
from app.user.infrastructure.model import UserModel
from app.utils.password import hash_password

# Importing the model modules registers their tables on ``Base.metadata``.
_ = (
    AccountModel,
    OutboxEventModel,
    RoleModel,
    TeamMemberModel,
    TeamModel,
    UserModel,
    UserRoleModel,
)

ADMIN_EMAIL = "phase3.admin@example.com"
ADMIN_PASSWORD = "AdminPass123!"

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


@pytest.fixture(autouse=True)
def stub_outbound_email(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never talk to real SMTP servers from integration tests."""

    monkeypatch.setattr(
        EmailService,
        "send_new_account_email",
        lambda self, to_email, name, password: None,
    )
    monkeypatch.setattr(
        EmailService,
        "send_forgot_password_email",
        lambda self, to_email, name, password: None,
    )


@pytest.fixture
def phase3_database(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[dict[str, Any]]:
    """Create an isolated PostgreSQL database, schema and config override."""
    base_url = make_url(str(settings.SQLALCHEMY_DATABASE_URI))
    database_name = f"phase3_test_{uuid.uuid4().hex[:12]}"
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

    database_url = base_url.set(database=database_name)
    sync_engine = create_engine(database_url)
    try:
        with sync_engine.begin() as connection:
            Base.metadata.create_all(connection)
            connection.execute(text("DROP TABLE IF EXISTS notifications CASCADE"))
            connection.execute(text(NOTIFICATIONS_TABLE_DDL))

        monkeypatch.setattr(settings, "POSTGRES_DEV_DB", database_name)
        if settings.ENVIRONMENT == "production":
            monkeypatch.setattr(settings, "POSTGRES_DB", database_name)

        yield {
            "database_name": database_name,
            "url": database_url,
            "engine": sync_engine,
        }
    finally:
        sync_engine.dispose()
        with admin_engine.connect() as connection:
            connection.execute(
                text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
            )
        admin_engine.dispose()


@pytest.fixture
def sync_session_factory(
    phase3_database: dict[str, Any],
) -> sessionmaker[Session]:
    return sessionmaker(bind=phase3_database["engine"], expire_on_commit=False)


@pytest.fixture
def seeded_admin(
    sync_session_factory: sessionmaker[Session],
) -> dict[str, int]:
    """Insert the initial admin user, role and password account."""
    with sync_session_factory() as session:
        user = UserModel(
            name="Phase3 Admin",
            email=ADMIN_EMAIL,
            phone_number="0900000001",
            timezone="Asia/Ho_Chi_Minh",
            status=UserStatus.ACTIVE,
            is_deleted=False,
        )
        session.add(user)
        session.flush()

        role = RoleModel(name="admin", description="Administrator")
        session.add(role)
        session.flush()

        session.add(UserRoleModel(user_id=user.id, role_id=role.id))
        session.add(
            AccountModel(
                user_id=user.id,
                hash_password=hash_password(ADMIN_PASSWORD),
                is_deleted=False,
            )
        )
        session.commit()
        return {"user_id": int(user.id), "role_id": int(role.id)}


@pytest.fixture
def client(
    phase3_database: dict[str, Any],
    seeded_admin: dict[str, int],
) -> Iterator[TestClient]:
    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def admin_tokens(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text
    data: dict[str, str] = response.json()["data"]
    return data


def run_outbox_relay(batch_size: int = 100) -> int:
    """Run one Worker outbox relay batch against the configured isolated DB."""
    from app.worker.main import build_container, build_registry
    from app.worker.outbox_relay import OutboxRelayRunner

    async def _run() -> int:
        container = await build_container()
        try:
            session_factory = await container.get(
                async_sessionmaker[AsyncSession]
            )
            runner = OutboxRelayRunner(
                container=container,
                registry=build_registry(),
                session_factory=session_factory,
                batch_size=batch_size,
            )
            return await runner.run_once(batch_size=batch_size)
        finally:
            await container.close()

    return asyncio.run(_run())


def drain_outbox(max_rounds: int = 10) -> int:
    """Process relay batches until no due pending event remains."""
    processed = 0
    for _ in range(max_rounds):
        count = run_outbox_relay()
        processed += count
        if count == 0:
            break
    return processed


__all__ = [
    "ADMIN_EMAIL",
    "ADMIN_PASSWORD",
    "NOTIFICATIONS_TABLE_DDL",
    "drain_outbox",
    "run_outbox_relay",
]
