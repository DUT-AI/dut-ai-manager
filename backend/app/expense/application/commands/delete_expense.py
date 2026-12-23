"""DeleteExpenseCommandHandler — soft-delete an outgoing expense invoice."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.expense.application.ports import ExpenseRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteExpenseCommandHandler:
    def __init__(
        self,
        repository: ExpenseRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, expense_id: str, actor: AuthPrincipal) -> bool:
        async with self._uow:
            expense = await self._repository.get_by_id(expense_id)
            if expense is None:
                raise EntityNotFoundError(
                    "Không tìm thấy hóa đơn xuất ra",
                    details={"expense_id": expense_id},
                )
            expense.mark_deleted(actor_id=actor.actor_id)
            deleted = await self._repository.delete(expense_id)
            await self._uow.commit()
            return deleted


__all__ = ["DeleteExpenseCommandHandler"]
