"""Fixtures for the Phase 7 cutover integration suite on real PostgreSQL."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Session, sessionmaker

from app.auth.infrastructure.model import AccountModel
from app.billing.infrastructure.model import InvoiceItemModel, InvoiceModel
from app.bonus_point.infrastructure.model import BonusPointModel
from app.chatbot.infrastructure.models import ChatMessageModel, ChatSessionModel
from app.core.config import settings
from app.duty.infrastructure.model import CleaningDutyModel
from app.expense.infrastructure.model import ExpenseModel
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
from app.shared.domain.events import DomainEvent
from app.shared.infrastructure.email_service import EmailService
from app.shared.infrastructure.outbox_model import (
    OutboxEventModel,
    build_outbox_record,
)
from app.team.infrastructure.model import TeamMemberModel, TeamModel
from app.user.domain.entity import UserStatus
from app.user.infrastructure.model import UserModel
from app.user.infrastructure.monthly_stats_model import MonthlyUserStatsModel
from app.utils.password import hash_password
from app.violation.infrastructure.model import ViolationModel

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


@pytest.fixture(autouse=True)
def stub_outbound_email(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never talk to real SMTP servers from Phase 7 integration tests."""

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
def phase7_database(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[dict[str, Any]]:
    """Create an isolated PostgreSQL database, schema and config override."""
    base_url = make_url(str(settings.SQLALCHEMY_DATABASE_URI))
    database_name = f"phase7_test_{uuid.uuid4().hex[:12]}"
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
    phase7_database: dict[str, Any],
) -> sessionmaker[Session]:
    return sessionmaker(bind=phase7_database["engine"], expire_on_commit=False)


def seed_user(
    session_factory: sessionmaker[Session],
    *,
    name: str = "Phase7 User",
    email: str | None = None,
    discord_id: str | None = None,
) -> int:
    with session_factory() as session:
        user = UserModel(
            name=name,
            email=email or f"{uuid.uuid4().hex[:12]}@example.com",
            phone_number=None,
            timezone="Asia/Ho_Chi_Minh",
            status=UserStatus.ACTIVE,
            is_deleted=False,
            discord_id=discord_id,
        )
        session.add(user)
        session.commit()
        return int(user.id)


def seed_admin(
    session_factory: sessionmaker[Session],
    *,
    email: str = "phase7.admin@example.com",
    password: str = "AdminPass123!",
) -> dict[str, Any]:
    """Insert an active admin user, admin role and password account."""
    with session_factory() as session:
        user = UserModel(
            name="Phase7 Admin",
            email=email,
            phone_number=None,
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
                hash_password=hash_password(password),
                is_deleted=False,
            )
        )
        session.commit()
        return {
            "user_id": int(user.id),
            "role_id": int(role.id),
            "email": email,
            "password": password,
        }


def seed_role_permissions(
    session_factory: sessionmaker[Session],
    *,
    role_name: str,
    permission_names: tuple[str, ...],
) -> int:
    """Create a role and attach the requested ``resource:action`` permissions."""
    with session_factory() as session:
        role = session.scalars(
            select(RoleModel).where(RoleModel.name == role_name)
        ).first()
        if role is None:
            role = RoleModel(name=role_name, description=role_name)
            session.add(role)
            session.flush()
        for permission_name in permission_names:
            permission = session.scalars(
                select(PermissionModel).where(
                    PermissionModel.name == permission_name
                )
            ).first()
            if permission is None:
                resource, action = permission_name.split(":", 1)
                permission = PermissionModel(
                    name=permission_name,
                    description=permission_name,
                    resource=resource,
                    action=action,
                )
                session.add(permission)
                session.flush()
            link = session.scalars(
                select(RolePermissionModel).where(
                    RolePermissionModel.role_id == role.id,
                    RolePermissionModel.permission_id == permission.id,
                )
            ).first()
            if link is None:
                session.add(
                    RolePermissionModel(
                        role_id=role.id,
                        permission_id=permission.id,
                    )
                )
        session.commit()
        return int(role.id)


def seed_team(
    session_factory: sessionmaker[Session],
    *,
    name: str,
    member_ids: tuple[int, ...] = (),
) -> int:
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


