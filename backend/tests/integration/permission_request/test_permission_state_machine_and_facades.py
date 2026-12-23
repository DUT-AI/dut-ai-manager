"""US1: PermissionRequest state machine and Phase-4 facade synchronization."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from worker_app.container import build_container

from app.core.config import settings
from app.core.principal import AuthPrincipal, PrincipalType
from app.homework.contracts import HomeworkQueryPort
from app.meeting.contracts import MeetingQueryPort
from app.meeting.domain.value_objects import ParticipantRole
from app.permission_request.application.commands import (
    ApprovePermissionRequestCommandHandler,
    CancelPermissionRequestCommandHandler,
    RejectPermissionRequestCommandHandler,
    SubmitPermissionRequestCommandHandler,
)
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.permission_request.infrastructure.model import PermissionRequestModel
from app.permission_request.schemas import (
    PermissionRequestApproveRequest,
    PermissionRequestCancelRequest,
    PermissionRequestRejectRequest,
    PermissionRequestSubmitRequest,
)
from app.shared.domain.exceptions import (
    CapacityExceededError,
    DomainError,
    InvalidStateTransitionError,
)
from app.shared.infrastructure.outbox_model import OutboxEventModel
from tests.integration.helpers import (
    seed_homework,
    seed_meeting,
    seed_user,
)


def _admin_actor(admin_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=admin_id,
        actor_type=PrincipalType.USER,
        name="Phase5 Admin",
        role_names=["admin"],
        is_superuser=True,
    )


def _user_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"User {user_id}",
    )


def _count_requests(session_factory, user_id: int) -> int:
    with session_factory() as session:
        return int(
            session.scalar(
                select(func.count())
                .select_from(PermissionRequestModel)
                .where(PermissionRequestModel.created_by == user_id)
            )
            or 0
        )


def _count_outbox_events(session_factory, event_type: str) -> int:
    with session_factory() as session:
        return int(
            session.scalar(
                select(func.count())
                .select_from(OutboxEventModel)
                .where(OutboxEventModel.event_type == event_type)
            )
            or 0
        )


def test_join_meeting_auto_approves_and_enrolls(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "MAX_SEATS", 2)
    applicant = seed_user(sync_session_factory, name="Join Applicant")
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Join Meeting",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                detail = await submit.execute(
                    PermissionRequestSubmitRequest(
                        category=PermissionCategory.JOIN_MEETING,
                        note="Xin tham gia buổi sinh hoạt",
                        meeting_id=meeting_id,
                    ),
                    _user_actor(applicant),
                )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                enrollment = await query.get_participant_enrollment(
                    meeting_id, applicant
                )
            return detail, enrollment
        finally:
            await container.close()

    detail, enrollment = asyncio.run(_run())

    assert detail.status == PermissionStatus.APPROVED
    assert detail.category == PermissionCategory.JOIN_MEETING
    assert enrollment is not None
    assert enrollment.user_id == applicant
    assert _count_requests(sync_session_factory, applicant) == 1
    assert _count_outbox_events(
        sync_session_factory, "permission_request.approved.v1"
    ) >= 1


def test_join_meeting_full_capacity_rolls_back(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "MAX_SEATS", 1)
    filler = seed_user(sync_session_factory, name="Seat Filler")
    applicant = seed_user(sync_session_factory, name="Capacity Applicant")
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Full Meeting",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=((filler, ParticipantRole.TRAINEE),),
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                error: DomainError | None = None
                try:
                    await submit.execute(
                        PermissionRequestSubmitRequest(
                            category=PermissionCategory.JOIN_MEETING,
                            note="Xin tham gia buổi đã hết chỗ",
                            meeting_id=meeting_id,
                        ),
                        _user_actor(applicant),
                    )
                except DomainError as exc:
                    error = exc
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                enrollment = await query.get_participant_enrollment(
                    meeting_id, applicant
                )
            return error, enrollment
        finally:
            await container.close()

    error, enrollment = asyncio.run(_run())

    assert isinstance(error, CapacityExceededError)
    assert enrollment is None
    assert _count_requests(sync_session_factory, applicant) == 0


def test_change_meeting_transfers_and_cancel_reverts(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Transfer Trainee")
    now = datetime.now(UTC)
    source_id = seed_meeting(
        sync_session_factory,
        title="Source Meeting",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=((user_id, ParticipantRole.TRAINEE),),
    )
    target_id = seed_meeting(
        sync_session_factory,
        title="Target Meeting",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                detail = await submit.execute(
                    PermissionRequestSubmitRequest(
                        category=PermissionCategory.CHANGE_MEETING,
                        note="Xin đổi buổi sinh hoạt",
                        meeting_id=target_id,
                        old_meeting_id=source_id,
                    ),
                    _user_actor(user_id),
                )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                source_before = await query.get_participant_enrollment(
                    source_id, user_id
                )
                target_before = await query.get_participant_enrollment(
                    target_id, user_id
                )
            async with container() as scope:
                cancel = await scope.get(CancelPermissionRequestCommandHandler)
                cancelled = await cancel.execute(
                    detail.id,
                    PermissionRequestCancelRequest(
                        cancel_reason="Hủy đơn đổi buổi sinh hoạt"
                    ),
                    _user_actor(user_id),
                )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                source_after = await query.get_participant_enrollment(
                    source_id, user_id
                )
                target_after = await query.get_participant_enrollment(
                    target_id, user_id
                )
            return detail, source_before, target_before, cancelled, source_after, target_after
        finally:
            await container.close()

    (
        detail,
        source_before,
        target_before,
        cancelled,
        source_after,
        target_after,
    ) = asyncio.run(_run())

    assert detail.status == PermissionStatus.APPROVED
    assert source_before is None
    assert target_before is not None
    assert cancelled.status == PermissionStatus.CANCELLED
    assert source_after is not None
    assert target_after is None
    assert _count_outbox_events(
        sync_session_factory, "permission_request.cancelled.v1"
    ) >= 1


def test_postpone_extends_and_cancel_restores_deadline(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Postpone Assignee")
    now = datetime.now(UTC)
    base_deadline = now + timedelta(days=2)
    extended_deadline = base_deadline + timedelta(days=1)
    homework_id = seed_homework(
        sync_session_factory,
        title="Postpone Homework",
        assignee_id=user_id,
        deadline=base_deadline,
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                detail = await submit.execute(
                    PermissionRequestSubmitRequest(
                        category=PermissionCategory.POSTPONE,
                        note="Xin hoãn nộp bài tập",
                        homework_id=homework_id,
                        start_time=extended_deadline,
                    ),
                    _user_actor(user_id),
                )
            async with container() as scope:
                query = await scope.get(HomeworkQueryPort)
                extended_summary = await query.get_homework_for_user(
                    homework_id, user_id
                )
            async with container() as scope:
                cancel = await scope.get(CancelPermissionRequestCommandHandler)
                cancelled = await cancel.execute(
                    detail.id,
                    PermissionRequestCancelRequest(
                        cancel_reason="Hủy đơn hoãn bài tập"
                    ),
                    _user_actor(user_id),
                )
            async with container() as scope:
                query = await scope.get(HomeworkQueryPort)
                restored_summary = await query.get_homework_for_user(
                    homework_id, user_id
                )
            return detail, extended_summary, cancelled, restored_summary
        finally:
            await container.close()

    detail, extended_summary, cancelled, restored_summary = asyncio.run(_run())

    assert detail.status == PermissionStatus.APPROVED
    assert extended_summary is not None
    assert extended_summary.assignee_deadline == extended_deadline
    assert cancelled.status == PermissionStatus.CANCELLED
    assert restored_summary is not None
    assert restored_summary.assignee_deadline == base_deadline


def test_other_manual_approval_rejection_and_invalid_transitions(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Other Requester")
    admin_id = seed_user(sync_session_factory, name="Other Admin")

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                approve = await scope.get(
                    ApprovePermissionRequestCommandHandler
                )
                reject = await scope.get(RejectPermissionRequestCommandHandler)
                cancel = await scope.get(CancelPermissionRequestCommandHandler)
                actor = _user_actor(user_id)
                admin = _admin_actor(admin_id)

                first = await submit.execute(
                    PermissionRequestSubmitRequest(
                        category=PermissionCategory.OTHER,
                        note="Đơn loại khác cần duyệt thủ công",
                    ),
                    actor,
                )
                second = await submit.execute(
                    PermissionRequestSubmitRequest(
                        category=PermissionCategory.OTHER,
                        note="Đơn loại khác thứ hai",
                    ),
                    actor,
                )

                approved = await approve.execute(
                    first.id,
                    PermissionRequestApproveRequest(decision_note="Đồng ý"),
                    admin,
                )
                invalid_reject: DomainError | None = None
                try:
                    await reject.execute(
                        first.id,
                        PermissionRequestRejectRequest(
                            decision_note="Không thể từ chối đơn đã duyệt"
                        ),
                        admin,
                    )
                except DomainError as exc:
                    invalid_reject = exc

                rejected = await reject.execute(
                    second.id,
                    PermissionRequestRejectRequest(
                        decision_note="Không đáp ứng quy định"
                    ),
                    admin,
                )
                invalid_cancel: DomainError | None = None
                try:
                    await cancel.execute(
                        second.id,
                        PermissionRequestCancelRequest(
                            cancel_reason="Không thể hủy đơn đã bị từ chối"
                        ),
                        actor,
                    )
                except DomainError as exc:
                    invalid_cancel = exc
                return (
                    first,
                    second,
                    approved,
                    rejected,
                    invalid_reject,
                    invalid_cancel,
                )
        finally:
            await container.close()

    first, second, approved, rejected, invalid_reject, invalid_cancel = (
        asyncio.run(_run())
    )

    assert first.status == PermissionStatus.SUBMITTED
    assert second.status == PermissionStatus.SUBMITTED
    assert approved.status == PermissionStatus.APPROVED
    assert rejected.status == PermissionStatus.REJECTED
    assert isinstance(invalid_reject, InvalidStateTransitionError)
    assert isinstance(invalid_cancel, InvalidStateTransitionError)
    assert _count_outbox_events(
        sync_session_factory, "permission_request.submitted.v1"
    ) >= 2
    assert _count_outbox_events(
        sync_session_factory, "permission_request.rejected.v1"
    ) >= 1


def test_absence_and_late_sync_and_cancel_revert(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Absence Late Trainee")
    now = datetime.now(UTC)
    meeting_start = now + timedelta(days=1)
    meeting_end = meeting_start + timedelta(hours=2)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Absence Late Meeting",
        start_time=meeting_start,
        end_time=meeting_end,
        participants=((user_id, ParticipantRole.TRAINEE),),
    )
    arrival_time = meeting_start + timedelta(minutes=30)

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                actor = _user_actor(user_id)

                absence = await submit.execute(
                    PermissionRequestSubmitRequest(
                        category=PermissionCategory.ABSENCE,
                        note="Xin vắng buổi sinh hoạt",
                        meeting_id=meeting_id,
                    ),
                    actor,
                )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                after_absence = await query.get_participant_enrollment(
                    meeting_id, user_id
                )
            async with container() as scope:
                cancel = await scope.get(CancelPermissionRequestCommandHandler)
                cancelled_absence = await cancel.execute(
                    absence.id,
                    PermissionRequestCancelRequest(
                        cancel_reason="Hủy đơn xin vắng"
                    ),
                    _user_actor(user_id),
                )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                after_absence_cancel = await query.get_participant_enrollment(
                    meeting_id, user_id
                )
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                late = await submit.execute(
                    PermissionRequestSubmitRequest(
                        category=PermissionCategory.LATE,
                        note="Xin đi trễ buổi sinh hoạt",
                        meeting_id=meeting_id,
                        start_time=arrival_time,
                    ),
                    _user_actor(user_id),
                )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                after_late = await query.get_participant_enrollment(
                    meeting_id, user_id
                )
            async with container() as scope:
                cancel = await scope.get(CancelPermissionRequestCommandHandler)
                cancelled_late = await cancel.execute(
                    late.id,
                    PermissionRequestCancelRequest(
                        cancel_reason="Hủy đơn xin đi trễ"
                    ),
                    _user_actor(user_id),
                )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                after_late_cancel = await query.get_participant_enrollment(
                    meeting_id, user_id
                )
            return (
                absence,
                after_absence,
                cancelled_absence,
                after_absence_cancel,
                late,
                after_late,
                cancelled_late,
                after_late_cancel,
            )
        finally:
            await container.close()

    (
        absence,
        after_absence,
        cancelled_absence,
        after_absence_cancel,
        late,
        after_late,
        cancelled_late,
        after_late_cancel,
    ) = asyncio.run(_run())

    assert absence.status == PermissionStatus.APPROVED
    assert after_absence is not None
    assert after_absence.has_excused_absence is True
    assert cancelled_absence.status == PermissionStatus.CANCELLED
    assert after_absence_cancel is not None
    assert after_absence_cancel.has_excused_absence is False

    assert late.status == PermissionStatus.APPROVED
    assert after_late is not None
    assert after_late.excused_late_until == arrival_time
    assert cancelled_late.status == PermissionStatus.CANCELLED
    assert after_late_cancel is not None
    assert after_late_cancel.excused_late_until is None


def test_submit_rolls_back_facade_when_permission_persist_fails(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    from unittest.mock import patch

    monkeypatch.setattr(settings, "MAX_SEATS", 2)
    user_id = seed_user(sync_session_factory, name="Atomic Rollback User")
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Atomic Meeting",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                submit = await scope.get(SubmitPermissionRequestCommandHandler)
                raised: RuntimeError | None = None
                with patch.object(
                    submit._repository,
                    "add",
                    side_effect=RuntimeError(
                        "Simulated DB failure on permission_requests"
                    ),
                ):
                    try:
                        await submit.execute(
                            PermissionRequestSubmitRequest(
                                category=PermissionCategory.JOIN_MEETING,
                                note="Xin tham gia để test rollback nguyên tử",
                                meeting_id=meeting_id,
                            ),
                            _user_actor(user_id),
                        )
                    except RuntimeError as exc:
                        raised = exc
            async with container() as scope:
                meeting_query = await scope.get(MeetingQueryPort)
                enrollment = await meeting_query.get_participant_enrollment(
                    meeting_id, user_id
                )
            return raised, enrollment
        finally:
            await container.close()

    raised, enrollment = asyncio.run(_run())
    assert raised is not None
    assert enrollment is None


__all__ = [
    "test_join_meeting_auto_approves_and_enrolls",
    "test_join_meeting_full_capacity_rolls_back",
    "test_change_meeting_transfers_and_cancel_reverts",
    "test_postpone_extends_and_cancel_restores_deadline",
    "test_other_manual_approval_rejection_and_invalid_transitions",
    "test_absence_and_late_sync_and_cancel_revert",
    "test_submit_rolls_back_facade_when_permission_persist_fails",
]
