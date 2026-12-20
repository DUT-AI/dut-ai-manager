"""Shared fixtures for PostgreSQL integration tests.

A single throw-away PostgreSQL database is created once per pytest session on
the same server as ``settings.SQLALCHEMY_DATABASE_URI`` (never the configured
live database), with the full ORM schema registered on ``Base.metadata``. Each
test gets full data isolation via ``TRUNCATE ... RESTART IDENTITY CASCADE`` on
teardown, avoiding repeated ``CREATE DATABASE`` / ``create_all`` overhead.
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
from sqlalchemy.orm import Session, sessionmaker

from app.auth.infrastructure.model import AccountModel
from app.billing.infrastructure.model import InvoiceItemModel, InvoiceModel
from app.bonus_point.infrastructure.model import BonusPointModel
from app.chatbot.infrastructure.models import ChatMessageModel, ChatSessionModel
from app.core.config import settings
from app.core.permissions import get_permission_catalog
from app.duty.infrastructure.model import CleaningDutyModel
from app.expense.infrastructure.model import ExpenseModel
from app.homework.infrastructure.model import (
    HomeworkAssigneeModel,
    HomeworkExerciseModel,
    HomeworkModel,
    HomeworkSubmissionModel,
)
from app.meeting.infrastructure.model import (
    MeetingEvaluationModel,
    MeetingModel,
    MeetingOverallEvaluationModel,
    MeetingParticipantModel,
)
from app.permission_request.infrastructure.model import PermissionRequestModel
from app.rbac.infrastructure.model import (
    PermissionModel,
    RoleApiKeyModel,
    RoleModel,
    RolePermissionModel,
    UserRoleModel,
)
from app.reminder.infrastructure.model import (
    NotificationModel,
    PushSubscriptionModel,
)
from app.shared.infrastructure.base_model import Base
from app.shared.infrastructure.email_service import EmailService
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.team.infrastructure.model import TeamMemberModel, TeamModel
from app.user.domain.entity import UserStatus
from app.user.infrastructure.model import UserModel
from app.user.infrastructure.monthly_stats_model import MonthlyUserStatsModel
from app.utils.password import hash_password
from app.violation.infrastructure.model import ViolationModel
from tests.integration.helpers import ADMIN_EMAIL, ADMIN_PASSWORD

# Importing all ORM models registers their tables on ``Base.metadata``.
_ = (
    AccountModel,
    BonusPointModel,
    ChatMessageModel,
    ChatSessionModel,
    CleaningDutyModel,
    ExpenseModel,
    HomeworkAssigneeModel,
    HomeworkExerciseModel,
    HomeworkModel,
    HomeworkSubmissionModel,
    InvoiceItemModel,
    InvoiceModel,
    MeetingEvaluationModel,
    MeetingModel,
    MeetingOverallEvaluationModel,
    MeetingParticipantModel,
    MonthlyUserStatsModel,
    NotificationModel,
    OutboxEventModel,
    PermissionModel,
    PermissionRequestModel,
    PushSubscriptionModel,
    RoleApiKeyModel,
    RoleModel,
    RolePermissionModel,
    TeamMemberModel,
    TeamModel,
    UserModel,
    UserRoleModel,
    ViolationModel,
)


def _admin_engine(base_url: URL) -> Engine:
    return create_engine(
        base_url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 10},
    )


def _truncate_all_public_tables(engine: Engine) -> None:
    """Truncate every table in the ``public`` schema and reset sequences."""
    with engine.begin() as connection:
        rows = connection.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        ).fetchall()
        table_names = [row[0] for row in rows]
        if not table_names:
            return
        quoted = ", ".join(f'"{name}"' for name in table_names)
        connection.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))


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


@pytest.fixture(scope="session")
def _session_isolated_database() -> Iterator[dict[str, Any]]:
    """Create one throw-away PostgreSQL database and ORM schema per test session."""
    base_url = make_url(str(settings.SQLALCHEMY_DATABASE_URI))
    database_name = f"integration_test_{uuid.uuid4().hex[:12]}"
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
def isolated_database(
    _session_isolated_database: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[dict[str, Any]]:
    """Point settings to the session DB and truncate all tables after each test."""
    database_name = _session_isolated_database["database_name"]
    monkeypatch.setattr(settings, "POSTGRES_DEV_DB", database_name)
    if settings.ENVIRONMENT == "production":
        monkeypatch.setattr(settings, "POSTGRES_DB", database_name)

    try:
        yield _session_isolated_database
    finally:
        _truncate_all_public_tables(_session_isolated_database["engine"])


@pytest.fixture
def sync_session_factory(
    isolated_database: dict[str, Any],
) -> sessionmaker[Session]:
    """Return a sync SQLAlchemy sessionmaker bound to the isolated database."""
    return sessionmaker(bind=isolated_database["engine"], expire_on_commit=False)


@pytest_asyncio.fixture
async def async_engine(
    isolated_database: dict[str, Any],
) -> AsyncIterator[AsyncEngine]:
    """Return an async SQLAlchemy engine bound to the isolated database."""
    engine = create_async_engine(isolated_database["url"])
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def async_session_factory(
    async_engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    """Return an async SQLAlchemy sessionmaker bound to the isolated database."""
    return async_sessionmaker(async_engine, expire_on_commit=False)


@pytest.fixture
def seeded_admin(
    sync_session_factory: sessionmaker[Session],
) -> dict[str, int]:
    """Insert the initial admin user, permission catalog, admin role, and password account."""
    with sync_session_factory() as session:
        user = UserModel(
            name="Integration Admin",
            email=ADMIN_EMAIL,
            phone_number="0900000001",
            timezone="Asia/Ho_Chi_Minh",
            status=UserStatus.ACTIVE,
            is_deleted=False,
        )
        session.add(user)
        session.flush()

        for spec in get_permission_catalog():
            session.add(
                PermissionModel(
                    name=spec.code,
                    description=spec.description,
                    resource=spec.resource,
                    action=spec.action,
                )
            )

        role = RoleModel(
            name="admin",
            description="Administrator",
            is_system=True,
            is_superuser=True,
        )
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
    isolated_database: dict[str, Any],
    seeded_admin: dict[str, int],
) -> Iterator[Any]:
    """FastAPI TestClient backed by the isolated database with a seeded admin."""
    from starlette.testclient import TestClient

    from app.main import create_app

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def admin_tokens(client: Any) -> dict[str, str]:
    """Authenticate as the seeded admin and return the token payload."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text
    data: dict[str, str] = response.json()["data"]
    return data
