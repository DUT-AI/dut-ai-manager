"""Public contract for the ``violation`` module (Tier 7 — depends_on: ["user", "meeting", "homework", "duty", "permission_request"])."""

from datetime import datetime
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal
from app.shared.domain.events import IntegrationEvent
from app.user.contracts import UserSummaryDto

ViolationEntryTypeLiteral = Literal["CHARGE", "WAIVER"]
ViolationChargeStatusLiteral = Literal["ACTIVE", "WAIVED"]


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class ViolationLedgerEntryDto(_FrozenDto):
    id: int
    user_id: int
    user: UserSummaryDto | None = None
    entry_type: ViolationEntryTypeLiteral
    weight_delta: int
    reference_entry_id: int | None
    source_type: str
    source_id: str | None
    reason: str
    occurred_at: datetime
    is_waived: bool = False
    waiver_reason: str | None = None
    waived_at: datetime | None = None


class UserViolationBalanceDto(_FrozenDto):
    user_id: int
    active_violation_count: int
    total_charges: int
    total_waivers: int


class ViolationSummaryDto(_FrozenDto):
    active_violation_count: int
    total_charges: int
    total_waivers: int
    affected_users_count: int


class ViolationQueryPort(Protocol):
    async def get_user_balance(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int | None = None,
        year: int | None = None,
    ) -> UserViolationBalanceDto: ...

    async def list_unbilled_active_charges(
        self, user_id: int, month: int, year: int
    ) -> list[ViolationLedgerEntryDto]: ...

    async def list_entries_for_actor(
        self, principal: AuthPrincipal, user_id: int, limit: int = 50
    ) -> list[ViolationLedgerEntryDto]: ...


class ViolationChargedEvent(IntegrationEvent):
    entry_id: int
    user_id: int
    source_type: str
    reason: str
    occurred_at: datetime


class ViolationWaivedEvent(IntegrationEvent):
    waiver_entry_id: int
    original_entry_id: int
    user_id: int
    reason: str
    occurred_at: datetime
