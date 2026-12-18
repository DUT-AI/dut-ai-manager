"""JWT token issuing service built on the shared password/JWT helpers."""

from __future__ import annotations

from datetime import timedelta

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings
from app.utils.password import (
    TokenPayload,
    create_access_token,
    create_refresh_token,
)


class TokenSubject(BaseModel):
    """Immutable claim source for token issuance."""

    model_config = ConfigDict(frozen=True)

    user_id: int
    name: str
    email: str = ""
    timezone: str = "Asia/Ho_Chi_Minh"
    role_names: list[str] = Field(default_factory=list)
    avatar_url: str | None = None
    permissions: list[str] = Field(default_factory=list)


class TokenService:
    """Service responsible for generating and issuing authentication tokens."""

    @staticmethod
    def create_tokens(user: TokenSubject) -> tuple[str, str]:
        """Create access and refresh tokens for an immutable token subject."""
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        subject = TokenPayload(
            sub=user.user_id,
            name=user.name,
            email=user.email,
            timezone=user.timezone,
            roles=list(user.role_names),
            avatar=user.avatar_url or "",
            permissions=list(user.permissions),
        )
        access_token = create_access_token(
            subject=subject,
            expires_delta=access_token_expires,
        )
        refresh_token = create_refresh_token(subject=subject)
        return access_token, refresh_token


__all__ = ["TokenService", "TokenSubject"]
