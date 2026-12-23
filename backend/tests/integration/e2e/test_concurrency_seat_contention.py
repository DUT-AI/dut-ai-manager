"""US2: high-contention seat enrollment and transfer on real PostgreSQL."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from worker_app.container import build_container

from app.core.config import settings
from app.core.principal import AuthPrincipal, PrincipalType
from app.meeting.contracts import MeetingQueryPort
from app.meeting.domain.value_objects import ParticipantRole
from app.meeting.infrastructure.model import MeetingParticipantModel
from app.permission_request.application.commands import (
    SubmitPermissionRequestCommandHandler,
)
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.permission_request.infrastructure.model import PermissionRequestModel
from app.permission_request.schemas import PermissionRequestSubmitRequest
from app.shared.domain.exceptions import (
    CapacityExceededError,
    DomainError,
)
from app.shared.infrastructure.outbox_model import OutboxEventModel
from tests.integration.helpers import (
    seed_meeting,
    seed_user,
)


def _user_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"Phase7 User {user_id}",
    )


def _count_permission_requests(session_factory) -> int:
    with session_factory() as session:
        return int(
            session.scalar(
                select(func.count())
                .select_from(PermissionRequestModel)
            )
            or 0
        )


def _count_participants(session_factory, meeting_id: int) -> int:
    with session_factory() as session:
        return int(
            session.scalar(
                select(func.count())
                .select_from(MeetingParticipantModel)
                .where(MeetingParticipantModel.meeting_id == meeting_id)
            )
            or 0
        )


def _participant_user_ids(session_factory, meeting_id: int) -> set[int]:
    with session_factory() as session:
        rows = session.scalars(
            select(MeetingParticipantModel.user_id).where(
                MeetingParticipantModel.meeting_id == meeting_id
            )
        ).all()
    return {int(row) for row in rows}


def _count_approved_outbox_events(session_factory) -> int:
    with session_factory() as session:
        return int(
            session.scalar(
                select(func.count())
                .select_from(OutboxEventModel)
                .where(
                    OutboxEventModel.event_type
                    == "permission_request.approved.v1"
                )
            )
            or 0
        )


def test_25_concurrent_join_meeting_requests_for_one_remaining_seat(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "MAX_SEATS", 1)
    applicants = [
        seed_user(sync_session_factory, name=f"Join Applicant {index}")
        for index in range(25)
    ]
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="One Seat Join Meeting",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )

    async def _run():
        container = await build_container()
        try:
            async def _submit(user_id: int):
                async with container() as scope:
                    handler = await scope.get(
                        SubmitPermissionRequestCommandHandler
                    )
                    try:
                        detail = await handler.execute(
                            PermissionRequestSubmitRequest(
                                category=PermissionCategory.JOIN_MEETING,
                                note=f"Xin tham gia buổi sinh hoạt {user_id}",
                                meeting_id=meeting_id,
                            ),
                            _user_actor(user_id),
                        )
                        return ("approved", detail)
                    except DomainError as exc:
                        return ("error", exc)

            results = await asyncio.gather(
                *(_submit(user_id) for user_id in applicants),
                return_exceptions=True,
            )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                summary = await query.get_meeting_summary(meeting_id)
            return results, summary
        finally:
            await container.close()

    results, summary = asyncio.run(_run())

    unexpected = [
        result for result in results if isinstance(result, BaseException)
    ]
    assert unexpected == []

    approved = [
        result
        for result in results
        if isinstance(result, tuple) and result[0] == "approved"
    ]
    errors = [
        result
        for result in results
        if isinstance(result, tuple) and result[0] == "error"
    ]
    assert len(approved) == 1
    assert len(errors) == 24
    assert approved[0][1].status == PermissionStatus.APPROVED
    assert all(isinstance(error[1], CapacityExceededError) for error in errors)

    assert summary is not None
    assert summary.available_seats == 0
    assert _count_permission_requests(sync_session_factory) == 1
    assert _count_participants(sync_session_factory, meeting_id) == 1
    enrolled_user_ids = _participant_user_ids(
        sync_session_factory, meeting_id
    )
    assert enrolled_user_ids == {approved[0][1].user_id}
    assert _count_approved_outbox_events(sync_session_factory) == 1


def test_20_concurrent_change_meeting_requests_for_one_remaining_seat(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "MAX_SEATS", 1)
    trainees = [
        seed_user(sync_session_factory, name=f"Transfer Trainee {index}")
        for index in range(20)
    ]
    now = datetime.now(UTC)
    source_id = seed_meeting(
        sync_session_factory,
        title="Source Meeting",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=tuple(
            (user_id, ParticipantRole.TRAINEE) for user_id in trainees
        ),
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
            async def _submit(user_id: int):
                async with container() as scope:
                    handler = await scope.get(
                        SubmitPermissionRequestCommandHandler
                    )
                    try:
                        detail = await handler.execute(
                            PermissionRequestSubmitRequest(
                                category=PermissionCategory.CHANGE_MEETING,
                                note=f"Xin đổi buổi sinh hoạt {user_id}",
                                meeting_id=target_id,
                                old_meeting_id=source_id,
                            ),
                            _user_actor(user_id),
                        )
                        return ("approved", detail)
                    except DomainError as exc:
                        return ("error", exc)

            results = await asyncio.gather(
                *(_submit(user_id) for user_id in trainees),
                return_exceptions=True,
            )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                source_summary = await query.get_meeting_summary(source_id)
                target_summary = await query.get_meeting_summary(target_id)
            return results, source_summary, target_summary
        finally:
            await container.close()

    results, source_summary, target_summary = asyncio.run(_run())

    unexpected = [
        result for result in results if isinstance(result, BaseException)
    ]
    assert unexpected == []

    approved = [
        result
        for result in results
        if isinstance(result, tuple) and result[0] == "approved"
    ]
    errors = [
        result
        for result in results
        if isinstance(result, tuple) and result[0] == "error"
    ]
    assert len(approved) == 1
    assert len(errors) == 19
    assert approved[0][1].status == PermissionStatus.APPROVED
    assert all(isinstance(error[1], CapacityExceededError) for error in errors)

    assert source_summary is not None
    assert target_summary is not None
    assert target_summary.available_seats == 0

    target_user_ids = _participant_user_ids(sync_session_factory, target_id)
    source_user_ids = _participant_user_ids(sync_session_factory, source_id)
    assert target_user_ids == {approved[0][1].user_id}
    assert source_user_ids == set(trainees) - target_user_ids
    assert len(target_user_ids) == 1
    assert len(source_user_ids) == 19
    assert _count_participants(sync_session_factory, target_id) == 1
    assert _count_participants(sync_session_factory, source_id) == 19
    assert _count_permission_requests(sync_session_factory) == 1
    assert _count_approved_outbox_events(sync_session_factory) == 1


__all__ = [
    "test_20_concurrent_change_meeting_requests_for_one_remaining_seat",
    "test_25_concurrent_join_meeting_requests_for_one_remaining_seat",
]
