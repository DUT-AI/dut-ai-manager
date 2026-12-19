"""Frozen schemas for the ``expense`` module."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.expense.domain.entity import ExpenseStatus


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class ExpenseSpenderDto(_FrozenDto):
    id: int
    name: str
    email: str


class ExpenseTeamDto(_FrozenDto):
    id: int
    team_name: str


class ExpenseInvoiceCreate(_FrozenDto):
    expense_date: date
    amount: int
    description: str
    spender_id: int
    fund_code: str = "DUT_AI"
    team_id: int | None = None
    status: ExpenseStatus = ExpenseStatus.UNPAID
    payment_date: date | None = None
    note: str | None = None


class ExpenseInvoiceUpdate(_FrozenDto):
    expense_date: date | None = None
    amount: int | None = None
    description: str | None = None
    spender_id: int | None = None
    fund_code: str | None = None
    team_id: int | None = None
    status: ExpenseStatus | None = None
    payment_date: date | None = None
    note: str | None = None


class ExpenseInvoiceStatusUpdate(_FrozenDto):
    status: ExpenseStatus
    payment_date: date | None = None


class ExpenseResponseDto(_FrozenDto):
    id: str
    expense_date: date
    amount: int
    description: str
    spender_id: int
    fund_code: str = "DUT_AI"
    team_id: int | None = None
    status: ExpenseStatus
    payment_date: date | None = None
    note: str | None = None
    created_at: datetime
    updated_at: datetime
    spender: ExpenseSpenderDto | None = None
    team: ExpenseTeamDto | None = None


class ExpenseSummaryResponseDto(_FrozenDto):
    total_paid: int
    total_unpaid: int
    total: int


__all__ = [
    "ExpenseInvoiceCreate",
    "ExpenseInvoiceStatusUpdate",
    "ExpenseInvoiceUpdate",
    "ExpenseResponseDto",
    "ExpenseSpenderDto",
    "ExpenseSummaryResponseDto",
    "ExpenseTeamDto",
]
