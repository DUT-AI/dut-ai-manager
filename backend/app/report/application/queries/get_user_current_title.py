"""GetUserCurrentTitleQueryHandler — current monthly title for one user."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.report.application.ports import ReportReadPort


class GetUserCurrentTitleQueryHandler:
    def __init__(self, read_port: ReportReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self, principal: AuthPrincipal, user_id: int
    ) -> str | None:
        return await self._read_port.get_user_current_title(principal, user_id)


__all__ = ["GetUserCurrentTitleQueryHandler"]
