"""Frozen Pydantic V2 schemas for meetings, seats and capacity."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from app.meeting.domain.value_objects import ParticipantRole
from app.shared.domain.datetime_types import UtcDateTime

from .participant_schemas import ParticipantResponse

if TYPE_CHECKING:
    from app.meeting.domain.meeting import Meeting as DomainMeeting
    from app.user.contracts import UserSummaryDto


class UserRefDto(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    name: str = ""
    avatar_url: str | None = None


def _trainer_ref(
    user_id: int,
    meeting: DomainMeeting,
    users: Mapping[int, UserSummaryDto] | None,
) -> UserRefDto:
    summary = users.get(user_id) if users else None
    if summary is not None:
        return UserRefDto(
            id=user_id, name=summary.name, avatar_url=summary.avatar_url
        )
    participant = meeting.participant_for(user_id)
    if participant is not None and participant.user is not None:
        return UserRefDto(
            id=user_id,
            name=participant.user.name,
            avatar_url=participant.user.avatar_url,
        )
    return UserRefDto(id=user_id)


class MeetingCreate(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str = Field(..., max_length=255)
    content: str | None = Field(None, max_length=1000)
    start_time: UtcDateTime
    end_time: UtcDateTime
    require_check_in: bool = True
    enable_evaluation: bool = False
    trainer_ids: list[int] = Field(default_factory=list)
    trainee_ids: list[int] = Field(default_factory=list)


class MeetingUpdate(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str | None = Field(None, max_length=255)
    content: str | None = Field(None, max_length=1000)
    start_time: UtcDateTime | None = None
    end_time: UtcDateTime | None = None
    require_check_in: bool | None = None
    enable_evaluation: bool | None = None
    trainer_ids: list[int] | None = None
    trainee_ids: list[int] | None = None


class MeetingResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    title: str
    content: str | None = None
    start_time: datetime
    end_time: datetime
    require_check_in: bool
    enable_evaluation: bool = False
    evaluation_deadline: datetime | None = None
    created_by: int | None = None
    trainers: list[UserRefDto] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(
        cls,
        m: DomainMeeting,
        users: Mapping[int, UserSummaryDto] | None = None,
    ) -> MeetingResponse:
        if m.id is None:
            raise ValueError("Meeting thiếu id sau khi lưu")

        trainers_dto = [
            _trainer_ref(t.user_id, m, users) for t in m.trainers
        ]

        return cls(
            id=m.id,
            title=m.title,
            content=m.content,
            start_time=m.start_time,
            end_time=m.end_time,
            require_check_in=m.require_check_in,
            enable_evaluation=m.enable_evaluation,
            evaluation_deadline=m.evaluation_deadline,
            created_by=m.created_by,
            trainers=trainers_dto,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )


class MeetingDetailResponse(BaseModel):
    """Meeting detail split into trainers and trainees."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    title: str
    content: str | None = None
    start_time: datetime
    end_time: datetime
    require_check_in: bool
    enable_evaluation: bool = False
    evaluation_deadline: datetime | None = None
    created_by: int | None = None
    trainers: list[ParticipantResponse] = Field(default_factory=list)
    trainees: list[ParticipantResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(
        cls,
        m: DomainMeeting,
        users: Mapping[int, UserSummaryDto] | None = None,
    ) -> MeetingDetailResponse:
        if m.id is None:
            raise ValueError("Meeting thiếu id sau khi lưu")

        trainers: list[ParticipantResponse] = []
        trainees: list[ParticipantResponse] = []
        for p in m.participants:
            if p.id is None:
                continue
            summary = users.get(p.user_id) if users else None
            p_dto = ParticipantResponse.from_domain(p, user_summary=summary)
            if p.role == ParticipantRole.TRAINER:
                trainers.append(p_dto)
            else:
                trainees.append(p_dto)

        return cls(
            id=m.id,
            title=m.title,
            content=m.content,
            start_time=m.start_time,
            end_time=m.end_time,
            require_check_in=m.require_check_in,
            enable_evaluation=m.enable_evaluation,
            evaluation_deadline=m.evaluation_deadline,
            created_by=m.created_by,
            trainers=trainers,
            trainees=trainees,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )


class MeetingSeatAvailabilityDto(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    title: str
    start_time: datetime
    end_time: datetime
    max_seats: int
    occupied_seats: int
    available_seats: int
    is_full: bool
    is_participating: bool = False


__all__ = [
    "MeetingCreate",
    "MeetingDetailResponse",
    "MeetingResponse",
    "MeetingSeatAvailabilityDto",
    "MeetingUpdate",
    "UserRefDto",
]
