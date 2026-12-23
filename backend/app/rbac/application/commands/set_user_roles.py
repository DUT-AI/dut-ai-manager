from __future__ import annotations

from collections.abc import Sequence

from app.rbac.contracts import RbacAssignmentPort


class SetUserRolesCommandHandler:
    def __init__(self, assignment_port: RbacAssignmentPort) -> None:
        self._assignment_port = assignment_port

    async def execute(self, user_id: int, role_ids: Sequence[int]) -> bool:
        await self._assignment_port.set_user_roles(user_id, role_ids)
        return True


__all__ = ["SetUserRolesCommandHandler"]
