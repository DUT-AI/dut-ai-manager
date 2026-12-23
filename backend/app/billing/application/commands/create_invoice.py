"""CreateInvoiceCommandHandler — admin creates invoices for one/many users."""

from __future__ import annotations

import secrets
import string

from app.billing.application.ports import InvoiceReadPort, InvoiceRepositoryPort
from app.billing.domain.entity import Invoice, InvoiceItem, InvoiceItemType
from app.billing.schemas import (
    InvoiceCreate,
    InvoiceItemCreate,
    InvoiceResponseDto,
)
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


def _generate_reference_code(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return f"DUT{''.join(secrets.choice(alphabet) for _ in range(length))}"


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


class CreateInvoiceCommandHandler:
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
        self, data: InvoiceCreate, actor: AuthPrincipal
    ) -> list[InvoiceResponseDto]:
        target_uids = list(dict.fromkeys(data.user_ids))
        if not target_uids and data.user_id is not None:
            target_uids = [data.user_id]
        if not target_uids:
            raise ValidationDomainError("Vui lòng chọn ít nhất 1 thành viên")

        items = _build_items(data.items)
        total_amount = sum(item.amount for item in items)
        if total_amount <= 0:
            raise ValidationDomainError("Tổng số tiền hóa đơn phải lớn hơn 0")

        invoices: list[Invoice] = []
        for uid in target_uids:
            invoice = Invoice.create(
                user_id=uid,
                fund_code=data.fund_code,
                team_id=data.team_id,
                billing_period=data.billing_period,
                items=[
                    InvoiceItem(
                        item_type=item.item_type,
                        reference_id=item.reference_id,
                        amount=item.amount,
                        note=item.note,
                    )
                    for item in items
                ],
                reference_code=_generate_reference_code(),
                description=data.description,
                created_by=actor.actor_id,
            )
            invoices.append(invoice)

        async with self._uow:
            for invoice in invoices:
                await self._repository.add(invoice)
                self._uow.track(invoice, aggregate_type="billing")
            await self._uow.commit()

        result: list[InvoiceResponseDto] = []
        for invoice in invoices:
            if invoice.id is None:
                raise EntityNotFoundError("Không thể xác định ID hóa đơn vừa tạo")
            dto = await self._read_port.get_invoice_by_id(invoice.id)
            if dto is None:
                raise EntityNotFoundError(
                    "Không tìm thấy hóa đơn vừa tạo",
                    details={"invoice_id": invoice.id},
                )
            result.append(dto)
        return result


__all__ = ["CreateInvoiceCommandHandler"]
