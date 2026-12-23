"""GetInvoiceByIdQueryHandler — detail projection for one invoice."""

from __future__ import annotations

from app.billing.application.ports import InvoiceReadPort
from app.billing.schemas import InvoiceResponseDto
from app.shared.domain.exceptions import EntityNotFoundError


class GetInvoiceByIdQueryHandler:
    def __init__(self, read_port: InvoiceReadPort) -> None:
        self._read_port = read_port

    async def execute(self, invoice_id: int) -> InvoiceResponseDto:
        dto = await self._read_port.get_invoice_by_id(invoice_id)
        if dto is None:
            raise EntityNotFoundError(
                "Invoice not found", details={"invoice_id": invoice_id}
            )
        return dto


__all__ = ["GetInvoiceByIdQueryHandler"]
