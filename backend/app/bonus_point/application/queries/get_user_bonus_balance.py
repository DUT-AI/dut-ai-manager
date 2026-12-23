"""GetUserBonusBalanceQueryHandler — pure SQL net-points projection."""

from __future__ import annotations

from app.bonus_point.contracts import (
    BonusPointQueryPort,
    UserBonusBalanceDto,
)
from app.core.principal import AuthPrincipal


class GetUserBonusBalanceQueryHandler:
    """Read net bonus points for one user."""

    def __init__(self, query_port: BonusPointQueryPort) -> None:
        self._query_port = query_port

    async def execute(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int | None = None,
        year: int | None = None,
    ) -> UserBonusBalanceDto:
        return await self._query_port.get_user_net_points(
            principal, user_id, month=month, year=year
        )


__all__ = ["GetUserBonusBalanceQueryHandler"]
