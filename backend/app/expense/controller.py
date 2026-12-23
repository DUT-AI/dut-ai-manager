"""Thin async FastAPI router for the ``expense`` module."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, Query, status

from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import ExpensePermission
from app.expense.application.commands import (
    CreateExpenseCommandHandler,
    DeleteExpenseCommandHandler,
    UpdateExpenseCommandHandler,
    UpdateExpenseStatusCommandHandler,
)
from app.expense.application.queries import (
    GetExpenseByIdQueryHandler,
    GetExpenseSummaryQueryHandler,
    ListExpensesQueryHandler,
)
from app.expense.domain.entity import ExpenseStatus
from app.expense.schemas import (
    ExpenseInvoiceCreate,
    ExpenseInvoiceStatusUpdate,
    ExpenseInvoiceUpdate,
    ExpenseResponseDto,
    ExpenseSummaryResponseDto,
)
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta

router = APIRouter(prefix="/expenses", tags=["Expenses"])

RequireExpenseRead = Annotated[
    CurrentUser, Depends(PermissionChecker(ExpensePermission.READ))
]
RequireExpenseCreate = Annotated[
    CurrentUser, Depends(PermissionChecker(ExpensePermission.CREATE))
]
RequireExpenseUpdate = Annotated[
    CurrentUser, Depends(PermissionChecker(ExpensePermission.UPDATE))
]
RequireExpenseDelete = Annotated[
    CurrentUser, Depends(PermissionChecker(ExpensePermission.DELETE))
]


@router.get("/summary", response_model=ApiResponse[ExpenseSummaryResponseDto])
@inject
async def get_expense_summary(
    handler: FromDishka[GetExpenseSummaryQueryHandler],
    _current_user: RequireExpenseRead,
    month: int | None = Query(None, ge=1, le=12),
    year: int | None = Query(None, ge=2000, le=2100),
    spender_id: int | None = Query(None),
    team_id: int | None = Query(None),
    fund_code: str | None = Query(None),
):
    summary = await handler.execute(
        month=month,
        year=year,
        spender_id=spender_id,
        team_id=team_id,
        fund_code=fund_code,
    )
    return ApiResponse.success(data=summary)


@router.get("", response_model=ApiResponse[list[ExpenseResponseDto]])
@inject
async def list_expenses(
    handler: FromDishka[ListExpensesQueryHandler],
    _current_user: RequireExpenseRead,
    pagination: Annotated[PaginationParams, Depends()],
    month: int | None = Query(None, ge=1, le=12),
    year: int | None = Query(None, ge=2000, le=2100),
    expense_status: ExpenseStatus | None = Query(None, alias="status"),
    spender_id: int | None = Query(None),
    team_id: int | None = Query(None),
    fund_code: str | None = Query(None),
    search: str | None = Query(None),
):
    expenses, total = await handler.execute(
        month=month,
        year=year,
        status=expense_status,
        spender_id=spender_id,
        team_id=team_id,
        fund_code=fund_code,
        search=search,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    meta = PaginationMeta.create(
        page=pagination.page,
        page_size=pagination.page_size,
        total=total,
    )
    return ApiResponse.success(data=expenses, pagination=meta)


@router.post(
    "", response_model=ApiResponse[ExpenseResponseDto],
    status_code=status.HTTP_201_CREATED,
)
@inject
async def create_expense(
    data: ExpenseInvoiceCreate,
    handler: FromDishka[CreateExpenseCommandHandler],
    current_user: RequireExpenseCreate,
):
    expense = await handler.execute(data, current_user)
    return ApiResponse.created(data=expense)


@router.get("/{expense_id}", response_model=ApiResponse[ExpenseResponseDto])
@inject
async def get_expense_by_id(
    expense_id: str,
    handler: FromDishka[GetExpenseByIdQueryHandler],
    _current_user: RequireExpenseRead,
):
    expense = await handler.execute(expense_id)
    return ApiResponse.success(data=expense)


@router.put("/{expense_id}", response_model=ApiResponse[ExpenseResponseDto])
@inject
async def update_expense(
    expense_id: str,
    data: ExpenseInvoiceUpdate,
    handler: FromDishka[UpdateExpenseCommandHandler],
    current_user: RequireExpenseUpdate,
):
    expense = await handler.execute(expense_id, data, current_user)
    return ApiResponse.success(data=expense)


@router.patch(
    "/{expense_id}/status", response_model=ApiResponse[ExpenseResponseDto]
)
@inject
async def update_expense_status(
    expense_id: str,
    data: ExpenseInvoiceStatusUpdate,
    handler: FromDishka[UpdateExpenseStatusCommandHandler],
    current_user: RequireExpenseUpdate,
):
    expense = await handler.execute(expense_id, data, current_user)
    return ApiResponse.success(data=expense)


@router.delete("/{expense_id}", response_model=ApiResponse[bool])
@inject
async def delete_expense(
    expense_id: str,
    handler: FromDishka[DeleteExpenseCommandHandler],
    current_user: RequireExpenseDelete,
):
    result = await handler.execute(expense_id, current_user)
    return ApiResponse.success(data=result)


__all__ = ["router"]
