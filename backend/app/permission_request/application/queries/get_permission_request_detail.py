"""GetPermissionRequestDetailQueryHandler — pure SQL detail projection."""

from __future__ import annotations

from app.permission_request.application.ports import PermissionRequestReadPort
from app.permission_request.schemas import PermissionRequestDetailDto
from app.shared.domain.exceptions import EntityNotFoundError


class GetPermissionRequestDetailQueryHandler:
    """Read one permission request detail."""

    def __init__(self, read_port: PermissionRequestReadPort) -> None:
        self._read_port = read_port

    async def execute(self, request_id: int) -> PermissionRequestDetailDto:
        detail = await self._read_port.get_request_detail(request_id)
        if detail is None:
            raise EntityNotFoundError(
                "Không tìm thấy đơn xin phép",
                details={"request_id": request_id},
            )
        return detail


__all__ = ["GetPermissionRequestDetailQueryHandler"]
