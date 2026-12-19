"""Isolated billing ORM models — no cross-module relationships/imports."""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.billing.domain.entity import (
    FundCode,
    Invoice,
    InvoiceItem,
    InvoiceItemType,
    InvoiceStatus,
)
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
    SQLAlchemyTimestampMixin,
)


class InvoiceModel(SQLAlchemyTimestampMixin, Base):
    """ORM mapping for ``invoices`` (keeps legacy ``is_deleted`` column)."""

    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    fund_code: Mapped[str] = mapped_column(
        String(50), default=FundCode.DUT_AI.value, index=True, nullable=False
    )
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id"), index=True, nullable=True, default=None
    )
    amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(
        String(50), default=InvoiceStatus.PENDING.value, index=True
    )
    description: Mapped[str | None] = mapped_column(String(500), default=None)
    reference_code: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    payment_method: Mapped[str] = mapped_column(String(50), default="sepay")
    transaction_id: Mapped[str | None] = mapped_column(
        String(255), unique=True, index=True, default=None
    )
    billing_period: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    items: Mapped[list[InvoiceItemModel]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
    )

    def to_entity(self) -> Invoice:
        status = InvoiceStatus(self.status)
        return Invoice(
            id=self.id,
            user_id=self.user_id,
            fund_code=self.fund_code,
            team_id=self.team_id,
            amount=self.amount,
            status=status,
            description=self.description,
            reference_code=self.reference_code,
            payment_method=self.payment_method,
            transaction_id=self.transaction_id,
            billing_period=self.billing_period,
            paid_at=self.updated_at if status == InvoiceStatus.PAID else None,
            items=[item.to_entity() for item in self.items],
            created_at=self.created_at,
            updated_at=self.updated_at,
            created_by=self.created_by,
            updated_by=self.updated_by,
            is_deleted=self.is_deleted,
        )

    @classmethod
    def from_entity(cls, entity: Invoice) -> InvoiceModel:
        return cls(
            id=entity.id,
            user_id=entity.user_id,
            fund_code=entity.fund_code,
            team_id=entity.team_id,
            amount=entity.amount,
            status=entity.status.value,
            description=entity.description,
            reference_code=entity.reference_code,
            payment_method=entity.payment_method,
            transaction_id=entity.transaction_id,
            billing_period=entity.billing_period,
            created_at=entity.created_at or datetime.now(UTC),
            updated_at=entity.updated_at or datetime.now(UTC),
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            is_deleted=entity.is_deleted,
        )


class InvoiceItemModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``invoice_items`` (no soft-delete column)."""

    __tablename__ = "invoice_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), index=True)
    item_type: Mapped[str] = mapped_column(String(50))
    reference_id: Mapped[int | None] = mapped_column(Integer, default=None)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str | None] = mapped_column(String(500), default=None)

    invoice: Mapped[InvoiceModel | None] = relationship(back_populates="items")

    def to_entity(self) -> InvoiceItem:
        return InvoiceItem(
            id=self.id,
            invoice_id=self.invoice_id,
            item_type=InvoiceItemType(self.item_type),
            reference_id=self.reference_id,
            amount=self.amount,
            note=self.note,
            created_at=self.created_at,
            updated_at=self.updated_at,
            created_by=self.created_by,
            updated_by=self.updated_by,
        )

    @classmethod
    def from_entity(cls, entity: InvoiceItem) -> InvoiceItemModel:
        return cls(
            id=entity.id,
            invoice_id=entity.invoice_id,
            item_type=entity.item_type.value,
            reference_id=entity.reference_id,
            amount=entity.amount,
            note=entity.note,
            created_at=entity.created_at or datetime.now(UTC),
            updated_at=entity.updated_at or datetime.now(UTC),
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )


__all__ = ["InvoiceItemModel", "InvoiceModel"]
