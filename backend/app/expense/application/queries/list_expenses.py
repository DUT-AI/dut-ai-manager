"""ListExpensesQueryHandler — paginated expense list."""

from __future__ import annotations

from app.expense.application.ports import ExpenseReadPort
from app.expense.domain.entity import ExpenseStatus
from app.expense.schemas import ExpenseResponseDto


class ListExpensesQueryHandler:
    def __init__(self, read_port: ExpenseReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        month: int | None = None,
        year: int | None = None,
        status: ExpenseStatus | None = None,
        spender_id: int | None = None,
        team_id: int | None = None,
        fund_code: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ExpenseResponseDto], int]:
        return await self._read_port.list_expenses(
            month=month,
            year=year,
            status=status,
            spender_id=spender_id,
            team_id=team_id,
            fund_code=fund_code,
            search=search,
            page=page,
            page_size=page_size,
        )


__all__ = ["ListExpensesQueryHandler"]
