"""Application ports implemented by ``duty`` infrastructure adapters."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, time
from typing import Protocol

from app.duty.domain.entity import CleaningDuty


class DutyRepositoryPort(Protocol):
    async def add(self, duty: CleaningDuty) -> CleaningDuty: ...

    async def update(self, duty: CleaningDuty) -> CleaningDuty: ...

    async def delete(self, duty_id: int) -> bool: ...

    async def get_by_id(self, duty_id: int) -> CleaningDuty | None: ...

    async def get_by_meeting_id(self, meeting_id: int) -> list[CleaningDuty]: ...

    async def get_by_date_and_team(
        self, duty_date: date, team_ids: Sequence[int]
    ) -> CleaningDuty | None: ...

    async def list_pending_overdue(
        self, reference_date: date, reference_time: time
    ) -> list[CleaningDuty]: ...


class DutyReadPort(Protocol):
    async def get_duty(self, duty_id: int) -> CleaningDuty | None: ...

    async def list_duties(
        self,
        *,
        start_date: date | None,
        end_date: date | None,
        team_id: int | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[CleaningDuty], int]: ...

    async def list_all_duties(self) -> list[CleaningDuty]: ...

    async def list_active_by_meeting(self, meeting_id: int) -> list[CleaningDuty]: ...


class EvidenceStoragePort(Protocol):
    async def upload_file(
        self, *, data: bytes, object_name: str, content_type: str
    ) -> str: ...


class NotificationDedupPort(Protocol):
    async def exists(self, *, user_id: int, title: str, content: str) -> bool: ...


__all__ = [
    "DutyReadPort",
    "DutyRepositoryPort",
    "EvidenceStoragePort",
    "NotificationDedupPort",
]
