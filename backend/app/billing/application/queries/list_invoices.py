"""ListInvoicesQueryHandler — admin paginated invoice list."""

from __future__ import annotations

from datetime import date

from app.billing.application.ports import InvoiceReadPort
from app.billing.domain.entity import InvoiceStatus
from app.billing.schemas import InvoiceResponseDto


class ListInvoicesQueryHandler:
    def __init__(self, read_port: InvoiceReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        user_id: int | None = None,
        team_id: int | None = None,
        fund_code: str | None = None,
        status: InvoiceStatus | None = None,
        billing_period: date | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[InvoiceResponseDto], int]:
        return await self._read_port.list_invoices(
            user_id=user_id,
            team_id=team_id,
            fund_code=fund_code,
            status=status.value if status is not None else None,
            billing_period=billing_period,
            search=search,
            page=page,
            page_size=page_size,
        )


__all__ = ["ListInvoicesQueryHandler"]
