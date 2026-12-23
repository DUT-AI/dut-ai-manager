"""Thin FastAPI router for the ``permission_request`` module (API v2)."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from app.core.deps import CurrentUser, hasPermission
from app.core.permissions import PermissionRequestPermission
from app.permission_request.application.commands import (
    ApprovePermissionRequestCommandHandler,
    CancelPermissionRequestCommandHandler,
    RejectPermissionRequestCommandHandler,
    SubmitPermissionRequestCommandHandler,
)
from app.permission_request.application.queries import (
    GetPermissionRequestDetailQueryHandler,
    ListPermissionRequestsQueryHandler,
)
from app.permission_request.contracts import PermissionRequestSummaryDto
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.permission_request.schemas import (
    PermissionRequestApproveRequest,
    PermissionRequestCancelRequest,
    PermissionRequestDetailDto,
    PermissionRequestRejectRequest,
    PermissionRequestSubmitRequest,
)
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta

router = APIRouter(prefix="/permissions", tags=["Permissions"])


@router.get("", response_model=ApiResponse[list[PermissionRequestSummaryDto]])
@inject
async def list_permission_requests(
    handler: FromDishka[ListPermissionRequestsQueryHandler],
    _current_user: Annotated[
        CurrentUser, hasPermission(PermissionRequestPermission.READ)
    ],
    pagination: Annotated[PaginationParams, Depends()],
    status: PermissionStatus | None = None,
    category: PermissionCategory | None = None,
    user_id: int | None = None,
    month: int | None = None,
    year: int | None = None,
):
    """Lấy danh sách đơn xin phép phân trang."""
    items, total = await handler.execute(
        status=status,
        category=category,
        user_id=user_id,
        month=month,
        year=year,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    meta = PaginationMeta.create(
        page=pagination.page, page_size=pagination.page_size, total=total
    )
    return ApiResponse.success(
        data=items,
        message="Lấy danh sách đơn xin phép thành công",
        pagination=meta,
    )


@router.get(
    "/{request_id}", response_model=ApiResponse[PermissionRequestDetailDto]
)
@inject
async def get_permission_request_detail(
    request_id: int,
    handler: FromDishka[GetPermissionRequestDetailQueryHandler],
    _current_user: Annotated[
        CurrentUser, hasPermission(PermissionRequestPermission.READ)
    ],
):
    """Lấy chi tiết một đơn xin phép."""
    detail = await handler.execute(request_id)
    return ApiResponse.success(
        data=detail, message="Lấy chi tiết đơn xin phép thành công"
    )


@router.post(
    "", response_model=ApiResponse[PermissionRequestDetailDto], status_code=201
)
@inject
async def submit_permission_request(
    body: PermissionRequestSubmitRequest,
    handler: FromDishka[SubmitPermissionRequestCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(PermissionRequestPermission.CREATE)
    ],
):
    """Gửi đơn xin phép mới."""
    detail = await handler.execute(body, current_user)
    return ApiResponse.success(
        data=detail,
        message="Tạo đơn xin phép thành công",
        status_code=201,
    )


@router.post(
    "/{request_id}/approve",
    response_model=ApiResponse[PermissionRequestDetailDto],
)
@inject
async def approve_permission_request(
    request_id: int,
    body: PermissionRequestApproveRequest,
    handler: FromDishka[ApprovePermissionRequestCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(PermissionRequestPermission.MANAGE)
    ],
):
    """Quản trị viên duyệt đơn SUBMITTED -> APPROVED."""
    detail = await handler.execute(request_id, body, current_user)
    return ApiResponse.success(
        data=detail, message="Duyệt đơn xin phép thành công"
    )


@router.post(
    "/{request_id}/reject",
    response_model=ApiResponse[PermissionRequestDetailDto],
)
@inject
async def reject_permission_request(
    request_id: int,
    body: PermissionRequestRejectRequest,
    handler: FromDishka[RejectPermissionRequestCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(PermissionRequestPermission.MANAGE)
    ],
):
    """Quản trị viên từ chối đơn SUBMITTED -> REJECTED."""
    detail = await handler.execute(request_id, body, current_user)
    return ApiResponse.success(
        data=detail, message="Từ chối đơn xin phép thành công"
    )


@router.post(
    "/{request_id}/cancel",
    response_model=ApiResponse[PermissionRequestDetailDto],
)
@inject
async def cancel_permission_request(
    request_id: int,
    body: PermissionRequestCancelRequest,
    handler: FromDishka[CancelPermissionRequestCommandHandler],
    current_user: CurrentUser,
):
    """Hủy đơn SUBMITTED/APPROVED -> CANCELLED và hoàn tác facade."""
    detail = await handler.execute(request_id, body, current_user)
    return ApiResponse.success(
        data=detail, message="Hủy đơn xin phép thành công"
    )


__all__ = ["router"]
