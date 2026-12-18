"""GetRoleByIdQueryHandler — single role projection."""

from __future__ import annotations

from app.rbac.application.dtos import RoleResponse
from app.rbac.application.ports import RbacReadPort
from app.shared.domain.exceptions import EntityNotFoundError


class GetRoleByIdQueryHandler:
    def __init__(self, read_port: RbacReadPort) -> None:
        self._read_port = read_port

    async def execute(self, role_id: int) -> RoleResponse:
        role = await self._read_port.get_role(role_id)
        if role is None:
            raise EntityNotFoundError(
                "Không tìm thấy vai trò", details={"role_id": role_id}
            )
        return role


__all__ = ["GetRoleByIdQueryHandler"]
