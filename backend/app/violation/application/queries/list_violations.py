"""ListViolationsQueryHandler — paginated pure SQL ledger projection."""

from __future__ import annotations

from app.user.contracts import UserQueryPort
from app.violation.application.ports import ViolationReadPort
from app.violation.contracts import (
    ViolationChargeStatusLiteral,
    ViolationLedgerEntryDto,
)
from app.violation.domain.constants import ViolationEntryType


class ListViolationsQueryHandler:
    """Read paginated violation ledger entries with server-side filters."""

    def __init__(
        self,
        read_port: ViolationReadPort,
        user_query: UserQueryPort | None = None,
    ) -> None:
        self._read_port = read_port
        self._user_query = user_query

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
        entries, total = await self._read_port.list_entries(
            user_id=user_id,
            entry_type=entry_type,
            status=status,
            month=month,
            year=year,
            page=page,
            page_size=page_size,
        )
        if self._user_query is None or not entries:
            return entries, total
        user_ids = list({entry.user_id for entry in entries})
        users = await self._user_query.get_summaries_by_ids(user_ids)
        enriched = [
            entry.model_copy(update={"user": users.get(entry.user_id)})
            for entry in entries
        ]
        return enriched, total


__all__ = ["ListViolationsQueryHandler"]
