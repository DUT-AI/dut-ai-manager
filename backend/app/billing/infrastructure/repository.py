"""Async SQL repository for the ``billing`` invoice aggregate."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.billing.application.ports import InvoiceRepositoryPort
from app.billing.domain.entity import Invoice
from app.billing.infrastructure.model import InvoiceItemModel, InvoiceModel
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ResourceConflictError,
)


class AsyncInvoiceRepository(InvoiceRepositoryPort):
    """Transactional repository bound to a request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, invoice: Invoice) -> Invoice:
        model = InvoiceModel.from_entity(invoice)
        self.session.add(model)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise ResourceConflictError(
                "Mã tham chiếu hoặc mã giao dịch hóa đơn đã tồn tại",
                details={"reference_code": invoice.reference_code},
            ) from exc
        if model.id is not None:
            invoice.assign_id(model.id)
            for item in invoice.items:
                item_model = InvoiceItemModel.from_entity(item)
                item_model.invoice_id = model.id
                self.session.add(item_model)
                await self.session.flush()
                if item_model.id is not None:
                    item.id = item_model.id
        return invoice

    async def update(self, invoice: Invoice) -> Invoice:
        if invoice.id is None:
            return await self.add(invoice)
        stmt = (
            select(InvoiceModel)
            .where(InvoiceModel.id == invoice.id)
            .options(selectinload(InvoiceModel.items))
        )
        model = (await self.session.scalars(stmt)).first()
        if model is None:
            raise EntityNotFoundError(
                "Hóa đơn không tồn tại", details={"invoice_id": invoice.id}
            )
        model.fund_code = invoice.fund_code
        model.team_id = invoice.team_id
        model.amount = invoice.amount
        model.status = invoice.status.value
        model.description = invoice.description
        model.reference_code = invoice.reference_code
        model.payment_method = invoice.payment_method
        model.transaction_id = invoice.transaction_id
        model.billing_period = invoice.billing_period
        model.updated_at = invoice.updated_at
        model.created_by = invoice.created_by
        model.updated_by = invoice.updated_by
        model.is_deleted = invoice.is_deleted
        await self.session.execute(
            delete(InvoiceItemModel).where(
                InvoiceItemModel.invoice_id == invoice.id
            )
        )
        for item in invoice.items:
            item_model = InvoiceItemModel.from_entity(item)
            item_model.invoice_id = invoice.id
            self.session.add(item_model)
            await self.session.flush()
            if item_model.id is not None:
                item.id = item_model.id
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise ResourceConflictError(
                "Mã tham chiếu hoặc mã giao dịch hóa đơn đã tồn tại",
                details={"reference_code": invoice.reference_code},
            ) from exc
        return invoice

    async def get_by_id(self, invoice_id: int) -> Invoice | None:
        stmt = (
            select(InvoiceModel)
            .where(InvoiceModel.id == invoice_id, InvoiceModel.is_deleted.is_(False))
            .options(selectinload(InvoiceModel.items))
        )
        model = (await self.session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def get_by_reference_code_for_update(
        self, reference_code: str
    ) -> Invoice | None:
        stmt = (
            select(InvoiceModel)
            .where(
                InvoiceModel.reference_code == reference_code,
                InvoiceModel.is_deleted.is_(False),
            )
            .with_for_update(of=InvoiceModel)
            .options(selectinload(InvoiceModel.items))
        )
        model = (await self.session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def exists_by_transaction_id(self, transaction_id: str) -> bool:
        stmt = select(InvoiceModel.id).where(
            InvoiceModel.transaction_id == transaction_id
        )
        stmt = stmt.limit(1)
        return (await self.session.scalar(stmt)) is not None

    async def delete(self, invoice_id: int) -> bool:
        model = await self.session.get(InvoiceModel, invoice_id)
        if model is None or model.is_deleted:
            return False
        model.is_deleted = True
        await self.session.flush()
        return True


__all__ = ["AsyncInvoiceRepository"]
