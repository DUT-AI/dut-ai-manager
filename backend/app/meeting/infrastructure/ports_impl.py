"""Async infrastructure adapters for the public ``meeting`` contracts (T005).

``SqlMeetingQueryPort`` is a pure read projection that computes available seats
100% from the meeting's own roster (no permission-request dependency).
``SqlMeetingEnrollmentPort`` mutates the roster inside an ``AsyncUnitOfWork`` and
serialises every write with ``SELECT ... FOR UPDATE`` on the meeting row.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.permissions import MeetingPermission
from app.core.principal import AuthPrincipal
from app.meeting.contracts import (
    CompletedActivityDto,
    MeetingEnrollmentPort,
    MeetingQueryPort,
    MeetingSummaryDto,
    ParticipantEnrollmentDto,
    TraineeTransferredMeetingEvent,
)
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import ParticipantRole
from app.meeting.infrastructure.model import MeetingModel, MeetingParticipantModel
from app.meeting.infrastructure.repositories.meeting_repository import (
    AsyncMeetingRepository,
)
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import EntityNotFoundError, ForbiddenError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


def _is_manager(actor: AuthPrincipal, meeting: Meeting | None = None) -> bool:
    if actor.is_manager:
        return True
    if actor.has_permission(MeetingPermission.UPDATE) or actor.has_permission(
        MeetingPermission.CREATE
    ):
        return True
    if meeting is not None and actor.id is not None:
        return meeting.created_by == actor.id or meeting.is_trainer(actor.id)
    return False


async def _occupied_seats(session: AsyncSession, meeting_id: int) -> int:
    stmt = select(func.count(MeetingParticipantModel.id)).where(
        MeetingParticipantModel.meeting_id == meeting_id,
        MeetingParticipantModel.role == ParticipantRole.TRAINEE.value,
        MeetingParticipantModel.has_excused_absence.is_(False),
    )
    return int((await session.scalar(stmt)) or 0)


def _summary(meeting: Meeting, occupied: int, max_seats: int) -> MeetingSummaryDto:
    return MeetingSummaryDto(
        id=meeting.id or 0,
        title=meeting.title,
        start_time=meeting.start_time,
        end_time=meeting.end_time,
        max_seats=max_seats,
        available_seats=max(0, max_seats - occupied),
        require_check_in=meeting.require_check_in,
    )


def _enrollment_dto(
    meeting_id: int, participant: MeetingParticipant
) -> ParticipantEnrollmentDto:
    return ParticipantEnrollmentDto(
        meeting_id=meeting_id,
        user_id=participant.user_id,
        role=participant.role.value,
        attendance_status=participant.attendance_status.value,
        punctuality_status=participant.punctuality_status.value,
        has_excused_absence=participant.has_excused_absence,
        excused_late_until=participant.excused_late_until,
    )


class SqlMeetingQueryPort(MeetingQueryPort):
    """Read-only SQL projection for other modules (e.g. ``duty``)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_meeting_summary(
        self, meeting_id: int
    ) -> MeetingSummaryDto | None:
        model = await self._session.get(
            MeetingModel,
            meeting_id,
            options=(selectinload(MeetingModel.participants),),
        )
        if model is None:
            return None
        meeting = model.to_entity()
        max_seats = settings.MAX_SEATS
        occupied = await _occupied_seats(self._session, meeting_id)
        return _summary(meeting, occupied, max_seats)

    async def get_participant_enrollment(
        self, meeting_id: int, user_id: int
    ) -> ParticipantEnrollmentDto | None:
        stmt = select(MeetingParticipantModel).where(
            MeetingParticipantModel.meeting_id == meeting_id,
            MeetingParticipantModel.user_id == user_id,
        )
        model = (await self._session.scalars(stmt)).first()
        if model is None:
            return None
        return _enrollment_dto(meeting_id, model.to_entity())

    async def list_upcoming_for_actor(
        self, principal: AuthPrincipal, from_time: datetime
    ) -> list[MeetingSummaryDto]:
        stmt = (
            select(MeetingModel)
            .where(MeetingModel.start_time >= ensure_utc(from_time))
            .order_by(MeetingModel.start_time.asc())
        )
        if not _is_manager(principal) and principal.id is not None:
            stmt = stmt.join(
                MeetingParticipantModel,
                MeetingParticipantModel.meeting_id == MeetingModel.id,
            ).where(MeetingParticipantModel.user_id == principal.id)
        stmt = stmt.limit(50).options(selectinload(MeetingModel.participants))
        models = (await self._session.scalars(stmt)).unique().all()

        summaries: list[MeetingSummaryDto] = []
        for model in models:
            meeting = model.to_entity()
            max_seats = settings.MAX_SEATS
            occupied = await _occupied_seats(self._session, model.id)
            summaries.append(_summary(meeting, occupied, max_seats))
        return summaries

    async def list_completed_participants_since(
        self, since: datetime
    ) -> list[CompletedActivityDto]:
        stmt = (
            select(MeetingParticipantModel)
            .where(
                MeetingParticipantModel.check_in_at.is_not(None),
                MeetingParticipantModel.check_out_at.is_not(None),
                MeetingParticipantModel.check_out_at >= ensure_utc(since),
            )
            .order_by(MeetingParticipantModel.check_out_at.asc())
        )
        models = (await self._session.scalars(stmt)).all()
        result: list[CompletedActivityDto] = []
        for model in models:
            if model.check_in_at is None or model.check_out_at is None:
                continue
            result.append(
                CompletedActivityDto(
                    user_id=model.user_id,
                    check_in_at=ensure_utc(model.check_in_at),
                    check_out_at=ensure_utc(model.check_out_at),
                )
            )
        return result


