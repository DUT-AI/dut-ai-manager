"""CheckOutCommandHandler — check-out within a ±30 minute window."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.meeting.application.ports import (
    MeetingRepositoryPort,
    ParticipantRepositoryPort,
)
from app.meeting.application.sse_broker import SseBroker
from app.meeting.application.support import parse_client_time_to_utc
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.schemas import ParticipantResponse
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort


class CheckOutCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        participant_repo: ParticipantRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        sse_broker: SseBroker,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._participant_repo = participant_repo
        self._uow = uow
        self._user_query = user_query
        self._sse = sse_broker

    async def execute(
        self,
        user_id: int,
        client_time: str | None = None,
        client_event_id: str | None = None,
    ) -> list[ParticipantResponse]:
        now = datetime.now(UTC)
        check_out_dt = now
        if client_time:
            check_out_dt = parse_client_time_to_utc(client_time)

        half_hour = timedelta(minutes=30)
        window_start = check_out_dt - half_hour
        window_end = check_out_dt + half_hour
        participations = (
            await self._participant_repo.find_all_participations_in_time_window(
                user_id, window_start, window_end, now
            )
        )

        updated: list[MeetingParticipant] = []
        idempotent: list[MeetingParticipant] = []

        for participation in participations:
            if (
                client_event_id
                and participation.check_out_event_id == client_event_id
            ):
                idempotent.append(participation)
                continue
            meeting_id = participation.meeting_id
            if meeting_id is None:
                continue

            async with self._uow:
                meeting = await self._meeting_repo.get_by_id(
                    meeting_id, for_update=True
                )
                if meeting is None:
                    continue
                participant, success, _ = meeting.check_out(
                    user_id, check_out_dt, idempotency_key=client_event_id
                )
                if not success:
                    continue
                await self._meeting_repo.save(meeting)
                self._uow.track(meeting, aggregate_type="meeting")
                await self._uow.commit()

            updated.append(participant)
            await self._sse.broadcast_event(
                event_type="CHECK_OUT",
                meeting_id=meeting_id,
                user_id=user_id,
                occurred_at=ensure_utc(
                    participant.check_out_at or check_out_dt
                ).isoformat(),
            )

        if not updated:
            if idempotent:
                updated = idempotent
            else:
                raise EntityNotFoundError(
                    "Không tìm thấy buổi họp nào đang tham gia để check-out",
                    details={"user_id": user_id},
                )

        summary = await self._user_query.get_summary(user_id)
        return [
            ParticipantResponse.from_domain(p, summary) for p in updated
        ]


__all__ = ["CheckOutCommandHandler"]
