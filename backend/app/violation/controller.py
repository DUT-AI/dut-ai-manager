"""Thin FastAPI router for the ``violation`` module (API v2)."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from app.core.deps import CurrentUser, hasPermission
from app.core.permissions import ViolationPermission
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta
from app.violation.application.commands import (
    BulkWaiveViolationsCommandHandler,
    CreateViolationChargeCommandHandler,
    WaiveViolationCommandHandler,
)
from app.violation.application.dtos import (
    BulkWaiveRequest,
    ViolationChargeCreate,
    ViolationWaiveRequest,
)
from app.violation.application.queries import (
    GetUserViolationBalanceQueryHandler,
    GetViolationSummaryQueryHandler,
    ListViolationsQueryHandler,
)
from app.violation.contracts import (
    UserViolationBalanceDto,
    ViolationChargeStatusLiteral,
    ViolationLedgerEntryDto,
    ViolationSummaryDto,
)
from app.violation.domain.constants import ViolationEntryType
from app.violation.schemas import (
    BulkWaiveSchema,
    ViolationChargeCreateSchema,
    ViolationWaiveSchema,
)

router = APIRouter(prefix="/violations", tags=["violations"])


@router.get("", response_model=ApiResponse[list[ViolationLedgerEntryDto]])
@inject
async def list_violations(
    handler: FromDishka[ListViolationsQueryHandler],
    _current_user: Annotated[
        CurrentUser, hasPermission(ViolationPermission.READ)
    ],
    pagination: Annotated[PaginationParams, Depends()],
    user_id: int | None = None,
    entry_type: ViolationEntryType | None = None,
    status: ViolationChargeStatusLiteral | None = None,
    month: int | None = None,
    year: int | None = None,
):
    """Lấy danh sách vi phạm phân trang."""
    items, total = await handler.execute(
        user_id=user_id,
        entry_type=entry_type,
        status=status,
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
        message="Lấy danh sách vi phạm thành công",
        pagination=meta,
    )


@router.get("/summary", response_model=ApiResponse[ViolationSummaryDto])
@inject
async def get_violation_summary(
    handler: FromDishka[GetViolationSummaryQueryHandler],
    _current_user: Annotated[
        CurrentUser, hasPermission(ViolationPermission.READ)
    ],
    user_id: int | None = None,
    month: int | None = None,
    year: int | None = None,
):
    """Lấy thống kê tổng hợp vi phạm theo bộ lọc hiện tại."""
    summary = await handler.execute(
        user_id=user_id,
        month=month,
        year=year,
    )
    return ApiResponse.success(
        data=summary,
        message="Lấy thống kê vi phạm thành công",
    )


@router.get(
    "/balance/{user_id}",
    response_model=ApiResponse[UserViolationBalanceDto],
)
@inject
async def get_user_violation_balance(
    user_id: int,
    handler: FromDishka[GetUserViolationBalanceQueryHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(ViolationPermission.READ)
    ],
    month: int | None = None,
    year: int | None = None,
):
    """Lấy số dư vi phạm hiệu lực của một người dùng."""
    balance = await handler.execute(
        current_user, user_id, month=month, year=year
    )
    return ApiResponse.success(
        data=balance, message="Lấy số dư vi phạm thành công"
    )


@router.post(
    "",
    response_model=ApiResponse[list[ViolationLedgerEntryDto]],
    status_code=201,
)
@inject
async def create_violation_charge(
    body: ViolationChargeCreateSchema,
    handler: FromDishka[CreateViolationChargeCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(ViolationPermission.CREATE)
    ],
):
    """Tạo bút toán CHARGE (+1) thủ công cho danh sách người dùng."""
    data = ViolationChargeCreate(
        user_ids=body.user_ids,
        reason=body.reason,
        occurred_at=body.occurred_at,
    )
    result = await handler.execute(data, current_user)
    return ApiResponse.success(
        data=result,
        message="Tạo bút toán vi phạm thành công",
        status_code=201,
    )


@router.post(
    "/bulk-waive",
    response_model=ApiResponse[list[ViolationLedgerEntryDto]],
)
@inject
async def bulk_waive_violations(
    body: BulkWaiveSchema,
    handler: FromDishka[BulkWaiveViolationsCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(ViolationPermission.UPDATE)
    ],
):
    """Gỡ phạt hàng loạt bằng bút toán WAIVER (-1)."""
    data = BulkWaiveRequest(entry_ids=body.entry_ids, reason=body.reason)
    result = await handler.execute(data, current_user)
    return ApiResponse.success(
        data=result, message="Gỡ phạt vi phạm hàng loạt thành công"
    )


@router.post(
    "/{entry_id}/waive",
    response_model=ApiResponse[ViolationLedgerEntryDto],
)
@inject
async def waive_violation(
    entry_id: int,
    body: ViolationWaiveSchema,
    handler: FromDishka[WaiveViolationCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(ViolationPermission.UPDATE)
    ],
):
    """Ghi bút toán đối ứng WAIVER (-1) cho một CHARGE."""
    data = ViolationWaiveRequest(reason=body.reason)
    result = await handler.execute(entry_id, data, current_user)
    return ApiResponse.success(
        data=result, message="Gỡ phạt vi phạm thành công"
    )


__all__ = ["router"]