class SqlMeetingEnrollmentPort(MeetingEnrollmentPort):
    """Concurrency-safe roster mutations for other modules and self-service."""

    def __init__(self, session: AsyncSession, uow: AsyncUnitOfWork) -> None:
        self._session = session
        self._uow = uow
        self._repository = AsyncMeetingRepository(session)

    async def _load_for_update(self, meeting_id: int) -> Meeting:
        stmt = (
            select(MeetingModel)
            .where(MeetingModel.id == meeting_id)
            .with_for_update(of=MeetingModel)
            .options(selectinload(MeetingModel.participants))
        )
        model = (await self._session.scalars(stmt)).first()
        if model is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi họp", details={"meeting_id": meeting_id}
            )
        return model.to_entity()

    async def _load_pair_for_update(
        self, first_id: int, second_id: int
    ) -> tuple[Meeting, Meeting]:
        locked: dict[int, Meeting] = {}
        for meeting_id in sorted({first_id, second_id}):
            locked[meeting_id] = await self._load_for_update(meeting_id)
        return locked[first_id], locked[second_id]

    def _authorize(
        self,
        actor: AuthPrincipal,
        meeting: Meeting,
        user_id: int,
        *,
        allow_self: bool = False,
    ) -> None:
        if allow_self and actor.id is not None and actor.id == user_id:
            return
        if _is_manager(actor, meeting):
            return
        raise ForbiddenError(
            "Bạn không có quyền thay đổi danh sách tham gia buổi họp",
            details={"meeting_id": meeting.id or 0, "user_id": user_id},
        )

    async def enroll_trainee(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> ParticipantEnrollmentDto:
        async with self._uow:
            meeting = await self._load_for_update(meeting_id)
            self._authorize(actor, meeting, user_id, allow_self=True)
            participant = meeting.enroll_trainee(user_id, source="SELF")
            await self._repository.save(meeting)
            self._uow.track(meeting, aggregate_type="meeting")
            dto = _enrollment_dto(meeting_id, participant)
            await self._uow.commit()
        return dto

    async def cancel_trainee_enrollment(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> None:
        async with self._uow:
            meeting = await self._load_for_update(meeting_id)
            self._authorize(actor, meeting, user_id, allow_self=True)
            meeting.cancel_trainee_enrollment(user_id)
            await self._repository.save(meeting)
            self._uow.track(meeting, aggregate_type="meeting")
            await self._uow.commit()

    async def transfer_trainee(
        self,
        source_meeting_id: int,
        target_meeting_id: int,
        user_id: int,
        actor: AuthPrincipal,
    ) -> ParticipantEnrollmentDto:
        async with self._uow:
            source, target = await self._load_pair_for_update(
                source_meeting_id, target_meeting_id
            )
            self._authorize(actor, source, user_id, allow_self=True)
            self._authorize(actor, target, user_id, allow_self=True)
            participant = target.enroll_trainee(user_id, source="TRANSFER")
            source.cancel_trainee_enrollment(user_id)
            target.record_event(
                TraineeTransferredMeetingEvent(
                    old_meeting_id=source_meeting_id,
                    new_meeting_id=target_meeting_id,
                    user_id=user_id,
                )
            )
            dto = _enrollment_dto(target_meeting_id, participant)
            await self._repository.save(source)
            await self._repository.save(target)
            self._uow.track(source, aggregate_type="meeting")
            self._uow.track(target, aggregate_type="meeting")
            await self._uow.commit()
        return dto

    async def revert_transfer(
        self,
        source_meeting_id: int,
        target_meeting_id: int,
        user_id: int,
        actor: AuthPrincipal,
    ) -> None:
        async with self._uow:
            source, target = await self._load_pair_for_update(
                source_meeting_id, target_meeting_id
            )
            self._authorize(actor, source, user_id, allow_self=True)
            self._authorize(actor, target, user_id, allow_self=True)
            target.cancel_trainee_enrollment(user_id)
            source.enroll_trainee(user_id, source="TRANSFER_REVERT")
            target.record_event(
                TraineeTransferredMeetingEvent(
                    old_meeting_id=target_meeting_id,
                    new_meeting_id=source_meeting_id,
                    user_id=user_id,
                )
            )
            await self._repository.save(source)
            await self._repository.save(target)
            self._uow.track(source, aggregate_type="meeting")
            self._uow.track(target, aggregate_type="meeting")
            await self._uow.commit()

    async def mark_excused_absence(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> None:
        await self._mutate_absence(meeting_id, user_id, actor, excused=True)

    async def revoke_excused_absence(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> None:
        await self._mutate_absence(meeting_id, user_id, actor, excused=False)

    async def set_excused_late_arrival(
        self,
        meeting_id: int,
        user_id: int,
        expected_arrival_at: datetime,
        actor: AuthPrincipal,
    ) -> None:
        async with self._uow:
            meeting = await self._load_for_update(meeting_id)
            self._authorize(actor, meeting, user_id)
            meeting.set_excused_late_arrival(user_id, expected_arrival_at)
            await self._repository.save(meeting)
            self._uow.track(meeting, aggregate_type="meeting")
            await self._uow.commit()

    async def clear_excused_late_arrival(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> None:
        async with self._uow:
            meeting = await self._load_for_update(meeting_id)
            self._authorize(actor, meeting, user_id)
            meeting.clear_excused_late_arrival(user_id)
            await self._repository.save(meeting)
            self._uow.track(meeting, aggregate_type="meeting")
            await self._uow.commit()

    async def _mutate_absence(
        self,
        meeting_id: int,
        user_id: int,
        actor: AuthPrincipal,
        *,
        excused: bool,
    ) -> None:
        async with self._uow:
            meeting = await self._load_for_update(meeting_id)
            self._authorize(actor, meeting, user_id)
            if excused:
                meeting.mark_excused_absence(user_id)
            else:
                meeting.revoke_excused_absence(user_id)
            await self._repository.save(meeting)
            self._uow.track(meeting, aggregate_type="meeting")
            await self._uow.commit()


__all__ = ["SqlMeetingEnrollmentPort", "SqlMeetingQueryPort"]
