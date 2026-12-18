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
    timezone: str
    is_active: bool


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
