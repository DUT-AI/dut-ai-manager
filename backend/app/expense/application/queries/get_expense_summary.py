"""GetExpenseSummaryQueryHandler — paid/unpaid/total expense summary."""

from __future__ import annotations

from app.expense.application.ports import ExpenseReadPort
from app.expense.schemas import ExpenseSummaryResponseDto


class GetExpenseSummaryQueryHandler:
    def __init__(self, read_port: ExpenseReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        month: int | None = None,
        year: int | None = None,
        spender_id: int | None = None,
        team_id: int | None = None,
        fund_code: str | None = None,
    ) -> ExpenseSummaryResponseDto:
        return await self._read_port.get_expense_summary(
            month=month,
            year=year,
            spender_id=spender_id,
            team_id=team_id,
            fund_code=fund_code,
        )


__all__ = ["GetExpenseSummaryQueryHandler"]
