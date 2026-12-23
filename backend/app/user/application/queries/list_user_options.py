"""ListUserOptionsQueryHandler — lightweight active-user options."""

from __future__ import annotations

from app.user.application.dtos import UserOptionDto
from app.user.application.ports import UserReadPort


class ListUserOptionsQueryHandler:
    def __init__(self, read_port: UserReadPort) -> None:
        self._read_port = read_port

    async def execute(self) -> list[UserOptionDto]:
        return await self._read_port.list_options()


__all__ = ["ListUserOptionsQueryHandler"]