def seed_homework(
    session_factory: sessionmaker[Session],
    *,
    title: str,
    assignee_id: int,
    deadline: datetime,
    slug: str | None = None,
) -> int:
    slug_value = slug or title.lower().replace(" ", "-")
    with session_factory() as session:
        homework = HomeworkModel(
            title=title,
            slug=slug_value,
            link=f"https://quiz.example/homeworks/{slug_value}",
            requires_coding=True,
            requires_game=False,
        )
        session.add(homework)
        session.flush()
        homework_id = int(homework.id)
        session.add(
            HomeworkAssigneeModel(
                homework_id=homework_id,
                user_id=assignee_id,
                deadline=deadline,
            )
        )
        session.commit()
        return homework_id


def seed_completed_activity(
    session_factory: sessionmaker[Session],
    *,
    user_id: int,
    meeting_id: int,
    check_in_at: datetime,
    check_out_at: datetime,
) -> None:
    with session_factory() as session:
        session.add(
            MeetingParticipantModel(
                meeting_id=meeting_id,
                user_id=user_id,
                role=ParticipantRole.TRAINEE.value,
                attendance_status="CHECKED_OUT",
                punctuality_status="ON_TIME",
                is_manual_override=False,
                check_in_at=check_in_at,
                check_out_at=check_out_at,
                has_excused_absence=False,
            )
        )
        session.commit()


def seed_violation_charge(
    session_factory: sessionmaker[Session],
    *,
    user_id: int,
    reason: str,
    occurred_at: datetime,
    source_type: str = "MANUAL",
) -> int:
    with session_factory() as session:
        model = ViolationModel(
            user_id=user_id,
            entry_type="CHARGE",
            weight_delta=1,
            reference_entry_id=None,
            source_type=source_type,
            source_id=None,
            reason=reason,
            date=occurred_at,
        )
        session.add(model)
        session.commit()
        return int(model.id)


def seed_bonus_award(
    session_factory: sessionmaker[Session],
    *,
    user_id: int,
    points: int,
    reason: str,
    occurred_at: datetime,
    activity_type: str = "CLUB_ACTIVITY",
) -> int:
    with session_factory() as session:
        model = BonusPointModel(
            user_id=user_id,
            points=points,
            reason=reason,
            date=occurred_at,
            type=activity_type,
            entry_type="AWARD",
            reference_entry_id=None,
            source_type="MANUAL",
            source_id=None,
        )
        session.add(model)
        session.commit()
        return int(model.id)


def seed_expense(
    session_factory: sessionmaker[Session],
    *,
    expense_date: date,
    amount: int,
    description: str,
    spender_id: int,
    fund_code: str = "DUT_AI",
    team_id: int | None = None,
    status: str = "UNPAID",
    payment_date: date | None = None,
    note: str | None = None,
) -> str:
    with session_factory() as session:
        model = ExpenseModel(
            id=str(uuid4()),
            expense_date=expense_date,
            amount=amount,
            description=description,
            spender_id=spender_id,
            fund_code=fund_code,
            team_id=team_id,
            status=status,
            payment_date=payment_date,
            note=note,
        )
        session.add(model)
        session.commit()
        return str(model.id)


def seed_notification(
    session_factory: sessionmaker[Session],
    *,
    user_id: int,
    title: str,
    content: str,
    category: str = "SYSTEM",
    level: str = "INFO",
    is_read: bool = False,
    action_url: str | None = None,
    task_type: str | None = None,
    task_id: int | None = None,
    reminder_stage: str | None = None,
    created_at: datetime | None = None,
) -> int:
    with session_factory() as session:
        model = NotificationModel(
            user_id=user_id,
            title=title,
            content=content,
            category=category,
            level=level,
            action_url=action_url,
            is_read=is_read,
            task_type=task_type,
            task_id=task_id,
            reminder_stage=reminder_stage,
            created_at=created_at or datetime.now(UTC),
        )
        session.add(model)
        session.commit()
        return int(model.id)


def seed_outbox_event(
    session_factory: sessionmaker[Session],
    event: DomainEvent,
    *,
    aggregate_type: str,
    aggregate_id: str,
) -> None:
    record = build_outbox_record(
        event,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
    )
    with session_factory() as session:
        session.add(OutboxEventModel.from_record(record))
        session.commit()


def run_outbox_relay(batch_size: int = 100) -> int:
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
    processed = 0
    for _ in range(max_rounds):
        count = run_outbox_relay()
        processed += count
        if count == 0:
            break
    return processed


__all__ = [
    "drain_outbox",
    "run_outbox_relay",
    "seed_admin",
    "seed_bonus_award",
    "seed_completed_activity",
    "seed_expense",
    "seed_homework",
    "seed_meeting",
    "seed_notification",
    "seed_outbox_event",
    "seed_role_permissions",
    "seed_team",
    "seed_user",
    "seed_violation_charge",
]
