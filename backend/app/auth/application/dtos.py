"""Frozen Pydantic V2 DTOs for the ``auth`` module."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class LoginRequest(_FrozenDto):
    """Login request schema."""

    email: EmailStr
    password: str


class ZaloPhoneLoginRequest(_FrozenDto):
    """Zalo Mini App Phone Login schema."""

    phone_token: str
    zalo_access_token: str | None = None


class TokenResponse(_FrozenDto):
    """Token response schema."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(_FrozenDto):
    """Refresh token request schema."""

    refresh_token: str | None = None


class ChangePasswordRequest(_FrozenDto):
    """Change password request schema."""

    old_password: str
    new_password: str
    confirm_password: str


class UserReponseMe(_FrozenDto):
    """Current user profile response (legacy-compatible name)."""

    id: int
    is_deleted: bool = False
    name: str
    email: str
    status: str = "ACTIVE"
    avatar_url: str | None = None
    discord_id: str | None = None
    timezone: str = "Asia/Ho_Chi_Minh"
    zalo_bot_id: str | None = None
    check_in_card_code_configured: bool = False
    role_names: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    is_superuser: bool = False


UserResponseMe = UserReponseMe


class ForgotPasswordRequest(_FrozenDto):
    """Forgot password request schema."""

    email: EmailStr


__all__ = [
    "ChangePasswordRequest",
    "ForgotPasswordRequest",
    "LoginRequest",
    "RefreshTokenRequest",
    "TokenResponse",
    "UserReponseMe",
    "UserResponseMe",
    "ZaloPhoneLoginRequest",
]
