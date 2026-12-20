"""Thin FastAPI router for the ``bonus_point`` module (API v2)."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from app.bonus_point.application.commands import (
    AwardBonusPointsCommandHandler,
    CalculateActivityPointsCommandHandler,
    ReverseBonusPointCommandHandler,
)
from app.bonus_point.application.dtos import (
    BonusAwardCreate,
    BonusReverseRequest,
    CalculateActivityRequest,
)
from app.bonus_point.application.queries import (
    GetUserBonusBalanceQueryHandler,
    ListBonusPointsQueryHandler,
)
from app.bonus_point.contracts import (
    BonusAwardStatusLiteral,
    BonusLedgerEntryDto,
    UserBonusBalanceDto,
)
from app.bonus_point.domain.value_objects import BonusEntryType
from app.core.deps import CurrentUser, hasPermission
from app.core.permissions import BonusPointPermission
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta

router = APIRouter(prefix="/bonus-points", tags=["bonus-points"])


@router.get("", response_model=ApiResponse[list[BonusLedgerEntryDto]])
@inject
async def list_bonus_points(
    handler: FromDishka[ListBonusPointsQueryHandler],
    _current_user: Annotated[
        CurrentUser, hasPermission(BonusPointPermission.READ)
    ],
    pagination: Annotated[PaginationParams, Depends()],
    user_id: int | None = None,
    entry_type: BonusEntryType | None = None,
    status: BonusAwardStatusLiteral | None = None,
    month: int | None = None,
    year: int | None = None,
):
    """Lấy danh sách bút toán sổ cái điểm thưởng phân trang."""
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
        message="Lấy danh sách sổ cái điểm thưởng thành công",
        pagination=meta,
    )


@router.get(
    "/balance/{user_id}", response_model=ApiResponse[UserBonusBalanceDto]
)
@inject
async def get_user_bonus_balance(
    user_id: int,
    handler: FromDishka[GetUserBonusBalanceQueryHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(BonusPointPermission.READ)
    ],
    month: int | None = None,
    year: int | None = None,
):
    """Lấy tổng điểm thưởng ròng của một người dùng."""
    balance = await handler.execute(
        current_user, user_id, month=month, year=year
    )
    return ApiResponse.success(
        data=balance, message="Lấy số dư điểm thưởng thành công"
    )


@router.post(
    "",
    response_model=ApiResponse[list[BonusLedgerEntryDto]],
    status_code=201,
)
@inject
async def award_bonus_points(
    body: BonusAwardCreate,
    handler: FromDishka[AwardBonusPointsCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(BonusPointPermission.CREATE)
    ],
):
    """Ghi bút toán AWARD (+points) cho danh sách người dùng."""
    result = await handler.execute(body, current_user)
    return ApiResponse.success(
        data=result,
        message="Cộng điểm thưởng thành công",
        status_code=201,
    )


@router.post(
    "/calculate-activity",
    response_model=ApiResponse[list[BonusLedgerEntryDto]],
)
@inject
async def calculate_activity_points(
    body: CalculateActivityRequest,
    handler: FromDishka[CalculateActivityPointsCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(BonusPointPermission.CREATE)
    ],
):
    """Tính và cộng điểm hoạt động định kỳ bằng bút toán AWARD."""
    result = await handler.execute(body, current_user)
    return ApiResponse.success(
        data=result, message="Tính điểm hoạt động thành công"
    )


@router.post(
    "/{entry_id}/reverse",
    response_model=ApiResponse[BonusLedgerEntryDto],
)
@inject
async def reverse_bonus_point(
    entry_id: int,
    body: BonusReverseRequest,
    handler: FromDishka[ReverseBonusPointCommandHandler],
    current_user: Annotated[
        CurrentUser, hasPermission(BonusPointPermission.UPDATE)
    ],
):
    """Ghi bút toán đối ứng REVERSAL (-points) cho một AWARD."""
    result = await handler.execute(entry_id, body, current_user)
    return ApiResponse.success(
        data=result, message="Hoàn tác điểm thưởng thành công"
    )


__all__ = ["router"]
