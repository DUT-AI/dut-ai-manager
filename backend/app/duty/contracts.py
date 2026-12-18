"""Public contract for the ``duty`` module (Tier 5 — depends_on: ["user", "team", "meeting"])."""

from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal
from app.shared.domain.events import IntegrationEvent


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class DutyScheduleSummaryDto(_FrozenDto):
    id: int
    meeting_id: int | None
    team_names: tuple[str, ...]
    responsible_user_ids: tuple[int, ...]
    status: str
    duty_date: datetime


class DutyQueryPort(Protocol):
    async def get_active_duties_by_meeting(
        self, meeting_id: int
    ) -> list[DutyScheduleSummaryDto]: ...

    async def list_duties_for_actor(
        self, principal: AuthPrincipal, user_id: int | None = None
    ) -> list[DutyScheduleSummaryDto]: ...


class DutyScheduledEvent(IntegrationEvent):
    duty_id: int
    meeting_id: int | None
    responsible_user_ids: tuple[int, ...]
    duty_date: datetime


class DutyEvidenceSubmittedEvent(IntegrationEvent):
    duty_id: int
    submitted_by: int


class DutyOverdueDetectedEvent(IntegrationEvent):
    duty_id: int
    user_ids: tuple[int, ...]
    occurred_at: datetime
    reason: str
