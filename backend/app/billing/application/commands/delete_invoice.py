"""DeleteInvoiceCommandHandler — soft-delete unpaid invoices."""

from __future__ import annotations

from app.billing.application.ports import InvoiceRepositoryPort
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteInvoiceCommandHandler:
    def __init__(
        self,
        repository: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, invoice_id: int, actor: AuthPrincipal) -> bool:
        async with self._uow:
            invoice = await self._repository.get_by_id(invoice_id)
            if invoice is None:
                raise EntityNotFoundError(
                    "Không tìm thấy hóa đơn", details={"invoice_id": invoice_id}
                )
            invoice.mark_deleted(actor_id=actor.actor_id)
            deleted = await self._repository.delete(invoice_id)
            await self._uow.commit()
            return deleted


__all__ = ["DeleteInvoiceCommandHandler"]
