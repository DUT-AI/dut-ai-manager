"""GetBillingMatrixQueryHandler — invoices across a billing-period range."""

from __future__ import annotations

from datetime import date

from app.billing.application.ports import InvoiceReadPort
from app.billing.schemas import InvoiceResponseDto
from app.shared.domain.exceptions import ValidationDomainError


class GetBillingMatrixQueryHandler:
    def __init__(self, read_port: InvoiceReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        start_month: int,
        start_year: int,
        end_month: int,
        end_year: int,
        user_ids: list[int] | None = None,
    ) -> list[InvoiceResponseDto]:
        if not (1 <= start_month <= 12 and 1 <= end_month <= 12):
            raise ValidationDomainError("Invalid date range")
        if start_year <= 0 or end_year <= 0:
            raise ValidationDomainError("Invalid date range")
        start_date = date(year=start_year, month=start_month, day=1)
        end_date = date(year=end_year, month=end_month, day=1)
        if end_date < start_date:
            raise ValidationDomainError("Invalid date range")
        return await self._read_port.get_billing_matrix(
            start_date, end_date, user_ids or None
        )


__all__ = ["GetBillingMatrixQueryHandler"]
