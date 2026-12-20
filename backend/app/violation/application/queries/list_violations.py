"""ListViolationsQueryHandler — paginated pure SQL ledger projection."""

from __future__ import annotations

from app.violation.application.ports import ViolationReadPort
from app.violation.contracts import (
    ViolationChargeStatusLiteral,
    ViolationLedgerEntryDto,
)
from app.violation.domain.constants import ViolationEntryType


class ListViolationsQueryHandler:
    """Read paginated violation ledger entries with server-side filters."""

    def __init__(self, read_port: ViolationReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        user_id: int | None = None,
        entry_type: ViolationEntryType | None = None,
        status: ViolationChargeStatusLiteral | None = None,
        month: int | None = None,
        year: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ViolationLedgerEntryDto], int]:
        return await self._read_port.list_entries(
            user_id=user_id,
            entry_type=entry_type,
            status=status,
            month=month,
            year=year,
            page=page,
            page_size=page_size,
        )


__all__ = ["ListViolationsQueryHandler"]
