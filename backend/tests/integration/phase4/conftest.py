"""Fixtures for the Phase 4 core-resource integration suite.

Every test runs against a throw-away PostgreSQL database created on the same
server as ``settings.SQLALCHEMY_DATABASE_URI`` (never the configured live
database), mirroring the Phase 1/2/3 isolation strategy.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Session, sessionmaker

from app.auth.infrastructure.model import AccountModel
from app.core.config import settings
from app.duty.infrastructure.model import CleaningDutyModel
from app.homework.infrastructure.model import (
    HomeworkAssigneeModel,
    HomeworkExerciseModel,
    HomeworkModel,
    HomeworkSubmissionModel,
)
from app.meeting.domain.value_objects import ParticipantRole
from app.meeting.infrastructure.model import (
    MeetingEvaluationModel,
    MeetingModel,
    MeetingOverallEvaluationModel,
    MeetingParticipantModel,
)
from app.rbac.infrastructure.model import RoleModel, UserRoleModel
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.team.infrastructure.model import TeamMemberModel, TeamModel
from app.user.domain.entity import UserStatus
from app.user.infrastructure.model import UserModel

# Importing the model modules registers their tables on ``Base.metadata``.
_ = (
    AccountModel,
    CleaningDutyModel,
    HomeworkAssigneeModel,
    HomeworkExerciseModel,
    HomeworkModel,
    HomeworkSubmissionModel,
    MeetingEvaluationModel,
    MeetingModel,
    MeetingOverallEvaluationModel,
    MeetingParticipantModel,
    OutboxEventModel,
    RoleModel,
    TeamMemberModel,
    TeamModel,
    UserModel,
    UserRoleModel,
)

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
def phase4_database(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[dict[str, Any]]:
    """Create an isolated PostgreSQL database, schema and config override."""
    base_url = make_url(str(settings.SQLALCHEMY_DATABASE_URI))
    database_name = f"phase4_test_{uuid.uuid4().hex[:12]}"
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
            from app.shared.infrastructure.base_model import Base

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
    phase4_database: dict[str, Any],
) -> sessionmaker[Session]:
    return sessionmaker(bind=phase4_database["engine"], expire_on_commit=False)


def seed_user(
    session_factory: sessionmaker[Session],
    *,
    name: str = "Phase4 User",
    email: str | None = None,
    card_code: str | None = None,
) -> int:
    """Insert one active user and return its id."""
    with session_factory() as session:
        user = UserModel(
            name=name,
            email=email or f"{uuid.uuid4().hex[:12]}@example.com",
            phone_number=None,
            timezone="Asia/Ho_Chi_Minh",
            status=UserStatus.ACTIVE,
            is_deleted=False,
            check_in_card_code=card_code,
        )
        session.add(user)
        session.commit()
        return int(user.id)


def seed_team(
    session_factory: sessionmaker[Session],
    *,
    name: str,
    member_ids: tuple[int, ...] = (),
) -> int:
    """Insert a team with its members and return its id."""
    with session_factory() as session:
        team = TeamModel(team_name=name)
        session.add(team)
        session.flush()
        for user_id in member_ids:
            session.add(TeamMemberModel(team_id=team.id, user_id=user_id))
        session.commit()
        return int(team.id)


def seed_meeting(
    session_factory: sessionmaker[Session],
    *,
    title: str,
    start_time: datetime,
    end_time: datetime,
    participants: tuple[tuple[int, ParticipantRole], ...] = (),
    require_check_in: bool = True,
    enable_evaluation: bool = False,
) -> int:
    """Insert a meeting plus its initial participant roster."""
    with session_factory() as session:
        meeting = MeetingModel(
            title=title,
            content=None,
            start_time=start_time,
            end_time=end_time,
            require_check_in=require_check_in,
            enable_evaluation=enable_evaluation,
            evaluation_deadline=None,
            version=1,
        )
        session.add(meeting)
        session.flush()
        for user_id, role in participants:
            session.add(
                MeetingParticipantModel(
                    meeting_id=meeting.id,
                    user_id=user_id,
                    role=role.value,
                    attendance_status="NOT_CHECKED_IN",
                    punctuality_status="PENDING",
                    is_manual_override=False,
                    has_excused_absence=False,
                )
            )
        session.commit()
        return int(meeting.id)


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


def drain_outbox(max_rounds: int = 20) -> int:
    """Process relay batches until no due pending event remains."""
    processed = 0
    for _ in range(max_rounds):
        count = run_outbox_relay()
        processed += count
        if count == 0:
            break
    return processed


__all__ = [
    "NOTIFICATIONS_TABLE_DDL",
    "drain_outbox",
    "run_outbox_relay",
    "seed_meeting",
    "seed_team",
    "seed_user",
]
