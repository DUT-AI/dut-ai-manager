"""ListPermissionsQueryHandler — SQL projection of permissions."""

from __future__ import annotations

from app.rbac.application.dtos import PermissionResponse
from app.rbac.application.ports import RbacReadPort


class ListPermissionsQueryHandler:
    def __init__(self, read_port: RbacReadPort) -> None:
        self._read_port = read_port

    async def execute(self) -> list[PermissionResponse]:
        return await self._read_port.list_permissions()


__all__ = ["ListPermissionsQueryHandler"]
