"""GetUserViolationBalanceQueryHandler — pure SQL balance projection."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.violation.contracts import (
    UserViolationBalanceDto,
    ViolationQueryPort,
)


class GetUserViolationBalanceQueryHandler:
    """Read effective violation balance for one user."""

    def __init__(self, query_port: ViolationQueryPort) -> None:
        self._query_port = query_port

    async def execute(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int | None = None,
        year: int | None = None,
    ) -> UserViolationBalanceDto:
        return await self._query_port.get_user_balance(
            principal, user_id, month=month, year=year
        )


__all__ = ["GetUserViolationBalanceQueryHandler"]
