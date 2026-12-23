"""Async SQL repository for the ``expense`` aggregate."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.expense.application.ports import ExpenseRepositoryPort
from app.expense.domain.entity import Expense
from app.expense.infrastructure.model import ExpenseModel
from app.shared.domain.exceptions import EntityNotFoundError


class AsyncExpenseRepository(ExpenseRepositoryPort):
    """Transactional repository bound to a request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, expense: Expense) -> Expense:
        model = ExpenseModel.from_entity(expense)
        self.session.add(model)
        await self.session.flush()
        if model.id is not None:
            expense.id = model.id
        return expense

    async def update(self, expense: Expense) -> Expense:
        if expense.id is None:
            return await self.add(expense)
        model = await self.session.get(ExpenseModel, expense.id)
        if model is None or model.is_deleted:
            raise EntityNotFoundError(
                "Không tìm thấy hóa đơn xuất ra",
                details={"expense_id": expense.id},
            )
        model.expense_date = expense.expense_date
        model.amount = expense.amount
        model.description = expense.description
        model.spender_id = expense.spender_id
        model.fund_code = expense.fund_code
        model.team_id = expense.team_id
        model.status = expense.status.value
        model.payment_date = expense.payment_date
        model.note = expense.note
        model.updated_at = expense.updated_at
        model.updated_by = expense.updated_by
        model.is_deleted = expense.is_deleted
        await self.session.flush()
        return expense

    async def get_by_id(self, expense_id: str) -> Expense | None:
        model = await self.session.get(ExpenseModel, expense_id)
        if model is None or model.is_deleted:
            return None
        return model.to_entity()

    async def delete(self, expense_id: str) -> bool:
        model = await self.session.get(ExpenseModel, expense_id)
        if model is None or model.is_deleted:
            return False
        model.is_deleted = True
        await self.session.flush()
        return True


__all__ = ["AsyncExpenseRepository"]
