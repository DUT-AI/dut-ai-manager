"""RecalculateMonthlyStatsCommandHandler — recompute monthly stats & titles."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.report.application.dtos import RecalculateMonthlyStatsResultDto
from app.report.application.ports import ReportWritePort
from app.shared.domain.exceptions import BusinessRuleViolationError


class RecalculateMonthlyStatsCommandHandler:
    """Recomputes monthly_user_stats and assigned_title for a target month/year."""

    def __init__(self, write_port: ReportWritePort) -> None:
        self._write_port = write_port

    async def execute(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> RecalculateMonthlyStatsResultDto:
        if month < 1 or month > 12:
            raise BusinessRuleViolationError(
                "Tháng không hợp lệ (phải từ 1 đến 12)",
                details={"month": month},
            )
        if year < 2000 or year > 2100:
            raise BusinessRuleViolationError(
                "Năm không hợp lệ",
                details={"year": year},
            )
        return await self._write_port.recalculate_monthly_stats(
            principal, month, year
        )


__all__ = ["RecalculateMonthlyStatsCommandHandler"]
