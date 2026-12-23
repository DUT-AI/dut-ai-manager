"""US2: Violation immutable ledger, Worker Outbox consumers and monthly stats."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from worker_app.container import build_container

from app.core.principal import AuthPrincipal, PrincipalType
from app.duty.contracts import DutyOverdueDetectedEvent
from app.homework.contracts import HomeworkOverdueDetectedEvent
from app.meeting.contracts import (
    MeetingEvaluationOverdueDetectedEvent,
    ParticipantUnexcusedAbsenceDetectedEvent,
    ParticipantUnexcusedLateDetectedEvent,
)
from app.permission_request.application.commands import (
    SubmitPermissionRequestCommandHandler,
)
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.permission_request.schemas import PermissionRequestSubmitRequest
from app.shared.domain.exceptions import DomainError, ResourceConflictError
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.user.infrastructure.monthly_stats_model import MonthlyUserStatsModel
from app.violation.application.commands import (
    BulkWaiveViolationsCommandHandler,
    CreateViolationChargeCommandHandler,
    WaiveViolationCommandHandler,
)
from app.violation.application.dtos import (
    BulkWaiveRequest,
    ViolationChargeCreate,
    ViolationWaiveRequest,
)
from app.violation.contracts import ViolationQueryPort
from app.violation.domain.constants import (
    ViolationEntryType,
    ViolationSourceType,
)
from app.violation.infrastructure.model import ViolationModel
from tests.integration.helpers import (
    drain_outbox,
    seed_homework,
    seed_outbox_event,
    seed_user,
)


def _admin_actor(admin_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=admin_id,
        actor_type=PrincipalType.USER,
        name="Phase5 Violation Admin",
        role_names=["admin"],
        is_superuser=True,
    )


def _user_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"User {user_id}",
    )


def _monthly_stats(session_factory, user_id: int) -> MonthlyUserStatsModel | None:
    with session_factory() as session:
        return session.scalars(
            select(MonthlyUserStatsModel).where(
                MonthlyUserStatsModel.user_id == user_id
            )
        ).first()


def test_worker_homework_overdue_is_idempotent_and_updates_monthly_stats(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Overdue Assignee")
    now = datetime.now(UTC)
    homework_id = seed_homework(
        sync_session_factory,
        title="Overdue Homework",
        assignee_id=user_id,
        deadline=now,
    )
    event = HomeworkOverdueDetectedEvent(
        homework_id=homework_id,
        title="Overdue Homework",
        user_id=user_id,
        deadline_at=now,
    )
    seed_outbox_event(
        sync_session_factory,
        event,
        aggregate_type="homework",
        aggregate_id=str(homework_id),
    )
    seed_outbox_event(
        sync_session_factory,
        event,
        aggregate_type="homework",
        aggregate_id=str(homework_id),
    )

    processed = drain_outbox()
    assert processed >= 2

    with sync_session_factory() as session:
        charges = session.scalars(
            select(ViolationModel).where(
                ViolationModel.user_id == user_id,
                ViolationModel.entry_type == ViolationEntryType.CHARGE.value,
            )
        ).all()
        assert len(charges) == 1
        charge = charges[0]
        assert charge.weight_delta == 1
        assert charge.reference_entry_id is None
        assert charge.source_type == ViolationSourceType.HOMEWORK_OVERDUE.value
        assert charge.source_id == f"homework:{homework_id}:user:{user_id}"
        charged_events = int(
            session.scalar(
                select(func.count())
                .select_from(OutboxEventModel)
                .where(OutboxEventModel.event_type == "violation.charged.v1")
            )
            or 0
        )
        assert charged_events == 1

    stats = _monthly_stats(sync_session_factory, user_id)
    assert stats is not None
    assert stats.violation_count == 1

    async def _balance():
        container = await build_container()
        try:
            async with container() as scope:
                query = await scope.get(ViolationQueryPort)
                return await query.get_user_balance(
                    _admin_actor(999), user_id
                )
        finally:
            await container.close()

    balance = asyncio.run(_balance())
    assert balance.active_violation_count == 1
    assert balance.total_charges == 1
    assert balance.total_waivers == 0


def test_worker_consumes_all_five_violation_source_events(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Five Sources User")
    now = datetime.now(UTC)
    events = (
        (
            ParticipantUnexcusedAbsenceDetectedEvent(
                meeting_id=101,
                user_id=user_id,
                occurred_at=now,
            ),
            "meeting",
            "101",
        ),
        (
            ParticipantUnexcusedLateDetectedEvent(
                meeting_id=102,
                user_id=user_id,
                occurred_at=now,
                late_minutes=10,
            ),
            "meeting",
            "102",
        ),
        (
            MeetingEvaluationOverdueDetectedEvent(
                meeting_id=103,
                user_id=user_id,
                role="TRAINEE",
                deadline_at=now,
            ),
            "meeting",
            "103",
        ),
        (
            HomeworkOverdueDetectedEvent(
                homework_id=104,
                title="Five Sources Homework",
                user_id=user_id,
                deadline_at=now,
            ),
            "homework",
            "104",
        ),
        (
            DutyOverdueDetectedEvent(
                duty_id=105,
                user_ids=(user_id,),
                occurred_at=now,
                reason="Không hoàn thành trực nhật phòng Lab",
            ),
            "duty",
            "105",
        ),
    )
    for event, aggregate_type, aggregate_id in events:
        seed_outbox_event(
            sync_session_factory,
            event,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
        )

    drain_outbox()

    with sync_session_factory() as session:
        charges = session.scalars(
            select(ViolationModel).where(
                ViolationModel.user_id == user_id,
                ViolationModel.entry_type == ViolationEntryType.CHARGE.value,
            )
        ).all()
        assert len(charges) == 5
        source_types = {charge.source_type for charge in charges}
        assert source_types == {
            ViolationSourceType.MEETING_ABSENCE.value,
            ViolationSourceType.MEETING_LATE.value,
            ViolationSourceType.MEETING_EVAL_OVERDUE.value,
            ViolationSourceType.HOMEWORK_OVERDUE.value,
            ViolationSourceType.DUTY_OVERDUE.value,
        }
        assert all(charge.weight_delta == 1 for charge in charges)

    stats = _monthly_stats(sync_session_factory, user_id)
    assert stats is not None
    assert stats.violation_count == 5


def test_waive_creates_counter_entry_and_rejects_duplicate(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Waived User")
    admin_id = seed_user(sync_session_factory, name="Waive Admin")
    now = datetime.now(UTC)

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                create = await scope.get(CreateViolationChargeCommandHandler)
                charges = await create.execute(
                    ViolationChargeCreate(
                        user_ids=[user_id],
                        reason="Vi phạm thủ công",
                        occurred_at=now,
                    ),
                    _admin_actor(admin_id),
                )
            async with container() as scope:
                waive = await scope.get(WaiveViolationCommandHandler)
                waiver = await waive.execute(
                    charges[0].id,
                    ViolationWaiveRequest(reason="Gỡ phạt vi phạm thủ công"),
                    _admin_actor(admin_id),
                )
                conflict: DomainError | None = None
                try:
                    await waive.execute(
                        charges[0].id,
                        ViolationWaiveRequest(reason="Gỡ phạt lần thứ hai"),
                        _admin_actor(admin_id),
                    )
                except DomainError as exc:
                    conflict = exc
            async with container() as scope:
                query = await scope.get(ViolationQueryPort)
                balance = await query.get_user_balance(
                    _admin_actor(admin_id), user_id
                )
            return charges, waiver, conflict, balance
        finally:
            await container.close()

    charges, waiver, conflict, balance = asyncio.run(_run())

    assert len(charges) == 1
    assert charges[0].entry_type == ViolationEntryType.CHARGE.value
    assert waiver.entry_type == ViolationEntryType.WAIVER.value
    assert waiver.weight_delta == -1
    assert waiver.reference_entry_id == charges[0].id
    assert isinstance(conflict, ResourceConflictError)
    assert balance.active_violation_count == 0
    assert balance.total_charges == 1
    assert balance.total_waivers == 1

    with sync_session_factory() as session:
        original = session.get(ViolationModel, charges[0].id)
        assert original is not None
        assert original.entry_type == ViolationEntryType.CHARGE.value
        assert original.weight_delta == 1

    stats = _monthly_stats(sync_session_factory, user_id)
    assert stats is not None
    assert stats.violation_count == 0


def test_bulk_waive_waives_multiple_charges_atomically(
    isolated_database, sync_session_factory
) -> None:
    first_user = seed_user(sync_session_factory, name="Bulk Waive One")
    second_user = seed_user(sync_session_factory, name="Bulk Waive Two")
    admin_id = seed_user(sync_session_factory, name="Bulk Waive Admin")
    now = datetime.now(UTC)

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                create = await scope.get(CreateViolationChargeCommandHandler)
                charges = await create.execute(
                    ViolationChargeCreate(
                        user_ids=[first_user, second_user],
                        reason="Vi phạm hàng loạt",
                        occurred_at=now,
                    ),
                    _admin_actor(admin_id),
                )
            async with container() as scope:
                bulk_waive = await scope.get(
                    BulkWaiveViolationsCommandHandler
                )
                waivers = await bulk_waive.execute(
                    BulkWaiveRequest(
                        entry_ids=[charge.id for charge in charges],
                        reason="Gỡ phạt hàng loạt",
                    ),
                    _admin_actor(admin_id),
                )
            async with container() as scope:
                query = await scope.get(ViolationQueryPort)
                first_balance = await query.get_user_balance(
                    _admin_actor(admin_id), first_user
                )
                second_balance = await query.get_user_balance(
                    _admin_actor(admin_id), second_user
                )
            return charges, waivers, first_balance, second_balance
        finally:
            await container.close()

    charges, waivers, first_balance, second_balance = asyncio.run(_run())

    assert len(charges) == 2
    assert len(waivers) == 2
    assert all(waiver.weight_delta == -1 for waiver in waivers)
    assert first_balance.active_violation_count == 0
    assert second_balance.active_violation_count == 0

    first_stats = _monthly_stats(sync_session_factory, first_user)
    second_stats = _monthly_stats(sync_session_factory, second_user)
    assert first_stats is not None and first_stats.violation_count == 0
    assert second_stats is not None and second_stats.violation_count == 0


def test_approved_postpone_skips_overdue_violation(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Postpone Exempt User")
    now = datetime.now(UTC)
    base_deadline = now + timedelta(days=2)
    extended_deadline = base_deadline + timedelta(days=1)
    homework_id = seed_homework(
        sync_session_factory,
        title="Exempt Homework",
        assignee_id=user_id,
        deadline=base_deadline,
    )

    async def _submit():
        container = await build_container()
        try:
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                return await submit.execute(
                    PermissionRequestSubmitRequest(
                        category=PermissionCategory.POSTPONE,
                        note="Xin hoãn bài tập để tránh quá hạn",
                        homework_id=homework_id,
                        start_time=extended_deadline,
                    ),
                    _user_actor(user_id),
                )
        finally:
            await container.close()

    detail = asyncio.run(_submit())
    assert detail.status == PermissionStatus.APPROVED

    seed_outbox_event(
        sync_session_factory,
        HomeworkOverdueDetectedEvent(
            homework_id=homework_id,
            title="Exempt Homework",
            user_id=user_id,
            deadline_at=now,
        ),
        aggregate_type="homework",
        aggregate_id=str(homework_id),
    )
    drain_outbox()

    with sync_session_factory() as session:
        charges = session.scalars(
            select(ViolationModel).where(
                ViolationModel.user_id == user_id,
                ViolationModel.entry_type == ViolationEntryType.CHARGE.value,
            )
        ).all()
        assert len(charges) == 0

    stats = _monthly_stats(sync_session_factory, user_id)
    assert stats is None or stats.violation_count == 0


__all__ = [
    "test_worker_homework_overdue_is_idempotent_and_updates_monthly_stats",
    "test_worker_consumes_all_five_violation_source_events",
    "test_waive_creates_counter_entry_and_rejects_duplicate",
    "test_bulk_waive_waives_multiple_charges_atomically",
    "test_approved_postpone_skips_overdue_violation",
]
