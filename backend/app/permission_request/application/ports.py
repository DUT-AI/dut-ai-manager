"""Internal application ports implemented by ``permission_request`` infrastructure."""

from __future__ import annotations

from typing import Protocol

from app.permission_request.contracts import PermissionRequestSummaryDto
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.permission_request.schemas import PermissionRequestDetailDto


class PermissionRequestRepositoryPort(Protocol):
    async def add(self, request: PermissionRequest) -> PermissionRequest: ...

    async def update(self, request: PermissionRequest) -> PermissionRequest: ...

    async def get_by_id(self, request_id: int) -> PermissionRequest | None: ...

    async def get_by_id_for_update(
        self, request_id: int
    ) -> PermissionRequest | None: ...

    async def exists_active_meeting_request(
        self,
        user_id: int,
        meeting_id: int,
        exclude_request_id: int | None = None,
    ) -> bool: ...


class PermissionRequestReadPort(Protocol):
    async def list_requests(
        self,
        *,
        status: PermissionStatus | None,
        category: PermissionCategory | None,
        user_id: int | None,
        month: int | None,
        year: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[PermissionRequestSummaryDto], int]: ...

    async def get_request_detail(
        self, request_id: int
    ) -> PermissionRequestDetailDto | None: ...


__all__ = ["PermissionRequestReadPort", "PermissionRequestRepositoryPort"]
