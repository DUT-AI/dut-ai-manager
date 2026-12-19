"""Internal application ports implemented by ``expense`` infrastructure."""

from __future__ import annotations

from typing import Protocol

from app.expense.domain.entity import Expense, ExpenseStatus
from app.expense.schemas import ExpenseResponseDto, ExpenseSummaryResponseDto


class ExpenseRepositoryPort(Protocol):
    async def add(self, expense: Expense) -> Expense: ...

    async def update(self, expense: Expense) -> Expense: ...

    async def get_by_id(self, expense_id: str) -> Expense | None: ...

    async def delete(self, expense_id: str) -> bool: ...


class ExpenseReadPort(Protocol):
    async def list_expenses(
        self,
        *,
        month: int | None,
        year: int | None,
        status: ExpenseStatus | None,
        spender_id: int | None,
        team_id: int | None,
        fund_code: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[ExpenseResponseDto], int]: ...

    async def get_expense_by_id(
        self, expense_id: str
    ) -> ExpenseResponseDto | None: ...

    async def get_expense_summary(
        self,
        *,
        month: int | None,
        year: int | None,
        spender_id: int | None,
        team_id: int | None,
        fund_code: str | None,
    ) -> ExpenseSummaryResponseDto: ...


__all__ = ["ExpenseReadPort", "ExpenseRepositoryPort"]
