"""Public contract for the ``permission_request`` module (Tier 6 — depends_on: ["user", "meeting", "homework"])."""

from datetime import datetime
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal
from app.shared.domain.events import IntegrationEvent
from app.user.contracts import UserSummaryDto

PermissionStatusLiteral = Literal["SUBMITTED", "APPROVED", "REJECTED", "CANCELLED"]

PermissionCategoryLiteral = Literal[
    "ABSENCE",
    "LATE",
    "POSTPONE",
    "CHANGE_MEETING",
    "JOIN_MEETING",
    "OTHER",
]


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class PermissionRequestSummaryDto(_FrozenDto):
    id: int
    user_id: int
    user: UserSummaryDto | None = None
    category: PermissionCategoryLiteral
    status: PermissionStatusLiteral
    meeting_id: int | None
    old_meeting_id: int | None
    homework_id: int | None
    start_time: datetime | None
    note: str
    created_at: datetime


class PermissionQueryPort(Protocol):
    async def get_request_summary(
        self, request_id: int, principal: AuthPrincipal
    ) -> PermissionRequestSummaryDto | None: ...

    async def list_requests_for_period(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        user_id: int | None = None,
    ) -> list[PermissionRequestSummaryDto]: ...

    async def has_approved_request_for_target(
        self,
        user_id: int,
        *,
        category: PermissionCategoryLiteral,
        meeting_id: int | None = None,
        homework_id: int | None = None,
    ) -> bool: ...


class PermissionRequestSubmittedEvent(IntegrationEvent):
    request_id: int
    user_id: int
    category: PermissionCategoryLiteral
    note: str
    start_time: datetime | None = None


class PermissionRequestApprovedEvent(IntegrationEvent):
    request_id: int
    user_id: int
    category: PermissionCategoryLiteral
    meeting_id: int | None
    old_meeting_id: int | None
    homework_id: int | None
    start_time: datetime | None
    decided_by: int | None
    note: str


class PermissionRequestRejectedEvent(IntegrationEvent):
    request_id: int
    user_id: int
    category: PermissionCategoryLiteral
    decided_by: int
    decision_note: str


class PermissionRequestCancelledEvent(IntegrationEvent):
    request_id: int
    user_id: int
    category: PermissionCategoryLiteral
    cancelled_by: int
    cancel_reason: str
