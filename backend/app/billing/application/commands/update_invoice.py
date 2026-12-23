"""UpdateInvoiceCommandHandler — edit invoice items and metadata."""

from __future__ import annotations

from app.billing.application.ports import InvoiceReadPort, InvoiceRepositoryPort
from app.billing.domain.entity import InvoiceItem, InvoiceItemType
from app.billing.schemas import InvoiceItemCreate, InvoiceResponseDto, InvoiceUpdate
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


def _build_items(items_data: list[InvoiceItemCreate]) -> list[InvoiceItem]:
    items: list[InvoiceItem] = []
    for item in items_data:
        amount = item.amount
        if item.item_type == InvoiceItemType.VIOLATION and amount <= 0:
            amount = 20000
        items.append(
            InvoiceItem(
                item_type=item.item_type,
                reference_id=item.reference_id,
                amount=amount,
                note=item.note or "",
            )
        )
    return items


class UpdateInvoiceCommandHandler:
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
        self, invoice_id: int, data: InvoiceUpdate, actor: AuthPrincipal
    ) -> InvoiceResponseDto:
        items = _build_items(data.items)
        total_amount = sum(item.amount for item in items)
        if total_amount <= 0:
            raise ValidationDomainError("Tổng số tiền hóa đơn phải lớn hơn 0")

        async with self._uow:
            invoice = await self._repository.get_by_id(invoice_id)
            if invoice is None:
                raise EntityNotFoundError(
                    "Hóa đơn không tồn tại", details={"invoice_id": invoice_id}
                )
            invoice.apply_update(
                fund_code=data.fund_code,
                team_id=data.team_id,
                items=items,
                description=data.description,
                status=data.status,
                actor_id=actor.actor_id,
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


__all__ = ["UpdateInvoiceCommandHandler"]
