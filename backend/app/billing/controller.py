"""Thin async FastAPI router for the ``billing`` module."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, Header, Query, status

from app.billing.application.commands import (
    CreateInvoiceCommandHandler,
    DeleteInvoiceCommandHandler,
    GenerateViolationInvoicesCommandHandler,
    ProcessSePayWebhookCommandHandler,
    UpdateInvoiceCommandHandler,
    UpdateInvoiceStatusCommandHandler,
)
from app.billing.application.queries import (
    GetBillingMatrixQueryHandler,
    GetBillingSummaryQueryHandler,
    GetInvoiceByIdQueryHandler,
    ListInvoicesQueryHandler,
    ListMyInvoicesQueryHandler,
)
from app.billing.domain.entity import InvoiceStatus
from app.billing.schemas import (
    BillingSummaryDto,
    InvoiceCreate,
    InvoiceResponseDto,
    InvoiceStatusUpdate,
    InvoiceUpdate,
    MonthlyInvoiceCreate,
    MonthlyInvoicePreviewDto,
    SePayWebhookPayload,
)
from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import BillingPermission
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta

router = APIRouter(prefix="/billing", tags=["Billing"])

RequireBillingRead = Annotated[
    CurrentUser, Depends(PermissionChecker(BillingPermission.READ))
]
RequireBillingCreate = Annotated[
    CurrentUser, Depends(PermissionChecker(BillingPermission.CREATE))
]
RequireBillingUpdate = Annotated[
    CurrentUser, Depends(PermissionChecker(BillingPermission.UPDATE))
]
RequireBillingDelete = Annotated[
    CurrentUser, Depends(PermissionChecker(BillingPermission.DELETE))
]


@router.post(
    "",
    response_model=ApiResponse[list[InvoiceResponseDto]],
    status_code=status.HTTP_201_CREATED,
)
@inject
async def create_invoice(
    data: InvoiceCreate,
    handler: FromDishka[CreateInvoiceCommandHandler],
    current_user: RequireBillingCreate,
):
    invoices = await handler.execute(data, current_user)
    return ApiResponse.created(data=invoices)


@router.put("/{invoice_id}", response_model=ApiResponse[InvoiceResponseDto])
@inject
async def update_invoice(
    invoice_id: int,
    data: InvoiceUpdate,
    handler: FromDishka[UpdateInvoiceCommandHandler],
    current_user: RequireBillingUpdate,
):
    invoice = await handler.execute(invoice_id, data, current_user)
    return ApiResponse.success(data=invoice)


@router.patch(
    "/{invoice_id}/status", response_model=ApiResponse[InvoiceResponseDto]
)
@inject
async def update_invoice_status(
    invoice_id: int,
    data: InvoiceStatusUpdate,
    handler: FromDishka[UpdateInvoiceStatusCommandHandler],
    current_user: RequireBillingUpdate,
):
    invoice = await handler.execute(invoice_id, data, current_user)
    return ApiResponse.success(data=invoice)


@router.post(
    "/generate",
    response_model=ApiResponse[MonthlyInvoicePreviewDto | list[InvoiceResponseDto]],
)
@inject
async def generate_monthly_invoices(
    data: MonthlyInvoiceCreate,
    handler: FromDishka[GenerateViolationInvoicesCommandHandler],
    current_user: RequireBillingCreate,
):
    result = await handler.execute(data, current_user)
    if not data.execute:
        return ApiResponse.success(data=result.preview)
    return ApiResponse.created(data=result.invoices)


@router.get("/me", response_model=ApiResponse[list[InvoiceResponseDto]])
@inject
async def get_my_invoices(
    handler: FromDishka[ListMyInvoicesQueryHandler],
    current_user: CurrentUser,
):
    invoices = await handler.execute(current_user)
    return ApiResponse.success(data=invoices)


@router.get("", response_model=ApiResponse[list[InvoiceResponseDto]])
@inject
async def list_invoices(
    handler: FromDishka[ListInvoicesQueryHandler],
    _current_user: RequireBillingRead,
    pagination: Annotated[PaginationParams, Depends()],
    user_id: int | None = Query(default=None),
    team_id: int | None = Query(default=None),
    fund_code: str | None = Query(default=None),
    bill_status: InvoiceStatus | None = Query(default=None),
    billing_period: date | None = Query(default=None),
    search: str | None = Query(default=None),
):
    invoices, total = await handler.execute(
        user_id=user_id,
        team_id=team_id,
        fund_code=fund_code,
        status=bill_status,
        billing_period=billing_period,
        search=search,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    meta = PaginationMeta.create(
        page=pagination.page,
        page_size=pagination.page_size,
        total=total,
    )
    return ApiResponse.success(data=invoices, pagination=meta)


@router.get("/report/matrix", response_model=ApiResponse[list[InvoiceResponseDto]])
@inject
async def get_matrix_report(
    handler: FromDishka[GetBillingMatrixQueryHandler],
    _current_user: RequireBillingRead,
    start_month: int = Query(...),
    start_year: int = Query(...),
    end_month: int = Query(...),
    end_year: int = Query(...),
    user_ids: list[int] = Query(default=[]),
):
    invoices = await handler.execute(
        start_month=start_month,
        start_year=start_year,
        end_month=end_month,
        end_year=end_year,
        user_ids=user_ids or None,
    )
    return ApiResponse.success(data=invoices)


@router.get("/summary", response_model=ApiResponse[BillingSummaryDto])
@inject
async def get_billing_summary(
    handler: FromDishka[GetBillingSummaryQueryHandler],
    _current_user: RequireBillingRead,
    user_id: int | None = Query(default=None),
    team_id: int | None = Query(default=None),
    fund_code: str | None = Query(default=None),
    billing_period: date | None = Query(default=None),
):
    summary = await handler.execute(
        billing_period=billing_period,
        team_id=team_id,
        fund_code=fund_code,
        user_id=user_id,
    )
    return ApiResponse.success(data=summary)


@router.get("/{invoice_id}", response_model=ApiResponse[InvoiceResponseDto])
@inject
async def get_invoice_details(
    invoice_id: int,
    handler: FromDishka[GetInvoiceByIdQueryHandler],
    _current_user: RequireBillingRead,
):
    invoice = await handler.execute(invoice_id)
    return ApiResponse.success(data=invoice)


@router.post("/webhook/sepay")
@inject
async def sepay_webhook(
    payload: SePayWebhookPayload,
    handler: FromDishka[ProcessSePayWebhookCommandHandler],
    authorization: Annotated[str | None, Header()] = None,
):
    auth_token: str | None = None
    if authorization and authorization.startswith("Apikey "):
        auth_token = authorization.split(" ", 1)[1]
    success = await handler.execute(payload, auth_token)
    if success:
        return {"success": True}
    return {
        "success": False,
        "message": "Transaction not matched or already processed",
    }


@router.delete("/{invoice_id}", response_model=ApiResponse[bool])
@inject
async def delete_invoice(
    invoice_id: int,
    handler: FromDishka[DeleteInvoiceCommandHandler],
    current_user: RequireBillingDelete,
):
    success = await handler.execute(invoice_id, current_user)
    return ApiResponse.success(data=success)


__all__ = ["router"]
