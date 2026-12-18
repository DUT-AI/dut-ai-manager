"""Frozen Pydantic V2 DTOs for the ``duty`` module."""

from __future__ import annotations

from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.duty.domain.entity import DutyChecklistItem


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class EvidenceUpload(_FrozenDto):
    filename: str
    content: bytes
    content_type: str = "image/jpeg"


class DutyCreate(_FrozenDto):
    duty_date: date
    team_ids: list[int] = Field(default_factory=list)
    team_id: int | None = None
    start_time: time | None = None
    end_time: time | None = None
    meeting_id: int | None = None
    checklist: list[DutyChecklistItem] | None = None
    note: str | None = None
    responsible_ids: list[int] = Field(default_factory=list)
    random_round: int = 1

    @model_validator(mode="after")
    def _merge_legacy_team_id(self) -> DutyCreate:
        if not self.team_ids and self.team_id is not None:
            object.__setattr__(self, "team_ids", [self.team_id])
        return self


class DutyUpdate(_FrozenDto):
    checklist: list[DutyChecklistItem] | None = None
    note: str | None = None
    duty_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    team_ids: list[int] | None = None
    meeting_id: int | None = None
    responsible_ids: list[int] | None = None
    random_round: int | None = None


class ToggleDutyScheduleRequest(_FrozenDto):
    duty_date: date
    team_ids: list[int] = Field(default_factory=list)
    team_id: int | list[int] | None = None
    enabled: bool
    start_time: time | None = None
    end_time: time | None = None
    meeting_id: int | None = None
    checklist: list[DutyChecklistItem] | None = None
    note: str | None = None
    responsible_ids: list[int] | None = None
    random_round: int | None = None

    @model_validator(mode="after")
    def _merge_legacy_team_id(self) -> ToggleDutyScheduleRequest:
        if not self.team_ids and self.team_id is not None:
            merged = (
                [self.team_id]
                if isinstance(self.team_id, int)
                else list(self.team_id)
            )
            object.__setattr__(self, "team_ids", merged)
        return self


class SubmitDutyEvidenceCommand(_FrozenDto):
    evidence: list[EvidenceUpload] = Field(default_factory=list)
    checklist: list[DutyChecklistItem] | None = None
    note: str | None = None
    is_admin: bool = False


class RejectDutyRequest(_FrozenDto):
    reason: str


class DutyResponse(_FrozenDto):
    id: int
    duty_date: date
    start_time: time | None = None
    end_time: time | None = None
    team_ids: list[int] = Field(default_factory=list)
    team_name: str | None = None
    team_names: list[str] = Field(default_factory=list)
    meeting_id: int | None = None
    meeting_title: str | None = None
    status: str
    responsible_ids: list[int] = Field(default_factory=list)
    random_round: int = 1
    checklist: list[DutyChecklistItem] = Field(default_factory=list)
    note: str | None = None
    evidence_image_urls: list[str] = Field(default_factory=list)
    submitted_by: int | None = None
    submitter_name: str | None = None
    submitted_by_name: str | None = None
    submitted_at: datetime | None = None
    rejection_reason: str | None = None
    approved_by: int | None = None
    approved_at: datetime | None = None
    rejected_by: int | None = None
    rejected_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


__all__ = [
    "DutyCreate",
    "DutyResponse",
    "DutyUpdate",
    "EvidenceUpload",
    "RejectDutyRequest",
    "SubmitDutyEvidenceCommand",
    "BatchCreateDutyRequest",
    "DutyCandidatesResponse",
    "TeamCandidateMember",
    "ToggleDutyScheduleRequest",
]


class DutyCandidatesResponse(_FrozenDto):
    team_id: int
    team_name: str
    current_round: int
    total_members: int
    all_members: list[TeamCandidateMember] = Field(default_factory=list)
    available_members: list[TeamCandidateMember] = Field(default_factory=list)


class TeamCandidateMember(_FrozenDto):
    id: int
    name: str
    email: str | None = None
    avatar_url: str | None = None
    served: bool = False


class BatchCreateDutyRequest(_FrozenDto):
    team_ids: list[int] = Field(default_factory=list)
    duty_date: date
    start_time: time | None = None
    end_time: time | None = None
    checklist: list[DutyChecklistItem] | None = None
    note: str | None = None

DutyCandidatesResponse.model_rebuild()
