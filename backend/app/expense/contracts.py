"""Public contract for the ``expense`` module (Tier 8 — depends_on: ["user", "team"])."""

from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class ExpenseSummaryDto(_FrozenDto):
    id: int
    fund_code: str
    amount: int
    category: str
    spent_at: datetime


class ExpenseQueryPort(Protocol):
    async def get_total_expenses(
        self, principal: AuthPrincipal, month: int, year: int, fund_code: str | None = None
    ) -> int: ...
