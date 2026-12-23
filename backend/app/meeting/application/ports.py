"""Application ports implemented by the ``meeting`` infrastructure adapters."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from typing import Protocol

from app.meeting.domain.evaluation import (
    MeetingEvaluation,
    MeetingOverallEvaluation,
)
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant


class MeetingRepositoryPort(Protocol):
    async def add(self, meeting: Meeting) -> Meeting: ...

    async def save(self, meeting: Meeting) -> Meeting: ...

    async def delete(self, meeting_id: int) -> bool: ...

    async def get_by_id(
        self, meeting_id: int, *, for_update: bool = False
    ) -> Meeting | None: ...

    async def get_by_ids_for_update(
        self, meeting_ids: Sequence[int]
    ) -> dict[int, Meeting]: ...

    async def list_paged(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        start_date: date | None = None,
        end_date: date | None = None,
        all_records: bool = False,
    ) -> tuple[list[Meeting], int]: ...

    async def list_upcoming(
        self, start_threshold: datetime, limit: int = 50
    ) -> list[Meeting]: ...

    async def list_by_date(self, target_date: date) -> list[Meeting]: ...

    async def list_for_evaluation_deadline(
        self, start_bound: datetime, end_bound: datetime
    ) -> list[Meeting]: ...

    async def count_concurrent_participants(
        self,
        start_time: datetime,
        end_time: datetime,
        exclude_meeting_id: int | None = None,
    ) -> int: ...

    async def count_present_participants(self, now: datetime) -> int: ...

    async def count_upcoming_participants(
        self, now: datetime, window_end: datetime
    ) -> int: ...

    async def count_departing_participants(
        self, now: datetime, window_end: datetime
    ) -> int: ...


class ParticipantRepositoryPort(Protocol):
    async def save(self, participant: MeetingParticipant) -> MeetingParticipant: ...

    async def find_check_in_participation(
        self,
        user_id: int,
        check_in_time: datetime,
        early_window_minutes: int = 30,
    ) -> MeetingParticipant | None: ...

    async def find_all_check_in_participations(
        self,
        user_id: int,
        check_in_time: datetime,
        early_window_minutes: int = 30,
    ) -> list[MeetingParticipant]: ...

    async def find_all_participations_in_time_window(
        self,
        user_id: int,
        window_start: datetime,
        window_end: datetime,
        now: datetime,
    ) -> list[MeetingParticipant]: ...

    async def get_by_meeting_and_user(
        self, meeting_id: int, user_id: int
    ) -> MeetingParticipant | None: ...


class MeetingEvaluationRepositoryPort(Protocol):
    async def save(self, evaluation: MeetingEvaluation) -> MeetingEvaluation: ...

    async def get_by_meeting(
        self, meeting_id: int, evaluation_type: str | None = None
    ) -> list[MeetingEvaluation]: ...

    async def get_by_meeting_and_users(
        self, meeting_id: int, reviewer_id: int, target_user_id: int
    ) -> MeetingEvaluation | None: ...

    async def get_for_user_in_meeting(
        self, meeting_id: int, target_user_id: int
    ) -> list[MeetingEvaluation]: ...


class MeetingOverallEvaluationRepositoryPort(Protocol):
    async def save(
        self, evaluation: MeetingOverallEvaluation
    ) -> MeetingOverallEvaluation: ...

    async def get_by_meeting_id(
        self, meeting_id: int
    ) -> MeetingOverallEvaluation | None: ...

    async def exists_for_meeting(self, meeting_id: int) -> bool: ...


__all__ = [
    "MeetingEvaluationRepositoryPort",
    "MeetingOverallEvaluationRepositoryPort",
    "MeetingRepositoryPort",
    "ParticipantRepositoryPort",
]
