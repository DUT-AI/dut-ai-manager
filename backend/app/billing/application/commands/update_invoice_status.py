"""UpdateInvoiceStatusCommandHandler — manual payment status transition."""

from __future__ import annotations

from datetime import UTC, datetime

from app.billing.application.ports import InvoiceReadPort, InvoiceRepositoryPort
from app.billing.domain.entity import InvoiceStatus
from app.billing.schemas import InvoiceResponseDto, InvoiceStatusUpdate
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class UpdateInvoiceStatusCommandHandler:
    def __init__(
        self,
        repository: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
        read_port: InvoiceReadPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._read_port = read_port

    async def execute(
        self, invoice_id: int, data: InvoiceStatusUpdate, actor: AuthPrincipal
    ) -> InvoiceResponseDto:
        async with self._uow:
            invoice = await self._repository.get_by_id(invoice_id)
            if invoice is None:
                raise EntityNotFoundError(
                    "Hóa đơn không tồn tại", details={"invoice_id": invoice_id}
                )
            if data.status == InvoiceStatus.PAID:
                transaction_id = invoice.transaction_id or (
                    f"MANUAL_{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
                )
                invoice.mark_paid(
                    transaction_id,
                    datetime.now(UTC),
                    actor_id=actor.actor_id,
                )
            else:
                invoice.apply_update(
                    status=data.status, actor_id=actor.actor_id
                )
            await self._repository.update(invoice)
            self._uow.track(invoice, aggregate_type="billing")
            await self._uow.commit()

        dto = await self._read_port.get_invoice_by_id(invoice_id)
        if dto is None:
            raise EntityNotFoundError(
                "Không tìm thấy hóa đơn", details={"invoice_id": invoice_id}
            )
        return dto


__all__ = ["UpdateInvoiceStatusCommandHandler"]
