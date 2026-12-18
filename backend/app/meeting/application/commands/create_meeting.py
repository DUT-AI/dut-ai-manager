"""CreateMeetingCommandHandler — create a meeting with a self-contained roster."""

from __future__ import annotations

from app.core.config import settings
from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.application.support import load_users
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import ParticipantRole
from app.meeting.schemas import MeetingCreate, MeetingResponse
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import CapacityExceededError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort


class CreateMeetingCommandHandler:
    def __init__(
        self,
        repository: MeetingRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._user_query = user_query

    async def execute(self, data: MeetingCreate, creator_id: int) -> MeetingResponse:
        trainers = {int(uid) for uid in data.trainer_ids if int(uid) > 0}
        trainees = {
            int(uid) for uid in data.trainee_ids if int(uid) > 0
        } - trainers

        start_time = ensure_utc(data.start_time)
        end_time = ensure_utc(data.end_time)
        concurrent = await self._repository.count_concurrent_participants(
            start_time, end_time
        )
        needed = len(trainers) + len(trainees)
        if concurrent + needed > settings.MAX_SEATS:
            remaining = max(0, settings.MAX_SEATS - concurrent)
            raise CapacityExceededError(
                f"Chỗ ngồi không đủ, chỉ còn {remaining} chỗ ngồi",
                details={
                    "concurrent": concurrent,
                    "needed": needed,
                    "max_seats": settings.MAX_SEATS,
                },
            )

        participants = [
            MeetingParticipant(user_id=uid, role=ParticipantRole.TRAINER)
            for uid in sorted(trainers)
        ] + [
            MeetingParticipant(user_id=uid, role=ParticipantRole.TRAINEE)
            for uid in sorted(trainees)
        ]

        async with self._uow:
            meeting = Meeting(
                title=data.title,
                content=data.content,
                start_time=start_time,
                end_time=end_time,
                require_check_in=data.require_check_in,
                enable_evaluation=data.enable_evaluation,
                participants=participants,
                created_by=creator_id,
            )
            await self._repository.add(meeting)
            meeting.record_created_event([p.user_id for p in meeting.participants])
            self._uow.track(meeting, aggregate_type="meeting")
            await self._uow.commit()

        users = await load_users(
            self._user_query, (p.user_id for p in meeting.participants)
        )
        return MeetingResponse.from_domain(meeting, users)


__all__ = ["CreateMeetingCommandHandler"]
