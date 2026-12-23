"""Public contract for the ``report`` module (Tier 9 — depends_on: ["user", "team", "meeting", "homework", "permission_request", "violation", "bonus_point", "billing", "expense"])."""

from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class MemberMonthlySummaryDto(_FrozenDto):
    user_id: int
    user_name: str
    month: int
    year: int
    net_bonus_points: int
    active_violations: int
    attended_meetings: int


class ReportQueryPort(Protocol):
    async def get_member_monthly_summary(
        self, principal: AuthPrincipal, user_id: int, month: int, year: int
    ) -> MemberMonthlySummaryDto: ...

    async def get_monthly_leaderboard(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[MemberMonthlySummaryDto]: ...
