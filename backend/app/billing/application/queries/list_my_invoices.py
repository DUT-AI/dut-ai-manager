"""ListMyInvoicesQueryHandler — current user's invoices."""

from __future__ import annotations

from app.billing.application.ports import InvoiceReadPort
from app.billing.schemas import InvoiceResponseDto
from app.core.principal import AuthPrincipal


class ListMyInvoicesQueryHandler:
    def __init__(self, read_port: InvoiceReadPort) -> None:
        self._read_port = read_port

    async def execute(self, actor: AuthPrincipal) -> list[InvoiceResponseDto]:
        return await self._read_port.list_my_invoices(actor.user_id)


__all__ = ["ListMyInvoicesQueryHandler"]
