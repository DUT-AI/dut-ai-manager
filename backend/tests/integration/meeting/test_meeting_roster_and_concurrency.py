"""US1: meeting self-roster, capacity concurrency and idempotency."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from worker_app.container import build_container

from app.core.config import settings
from app.core.principal import AuthPrincipal, PrincipalType
from app.meeting.contracts import MeetingEnrollmentPort, MeetingQueryPort
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
)
from app.meeting.infrastructure.repositories.meeting_repository import (
    AsyncMeetingRepository,
)
from app.shared.domain.exceptions import CapacityExceededError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.user.contracts import UserQueryPort
from tests.integration.helpers import seed_meeting, seed_user


def _admin_actor() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=999,
        actor_type=PrincipalType.USER,
        name="Phase4 Admin",
        role_names=["admin"],
        is_superuser=True,
    )


def _user_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"User {user_id}",
    )


def test_concurrent_enrollment_enforces_capacity(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "MAX_SEATS", 1)
    first_user = seed_user(sync_session_factory, name="Concurrent One")
    second_user = seed_user(sync_session_factory, name="Concurrent Two")
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Capacity One",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )

    async def _run():
        container = await build_container()
        try:
            async def _enroll(user_id: int):
                async with container() as scope:
                    port = await scope.get(MeetingEnrollmentPort)
                    return await port.enroll_trainee(
                        meeting_id, user_id, _user_actor(user_id)
                    )

            results = await asyncio.gather(
                _enroll(first_user),
                _enroll(second_user),
                return_exceptions=True,
            )
            async with container() as scope:
                query = await scope.get(MeetingQueryPort)
                summary = await query.get_meeting_summary(meeting_id)
                enrollments = {
                    user_id: await query.get_participant_enrollment(
                        meeting_id, user_id
                    )
                    for user_id in (first_user, second_user)
                }
            return results, summary, enrollments
        finally:
            await container.close()

    results, summary, enrollments = asyncio.run(_run())

    successes = [
        result
        for result in results
        if not isinstance(result, BaseException)
    ]
    errors = [
        result for result in results if isinstance(result, BaseException)
    ]
    assert len(successes) == 1
    assert len(errors) == 1
    assert isinstance(errors[0], CapacityExceededError)
    assert summary is not None
    assert summary.available_seats == 0
    enrolled = [
        user_id
        for user_id, enrollment in enrollments.items()
        if enrollment is not None
    ]
    assert len(enrolled) == 1


def test_transfer_to_full_target_rolls_back_source_enrollment(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "MAX_SEATS", 1)
    transferred = seed_user(sync_session_factory, name="Transferred")
    target_filler = seed_user(sync_session_factory, name="Target Filler")
    now = datetime.now(UTC)
    source_id = seed_meeting(
        sync_session_factory,
        title="Source Meeting",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=((transferred, ParticipantRole.TRAINEE),),
    )
    target_id = seed_meeting(
        sync_session_factory,
        title="Target Meeting",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        participants=((target_filler, ParticipantRole.TRAINEE),),
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                port = await scope.get(MeetingEnrollmentPort)
                error: BaseException | None = None
                try:
                    await port.transfer_trainee(
                        source_id,
                        target_id,
                        transferred,
                        _admin_actor(),
                    )
                except BaseException as exc:  # noqa: BLE001
                    error = exc
                query = await scope.get(MeetingQueryPort)
                source_enrollment = await query.get_participant_enrollment(
                    source_id, transferred
                )
                target_enrollment = await query.get_participant_enrollment(
                    target_id, transferred
                )
                filler_enrollment = await query.get_participant_enrollment(
                    target_id, target_filler
                )
                source_summary = await query.get_meeting_summary(source_id)
                target_summary = await query.get_meeting_summary(target_id)
            return (
                error,
                source_enrollment,
                target_enrollment,
                filler_enrollment,
                source_summary,
                target_summary,
            )
        finally:
            await container.close()

    (
        error,
        source_enrollment,
        target_enrollment,
        filler_enrollment,
        source_summary,
        target_summary,
    ) = asyncio.run(_run())

    assert isinstance(error, CapacityExceededError)
    assert source_enrollment is not None
    assert target_enrollment is None
    assert filler_enrollment is not None
    assert source_summary is not None and source_summary.available_seats == 0
    assert target_summary is not None and target_summary.available_seats == 0


def test_excused_absence_frees_seat_and_revoke_reclaims_it(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "MAX_SEATS", 1)
    trainee = seed_user(sync_session_factory, name="Excused Trainee")
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Excused Absence",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=((trainee, ParticipantRole.TRAINEE),),
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                port = await scope.get(MeetingEnrollmentPort)
                query = await scope.get(MeetingQueryPort)
                before = await query.get_meeting_summary(meeting_id)
                await port.mark_excused_absence(
                    meeting_id, trainee, _admin_actor()
                )
                excused_summary = await query.get_meeting_summary(meeting_id)
                excused_enrollment = await query.get_participant_enrollment(
                    meeting_id, trainee
                )
                await port.revoke_excused_absence(
                    meeting_id, trainee, _admin_actor()
                )
                restored_summary = await query.get_meeting_summary(meeting_id)
                restored_enrollment = await query.get_participant_enrollment(
                    meeting_id, trainee
                )
            return (
                before,
                excused_summary,
                excused_enrollment,
                restored_summary,
                restored_enrollment,
            )
        finally:
            await container.close()

    (
        before,
        excused_summary,
        excused_enrollment,
        restored_summary,
        restored_enrollment,
    ) = asyncio.run(_run())

    assert before is not None and before.available_seats == 0
    assert excused_summary is not None and excused_summary.available_seats == 1
    assert excused_enrollment is not None
    assert excused_enrollment.has_excused_absence is True
    assert restored_summary is not None and restored_summary.available_seats == 0
    assert restored_enrollment is not None
    assert restored_enrollment.has_excused_absence is False


def test_esp32_card_check_in_is_idempotent(
    isolated_database, sync_session_factory
) -> None:
    trainee = seed_user(
        sync_session_factory,
        name="ESP32 Trainee",
        card_code="ESP32-CARD-001",
    )
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="ESP32 Check-In",
        start_time=now - timedelta(minutes=10),
        end_time=now + timedelta(hours=1),
        participants=((trainee, ParticipantRole.TRAINEE),),
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                user_query = await scope.get(UserQueryPort)
                summary = await user_query.get_summary_by_card_code(
                    "ESP32-CARD-001"
                )
                assert summary is not None
                assert summary.id == trainee

                repo = await scope.get(AsyncMeetingRepository)
                uow = await scope.get(AsyncUnitOfWork)
                async with uow:
                    meeting = await repo.get_by_id(meeting_id, for_update=True)
                    assert meeting is not None
                    _, first_ok, first_message = meeting.check_in(
                        trainee,
                        now,
                        method=CheckInMethod.CARD,
                        idempotency_key="esp32-event-1",
                    )
                    await repo.save(meeting)
                    uow.track(meeting, aggregate_type="meeting")
                    await uow.commit()
                assert first_ok is True
                assert "thành công" in first_message

            async with container() as scope:
                repo = await scope.get(AsyncMeetingRepository)
                query = await scope.get(MeetingQueryPort)
                meeting = await repo.get_by_id(meeting_id)
                assert meeting is not None
                _, second_ok, second_message = meeting.check_in(
                    trainee,
                    now,
                    method=CheckInMethod.CARD,
                    idempotency_key="esp32-event-1",
                )
                enrollment = await query.get_participant_enrollment(
                    meeting_id, trainee
                )
            return second_ok, second_message, enrollment
        finally:
            await container.close()

    second_ok, second_message, enrollment = asyncio.run(_run())

    assert second_ok is False
    assert "trùng lặp" in second_message
    assert enrollment is not None
    assert enrollment.attendance_status == AttendanceStatus.CHECKED_IN.value

    with sync_session_factory() as session:
        count = session.scalar(
            select(func.count())
            .select_from(OutboxEventModel)
            .where(
                OutboxEventModel.event_type
                == "meeting.participant_checked_in.v1"
            )
        )
    assert count == 1
