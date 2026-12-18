"""ListRoleApiKeysQueryHandler — API keys belonging to one role."""

from __future__ import annotations

from app.rbac.application.dtos import RoleApiKeyResponse
from app.rbac.application.ports import RbacReadPort


class ListRoleApiKeysQueryHandler:
    def __init__(self, read_port: RbacReadPort) -> None:
        self._read_port = read_port

    async def execute(self, role_id: int) -> list[RoleApiKeyResponse]:
        return await self._read_port.list_role_api_keys(role_id)


__all__ = ["ListRoleApiKeysQueryHandler"]
