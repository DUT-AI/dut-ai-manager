"""ListPermissionRequestsQueryHandler — paginated pure SQL projection."""

from __future__ import annotations

from app.permission_request.application.ports import PermissionRequestReadPort
from app.permission_request.contracts import PermissionRequestSummaryDto
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.user.contracts import UserQueryPort


class ListPermissionRequestsQueryHandler:
    """Read paginated permission requests with server-side filters."""

    def __init__(
        self,
        read_port: PermissionRequestReadPort,
        user_query: UserQueryPort | None = None,
    ) -> None:
        self._read_port = read_port
        self._user_query = user_query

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
        requests, total = await self._read_port.list_requests(
            status=status,
            category=category,
            user_id=user_id,
            month=month,
            year=year,
            page=page,
            page_size=page_size,
        )
        if self._user_query is None or not requests:
            return requests, total
        user_ids = list({request.user_id for request in requests})
        users = await self._user_query.get_summaries_by_ids(user_ids)
        enriched = [
            request.model_copy(update={"user": users.get(request.user_id)})
            for request in requests
        ]
        return enriched, total


__all__ = ["ListPermissionRequestsQueryHandler"]
