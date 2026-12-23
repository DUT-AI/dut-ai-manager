"""Internal application ports for the ``bonus_point`` module."""

from __future__ import annotations

from typing import Protocol

from app.bonus_point.contracts import (
    BonusAwardStatusLiteral,
    BonusLedgerEntryDto,
)
from app.bonus_point.domain.entity import BonusLedgerEntry
from app.bonus_point.domain.value_objects import BonusEntryType, BonusSourceType


class BonusPointRepositoryPort(Protocol):
    async def add(self, entry: BonusLedgerEntry) -> BonusLedgerEntry: ...

    async def get_by_id(self, entry_id: int) -> BonusLedgerEntry | None: ...

    async def get_by_id_for_update(
        self, entry_id: int
    ) -> BonusLedgerEntry | None: ...

    async def exists_reversal_for_award(self, award_id: int) -> bool: ...

    async def exists_award_by_source(
        self,
        user_id: int,
        source_type: BonusSourceType,
        source_id: str,
    ) -> bool: ...


class BonusPointReadPort(Protocol):
    async def list_entries(
        self,
        *,
        user_id: int | None,
        entry_type: BonusEntryType | None,
        status: BonusAwardStatusLiteral | None = None,
        month: int | None,
        year: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[BonusLedgerEntryDto], int]: ...


__all__ = ["BonusPointReadPort", "BonusPointRepositoryPort"]
