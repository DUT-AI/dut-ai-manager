"""Public contract for the ``bonus_point`` module (Tier 7 — depends_on: ["user", "meeting", "homework", "duty"])."""

from datetime import datetime
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal
from app.shared.domain.events import IntegrationEvent
from app.user.contracts import UserSummaryDto

BonusEntryTypeLiteral = Literal["AWARD", "REVERSAL"]
BonusAwardStatusLiteral = Literal["ACTIVE", "REVERSED"]


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class BonusLedgerEntryDto(_FrozenDto):
    id: int
    user_id: int
    user: UserSummaryDto | None = None
    entry_type: BonusEntryTypeLiteral
    points: int
    activity_type: str
    reference_entry_id: int | None
    reason: str
    occurred_at: datetime
    is_reversed: bool = False
    reversal_reason: str | None = None
    reversed_at: datetime | None = None


class UserBonusBalanceDto(_FrozenDto):
    user_id: int
    net_points: int


class BonusPointQueryPort(Protocol):
    async def get_user_net_points(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int | None = None,
        year: int | None = None,
    ) -> UserBonusBalanceDto: ...

    async def list_entries_for_actor(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int | None = None,
        year: int | None = None,
    ) -> list[BonusLedgerEntryDto]: ...


class BonusPointAwardedEvent(IntegrationEvent):
    entry_id: int
    user_id: int
    points: int
    activity_type: str
    reason: str


class BonusPointReversedEvent(IntegrationEvent):
    reversal_entry_id: int
    original_entry_id: int
    user_id: int
    reversed_points: int
    reason: str
