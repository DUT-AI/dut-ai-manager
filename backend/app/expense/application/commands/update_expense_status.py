"""UpdateExpenseStatusCommandHandler — approve/pay or reset expense status."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.expense.application.ports import ExpenseReadPort, ExpenseRepositoryPort
from app.expense.schemas import ExpenseInvoiceStatusUpdate, ExpenseResponseDto
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class UpdateExpenseStatusCommandHandler:
    def __init__(
        self,
        repository: ExpenseRepositoryPort,
        uow: AsyncUnitOfWork,
        read_port: ExpenseReadPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._read_port = read_port

    async def execute(
        self,
        expense_id: str,
        data: ExpenseInvoiceStatusUpdate,
        actor: AuthPrincipal,
    ) -> ExpenseResponseDto:
        async with self._uow:
            expense = await self._repository.get_by_id(expense_id)
            if expense is None:
                raise EntityNotFoundError(
                    "Không tìm thấy hóa đơn xuất ra",
                    details={"expense_id": expense_id},
                )
            expense.update_status(
                data.status,
                payment_date=data.payment_date,
                actor_id=actor.actor_id,
            )
            await self._repository.update(expense)
            self._uow.track(expense, aggregate_type="expense")
            await self._uow.commit()
        dto = await self._read_port.get_expense_by_id(expense_id)
        if dto is None:
            raise EntityNotFoundError(
                "Lỗi khi cập nhật trạng thái hóa đơn",
                details={"expense_id": expense_id},
            )
        return dto


__all__ = ["UpdateExpenseStatusCommandHandler"]
