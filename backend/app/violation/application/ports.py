"""Internal application ports for the ``violation`` module."""

from __future__ import annotations

from typing import Protocol

from app.violation.contracts import (
    ViolationChargeStatusLiteral,
    ViolationLedgerEntryDto,
    ViolationSummaryDto,
)
from app.violation.domain.constants import (
    ViolationEntryType,
    ViolationSourceType,
)
from app.violation.domain.entity import ViolationLedgerEntry


class ViolationRepositoryPort(Protocol):
    async def add(self, entry: ViolationLedgerEntry) -> ViolationLedgerEntry: ...

    async def get_by_id(self, entry_id: int) -> ViolationLedgerEntry | None: ...

    async def get_by_id_for_update(
        self, entry_id: int
    ) -> ViolationLedgerEntry | None: ...

    async def exists_charge_by_source(
        self,
        user_id: int,
        source_type: ViolationSourceType,
        source_id: str,
    ) -> bool: ...

    async def exists_waiver_for_charge(self, charge_id: int) -> bool: ...


class ViolationReadPort(Protocol):
    async def list_entries(
        self,
        *,
        user_id: int | None,
        entry_type: ViolationEntryType | None,
        status: ViolationChargeStatusLiteral | None = None,
        month: int | None,
        year: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[ViolationLedgerEntryDto], int]: ...

    async def get_summary(
        self,
        *,
        user_id: int | None = None,
        month: int | None = None,
        year: int | None = None,
    ) -> ViolationSummaryDto: ...


__all__ = ["ViolationReadPort", "ViolationRepositoryPort"]
