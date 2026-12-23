"""GetMyDutiesQueryHandler — actor-scoped duty list via DutyQueryPort."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.duty.contracts import DutyQueryPort, DutyScheduleSummaryDto


class GetMyDutiesQueryHandler:
    def __init__(self, query_port: DutyQueryPort) -> None:
        self._query_port = query_port

    async def execute(
        self, principal: AuthPrincipal, user_id: int | None = None
    ) -> list[DutyScheduleSummaryDto]:
        return await self._query_port.list_duties_for_actor(
            principal, user_id=user_id
        )


__all__ = ["GetMyDutiesQueryHandler"]
