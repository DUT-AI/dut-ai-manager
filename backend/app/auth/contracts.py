"""Public contract for the ``auth`` module (Tier 3 — depends_on: ["user", "rbac"])."""

from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal
from app.shared.domain.events import IntegrationEvent


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class AuthenticatedSessionDto(_FrozenDto):
    principal: AuthPrincipal
    access_token: str
    refresh_token: str


class TokenVerifierPort(Protocol):
    async def resolve_principal_from_token(
        self, access_token: str
    ) -> AuthPrincipal | None: ...


class AccountCreatedEvent(IntegrationEvent):
    user_id: int
    email: str
    temporary_password: str | None


class PasswordResetRequestedEvent(IntegrationEvent):
    user_id: int
    email: str
    reset_token: str
    expires_at: datetime
