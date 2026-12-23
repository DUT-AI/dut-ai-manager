"""ListBonusPointsQueryHandler — paginated pure SQL ledger projection."""

from __future__ import annotations

from app.bonus_point.application.ports import BonusPointReadPort
from app.bonus_point.contracts import (
    BonusAwardStatusLiteral,
    BonusLedgerEntryDto,
)
from app.bonus_point.domain.value_objects import BonusEntryType
from app.user.contracts import UserQueryPort


class ListBonusPointsQueryHandler:
    """Read paginated bonus ledger entries with server-side filters."""

    def __init__(
        self,
        read_port: BonusPointReadPort,
        user_query: UserQueryPort | None = None,
    ) -> None:
        self._read_port = read_port
        self._user_query = user_query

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


__all__ = ["ListBonusPointsQueryHandler"]
