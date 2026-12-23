"""GetBillingSummaryQueryHandler — total/paid/unpaid invoice totals."""

from __future__ import annotations

from datetime import date

from app.billing.application.ports import InvoiceReadPort
from app.billing.schemas import BillingSummaryDto


class GetBillingSummaryQueryHandler:
    def __init__(self, read_port: InvoiceReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        billing_period: date | None = None,
        team_id: int | None = None,
        fund_code: str | None = None,
        user_id: int | None = None,
    ) -> BillingSummaryDto:
        return await self._read_port.get_billing_summary(
            billing_period=billing_period,
            team_id=team_id,
            fund_code=fund_code,
            user_id=user_id,
        )


__all__ = ["GetBillingSummaryQueryHandler"]
