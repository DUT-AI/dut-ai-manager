"""GetExpenseByIdQueryHandler — detail projection for one expense."""

from __future__ import annotations

from app.expense.application.ports import ExpenseReadPort
from app.expense.schemas import ExpenseResponseDto
from app.shared.domain.exceptions import EntityNotFoundError


class GetExpenseByIdQueryHandler:
    def __init__(self, read_port: ExpenseReadPort) -> None:
        self._read_port = read_port

    async def execute(self, expense_id: str) -> ExpenseResponseDto:
        dto = await self._read_port.get_expense_by_id(expense_id)
        if dto is None:
            raise EntityNotFoundError(
                "Không tìm thấy hóa đơn xuất ra",
                details={"expense_id": expense_id},
            )
        return dto


__all__ = ["GetExpenseByIdQueryHandler"]
