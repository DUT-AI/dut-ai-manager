"""GetUserRolesQueryHandler — roles and permissions assigned to a user."""

from __future__ import annotations

from app.rbac.application.dtos import UserRolesResponse
from app.rbac.application.ports import RbacReadPort


class GetUserRolesQueryHandler:
    def __init__(self, read_port: RbacReadPort) -> None:
        self._read_port = read_port

    async def execute(self, user_id: int) -> UserRolesResponse:
        return await self._read_port.get_user_roles(user_id)


__all__ = ["GetUserRolesQueryHandler"]
