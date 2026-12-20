"""ListBonusPointsQueryHandler — paginated pure SQL ledger projection."""

from __future__ import annotations

from app.bonus_point.application.ports import BonusPointReadPort
from app.bonus_point.contracts import (
    BonusAwardStatusLiteral,
    BonusLedgerEntryDto,
)
from app.bonus_point.domain.value_objects import BonusEntryType


class ListBonusPointsQueryHandler:
    """Read paginated bonus ledger entries with server-side filters."""

    def __init__(self, read_port: BonusPointReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        user_id: int | None = None,
        entry_type: BonusEntryType | None = None,
        status: BonusAwardStatusLiteral | None = None,
        month: int | None = None,
        year: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[BonusLedgerEntryDto], int]:
        return await self._read_port.list_entries(
            user_id=user_id,
            entry_type=entry_type,
            status=status,
            month=month,
            year=year,
            page=page,
            page_size=page_size,
        )


__all__ = ["ListBonusPointsQueryHandler"]
