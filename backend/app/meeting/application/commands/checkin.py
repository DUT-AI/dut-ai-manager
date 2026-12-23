"""CheckInCommandHandler — attendance check-in with image upload (bulk user_ids)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol

from app.meeting.application.ports import (
    MeetingRepositoryPort,
    ParticipantRepositoryPort,
)
from app.meeting.application.sse_broker import SseBroker
from app.meeting.application.support import (
    load_users,
    parse_client_time_to_utc,
)
from app.meeting.domain.value_objects import CheckInMethod
from app.meeting.schemas import ParticipantResponse
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.minio_service import MinioService, StorageTier
from app.user.contracts import UserQueryPort


class UploadFileLike(Protocol):
    filename: str | None
    content_type: str | None

    async def read(self) -> bytes: ...


class CheckInCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        participant_repo: ParticipantRepositoryPort,
        uow: AsyncUnitOfWork,
        minio_service: MinioService,
        user_query: UserQueryPort,
        sse_broker: SseBroker,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._participant_repo = participant_repo
        self._uow = uow
        self._minio = minio_service
        self._user_query = user_query
        self._sse = sse_broker

    async def execute(
        self,
        user_ids: list[int],
        image: UploadFileLike,
        client_time: str | None = None,
        client_event_id: str | None = None,
    ) -> tuple[list[ParticipantResponse], str]:
        now = datetime.now(UTC)
        check_in_dt = now
        if client_time:
            check_in_dt = parse_client_time_to_utc(client_time)

        file_content = await image.read()
        timestamp = now.strftime("%Y%m%d_%H%M%S")
        filename = f"meetings/checkin_bulk_{timestamp}_{image.filename or 'capture.jpg'}"
        image_url = await self._minio.upload_file(
            file_data=file_content,
            filename=filename,
            content_type=image.content_type or "image/jpeg",
            tier=StorageTier.HDD,
        )

        responses: list[ParticipantResponse] = []
        messages: list[str] = []
        users = await load_users(self._user_query, user_ids)

        for user_id in user_ids:
            participations = (
                await self._participant_repo.find_all_check_in_participations(
                    user_id, check_in_dt, early_window_minutes=30
                )
            )
            if not participations:
                messages.append(
                    f"Người dùng {user_id} không có buổi họp nào trong khung thời gian này"
                )
                continue

            for participation in participations:
                meeting_id = participation.meeting_id
                if meeting_id is None:
                    continue
                if (
                    client_event_id
                    and participation.check_in_event_id == client_event_id
                ):
                    messages.append(
                        f"Yêu cầu trùng lặp (check_in_event_id), đã bỏ qua cho buổi họp {meeting_id}"
                    )
                    continue

                async with self._uow:
                    meeting = await self._meeting_repo.get_by_id(
                        meeting_id, for_update=True
                    )
                    if meeting is None:
                        continue
                    participant, success, msg = meeting.check_in(
                        user_id,
                        check_in_dt,
                        method=CheckInMethod.FACE,
                        idempotency_key=client_event_id,
                        image_url=image_url,
                    )
                    if not success:
                        messages.append(msg)
                        responses.append(
                            ParticipantResponse.from_domain(
                                participant, users.get(user_id)
                            )
                        )
                        continue
                    await self._meeting_repo.save(meeting)
                    self._uow.track(meeting, aggregate_type="meeting")
                    await self._uow.commit()

                responses.append(
                    ParticipantResponse.from_domain(participant, users.get(user_id))
                )
                summary = users.get(user_id)
                display_name = summary.name if summary is not None else str(user_id)
                messages.append(
                    f"Đã ghi nhận {display_name} cho '{meeting.title}'"
                )
                await self._sse.broadcast_event(
                    event_type="CHECK_IN",
                    meeting_id=meeting_id,
                    user_id=user_id,
                    occurred_at=ensure_utc(
                        participant.check_in_at or check_in_dt
                    ).isoformat(),
                )

        return responses, ". ".join(messages)


__all__ = ["CheckInCommandHandler", "UploadFileLike"]
