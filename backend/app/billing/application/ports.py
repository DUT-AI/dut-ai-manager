"""Internal application ports implemented by ``billing`` infrastructure."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from app.billing.domain.entity import Invoice
from app.billing.schemas import (
    BillingSummaryDto,
    InvoiceResponseDto,
)


class InvoiceRepositoryPort(Protocol):
    async def add(self, invoice: Invoice) -> Invoice: ...

    async def update(self, invoice: Invoice) -> Invoice: ...

    async def get_by_id(self, invoice_id: int) -> Invoice | None: ...

    async def get_by_reference_code_for_update(
        self, reference_code: str
    ) -> Invoice | None: ...

    async def exists_by_transaction_id(self, transaction_id: str) -> bool: ...

    async def delete(self, invoice_id: int) -> bool: ...


class InvoiceReadPort(Protocol):
    async def list_my_invoices(self, user_id: int) -> list[InvoiceResponseDto]: ...

    async def list_invoices(
        self,
        *,
        user_id: int | None,
        team_id: int | None,
        fund_code: str | None,
        status: str | None,
        billing_period: date | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[InvoiceResponseDto], int]: ...

    async def get_invoice_by_id(
        self, invoice_id: int
    ) -> InvoiceResponseDto | None: ...

    async def get_billing_matrix(
        self,
        start_date: date,
        end_date: date,
        user_ids: list[int] | None,
    ) -> list[InvoiceResponseDto]: ...

    async def get_billing_summary(
        self,
        *,
        billing_period: date | None,
        team_id: int | None,
        fund_code: str | None,
        user_id: int | None,
    ) -> BillingSummaryDto: ...


class NotificationDedupPort(Protocol):
    async def exists(self, *, user_id: int, title: str, content: str) -> bool: ...


__all__ = [
    "InvoiceReadPort",
    "InvoiceRepositoryPort",
    "NotificationDedupPort",
]
