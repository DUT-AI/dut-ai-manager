"""Public contract for the ``user`` module (Tier 1 — depends_on: [])."""

from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.shared.domain.events import IntegrationEvent


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class UserSummaryDto(_FrozenDto):
    id: int
    name: str
    email: str
    avatar_url: str | None
    timezone: str
    is_active: bool


class UserContactDto(_FrozenDto):
    id: int
    name: str
    email: str
    discord_id: str | None
    zalo_id: str | None
    zalo_bot_id: str | None = None
    timezone: str
    is_active: bool
    check_in_card_code_configured: bool = False


class UserZaloLinkPort(Protocol):
    """Zalo-link mutations owned by the ``user`` module."""

    async def bind_zalo_id(self, user_id: int, zalo_id: str) -> None: ...

    async def set_zalo_bind_code(self, user_id: int, bind_code: str) -> None: ...

    async def bind_zalo_bot_by_code(
        self, bind_code: str, zalo_bot_id: str
    ) -> UserSummaryDto | None: ...


class UserMonthlyStatsPort(Protocol):
    """Atomic monthly-statistics adjustments owned by the ``user`` module."""

    async def adjust_violation_count(
        self, user_id: int, year: int, month: int, delta: int
    ) -> None: ...

    async def adjust_bonus_points(
        self, user_id: int, year: int, month: int, delta: int
    ) -> None: ...


class UserRoleAssignmentPort(Protocol):
    """Non-committing role mutations staged inside a ``user`` Unit of Work.

    Implemented by the ``rbac`` module so the ``user`` module can persist
    role assignments atomically without importing ``rbac`` internals.
    """

    async def replace_user_roles(
        self, user_id: int, role_ids: Sequence[int]
    ) -> None: ...

    async def ensure_default_role(self, user_id: int) -> None: ...


class UserQueryPort(Protocol):
    async def get_summary(self, user_id: int) -> UserSummaryDto | None: ...

    async def get_summaries_by_ids(
        self, user_ids: Sequence[int]
    ) -> dict[int, UserSummaryDto]: ...

    async def get_contact(self, user_id: int) -> UserContactDto | None: ...

    async def list_active_user_ids(self) -> list[int]: ...

    async def get_summary_by_email(self, email: str) -> UserSummaryDto | None: ...

    async def get_summary_by_card_code(
        self, card_code: str
    ) -> UserSummaryDto | None: ...

    async def get_summary_by_phone_numbers(
        self, phone_numbers: Sequence[str]
    ) -> UserSummaryDto | None: ...


class UserRegisteredEvent(IntegrationEvent):
    user_id: int
    email: str
    name: str


class UserDeactivatedEvent(IntegrationEvent):
    user_id: int


class UserTimezoneUpdatedEvent(IntegrationEvent):
    user_id: int
    timezone: str
