"""ListPermissionRequestsQueryHandler — paginated pure SQL projection."""

from __future__ import annotations

from app.permission_request.application.ports import PermissionRequestReadPort
from app.permission_request.contracts import PermissionRequestSummaryDto
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)


class ListPermissionRequestsQueryHandler:
    """Read paginated permission requests with server-side filters."""

    def __init__(self, read_port: PermissionRequestReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        status: PermissionStatus | None = None,
        category: PermissionCategory | None = None,
        user_id: int | None = None,
        month: int | None = None,
        year: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[PermissionRequestSummaryDto], int]:
        return await self._read_port.list_requests(
            status=status,
            category=category,
            user_id=user_id,
            month=month,
            year=year,
            page=page,
            page_size=page_size,
        )


__all__ = ["ListPermissionRequestsQueryHandler"]
