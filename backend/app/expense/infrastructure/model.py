"""Isolated expense ORM model — no cross-module relationships/imports."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import uuid4

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.expense.domain.entity import Expense, ExpenseStatus
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyTimestampMixin,
)


class ExpenseModel(SQLAlchemyTimestampMixin, Base):
    """ORM mapping for ``outgoing_invoices`` (keeps legacy ``is_deleted``)."""

    __tablename__ = "outgoing_invoices"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    expense_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    spender_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    fund_code: Mapped[str] = mapped_column(
        String(50), default="DUT_AI", nullable=False, index=True
    )
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id"), nullable=True, default=None, index=True
    )
    status: Mapped[str] = mapped_column(
        String(50), default=ExpenseStatus.UNPAID.value, index=True
    )
    payment_date: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True, default=None)

    def to_entity(self) -> Expense:
        return Expense(
            id=self.id,
            expense_date=self.expense_date,
            amount=self.amount,
            description=self.description,
            spender_id=self.spender_id,
            fund_code=self.fund_code,
            team_id=self.team_id,
            status=ExpenseStatus(self.status),
            payment_date=self.payment_date,
            note=self.note,
            created_at=self.created_at,
            updated_at=self.updated_at,
            created_by=self.created_by,
            updated_by=self.updated_by,
            is_deleted=self.is_deleted,
        )

    @classmethod
    def from_entity(cls, entity: Expense) -> ExpenseModel:
        return cls(
            id=entity.id or str(uuid4()),
            expense_date=entity.expense_date,
            amount=entity.amount,
            description=entity.description,
            spender_id=entity.spender_id,
            fund_code=entity.fund_code,
            team_id=entity.team_id,
            status=entity.status.value,
            payment_date=entity.payment_date,
            note=entity.note,
            created_at=entity.created_at or datetime.now(UTC),
            updated_at=entity.updated_at or datetime.now(UTC),
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            is_deleted=entity.is_deleted,
        )


__all__ = ["ExpenseModel"]
