"""Frozen Pydantic V2 DTOs for the ``user`` module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.shared.domain.datetime_types import DEFAULT_TIMEZONE, IanaTimezone
from app.user.domain.entity import UserStatus


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class UserCreate(_FrozenDto):
    name: str
    email: EmailStr
    phone_number: str | None = None
    status: UserStatus = UserStatus.ACTIVE
    role_ids: list[int] = Field(default_factory=list)
    discord_id: str | None = None
    timezone: IanaTimezone = DEFAULT_TIMEZONE


class UserUpdate(_FrozenDto):
    name: str | None = None
    email: EmailStr | None = None
    phone_number: str | None = None
    role_ids: list[int] | None = None
    status: UserStatus | None = None
    discord_id: str | None = None
    check_in_card_code: str | None = None
    timezone: IanaTimezone | None = None


class UserSettingsUpdate(_FrozenDto):
    name: str | None = None
    phone_number: str | None = None
    avatar_url: str | None = None
    discord_id: str | None = None
    check_in_card_code: str | None = None
    timezone: IanaTimezone | None = None


class UserResponseDto(_FrozenDto):
    id: int
    name: str
    email: str
    phone_number: str | None = None
    status: UserStatus = UserStatus.ACTIVE
    discord_id: str | None = None
    timezone: str = DEFAULT_TIMEZONE
    avatar_url: str | None = None
    zalo_bot_id: str | None = None
    role_ids: list[int] = Field(default_factory=list)
    role_names: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    check_in_card_code_configured: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UserImportResult(_FrozenDto):
    total: int
    success_count: int
    error_count: int
    errors: list[str] = Field(default_factory=list)


class UserOptionDto(_FrozenDto):
    id: int
    name: str
    email: str
    avatar_url: str | None = None
