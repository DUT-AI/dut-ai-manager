"""ListRolesQueryHandler — SQL projection of roles with permissions."""

from __future__ import annotations

from app.rbac.application.dtos import RoleResponse
from app.rbac.application.ports import RbacReadPort


class ListRolesQueryHandler:
    def __init__(self, read_port: RbacReadPort) -> None:
        self._read_port = read_port

    async def execute(self) -> list[RoleResponse]:
        return await self._read_port.list_roles()


__all__ = ["ListRolesQueryHandler"]
