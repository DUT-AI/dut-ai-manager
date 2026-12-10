from datetime import UTC, datetime, timedelta
from typing import cast

from app.meeting.application.checkin_use_case import parse_client_time_to_utc
from app.meeting.domain.entity import MeetingParticipant
from app.meeting.domain.events import ParticipantCheckedOut
from app.meeting.infrastructure.repository import (
    MeetingRepository,
    ParticipantRepository,
)
from app.shared.application.response import BadRequestException
from app.shared.domain.event_bus import DomainEvent, EventBus


class CheckOutUseCase:
    """Check-out khỏi buổi họp"""

    def __init__(
        self,
        meeting_repo: MeetingRepository,
        participant_repo: ParticipantRepository,
        event_bus: type[EventBus] = EventBus,
    ):
        self.meeting_repo = meeting_repo
        self.participant_repo = participant_repo
        self.event_bus = event_bus

    async def execute(
        self,
        user_id: int,
        client_time: str | None = None,
        client_event_id: str | None = None,
    ) -> list[MeetingParticipant]:
        now = datetime.now(UTC)

        check_out_dt = now
        if client_time:
            check_out_dt = parse_client_time_to_utc(client_time)

        half_hour = timedelta(minutes=30)
        window_start = check_out_dt - half_hour
        window_end = check_out_dt + half_hour

        participations = self.participant_repo.find_all_participations_in_time_window(
            user_id, window_start, window_end, check_out_dt
        )

        updated_participants: list[MeetingParticipant] = []
        idempotent_participants: list[MeetingParticipant] = []
        for participant in participations:
            if client_event_id and participant.check_out_event_id == client_event_id:
                idempotent_participants.append(participant)
                continue

            meeting_id = participant.meeting_id
            if meeting_id is None:
                continue

            meeting = self.meeting_repo.get_domain_for_check_in(meeting_id)
            if not meeting:
                continue

            try:
                success, _ = participant.record_check_out(
                    check_out_time=check_out_dt,
                    event_id=client_event_id,
                )
            except ValueError as err:
                raise BadRequestException(str(err)) from err

            if not success:
                continue

            saved_participant = self.participant_repo.save(participant)
            updated_participants.append(saved_participant)

            await self.event_bus.publish(
                cast(
                    DomainEvent,
                    ParticipantCheckedOut(
                        meeting_id=meeting_id,
                        user_id=user_id,
                        check_out_at=saved_participant.check_out_at or check_out_dt,
                        meeting_title=meeting.title,
                    ),
                )
            )

        if not updated_participants:
            if idempotent_participants:
                return idempotent_participants
            raise BadRequestException(
                "Không tìm thấy buổi họp nào đang tham gia để check-out"
            )

        return updated_participants
