"""GetViolationSummaryQueryHandler — aggregate violation KPIs for admin views."""

from __future__ import annotations

from app.violation.application.ports import ViolationReadPort
from app.violation.contracts import ViolationSummaryDto


class GetViolationSummaryQueryHandler:
    """Read aggregated violation statistics matching list filters."""

    def __init__(self, read_port: ViolationReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        user_id: int | None = None,
        month: int | None = None,
        year: int | None = None,
    ) -> ViolationSummaryDto:
        return await self._read_port.get_summary(
            user_id=user_id,
            month=month,
            year=year,
        )


__all__ = ["GetViolationSummaryQueryHandler"]
