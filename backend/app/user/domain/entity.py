"""User Aggregate Root — pure Pydantic domain model (no framework/ORM)."""

from __future__ import annotations

from enum import StrEnum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.exceptions import ValidationDomainError
from app.user.contracts import (
    UserDeactivatedEvent,
    UserRegisteredEvent,
    UserTimezoneUpdatedEvent,
)
from app.user.domain.value_objects import NormalizedEmail, PhoneNumber

_UNSET: object = object()


class UserStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class User(AggregateRoot[int]):
    """Domain aggregate representing a system user."""

    name: str
    email: str
    timezone: str = "Asia/Ho_Chi_Minh"
    phone_number: str | None = None
    status: UserStatus = UserStatus.ACTIVE
    avatar_url: str | None = None

    discord_id: str | None = None
    check_in_card_code: str | None = None
    zalo_id: str | None = None
    zalo_bot_id: str | None = None
    zalo_bind_code: str | None = None

    # Denormalized values kept for compatibility with tokens/notifications.
    role_ids: list[int] = Field(default_factory=list)
    role_names: list[str] = Field(default_factory=list)
    permissions: set[str] = Field(default_factory=set)

    @staticmethod
    def _validate_name(name: str) -> str:
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValidationDomainError("Tên người dùng không được để trống")
        if len(cleaned) > 255:
            raise ValidationDomainError("Tên người dùng tối đa 255 ký tự")
        return cleaned

    @staticmethod
    def _normalize_email(email: str) -> str:
        normalized = NormalizedEmail.normalize(email)
        if not NormalizedEmail.is_valid(normalized) or len(normalized) > 255:
            raise ValidationDomainError(
                "Email không hợp lệ", details={"email_length": len(normalized)}
            )
        return normalized

    @staticmethod
    def _validate_timezone(timezone: str) -> str:
        cleaned = (timezone or "").strip()
        if not cleaned:
            raise ValidationDomainError("Múi giờ không được để trống")
        try:
            ZoneInfo(cleaned)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValidationDomainError(
                "Múi giờ IANA không hợp lệ", details={"timezone": cleaned}
            ) from exc
        return cleaned

    @staticmethod
    def _normalize_card_code(value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @classmethod
    def register(
        cls,
        *,
        name: str,
        email: str,
        phone_number: str | None = None,
        timezone: str = "Asia/Ho_Chi_Minh",
        discord_id: str | None = None,
        check_in_card_code: str | None = None,
        zalo_id: str | None = None,
        zalo_bot_id: str | None = None,
        zalo_bind_code: str | None = None,
        avatar_url: str | None = None,
        status: UserStatus = UserStatus.ACTIVE,
        role_ids: list[int] | None = None,
        user_id: int | None = None,
    ) -> User:
        """Create a new active user and record ``UserRegisteredEvent``."""
        user = cls(
            id=user_id,
            name=cls._validate_name(name),
            email=cls._normalize_email(email),
            timezone=cls._validate_timezone(timezone),
            phone_number=PhoneNumber.normalize(phone_number),
            status=status,
            avatar_url=avatar_url,
            discord_id=discord_id,
            check_in_card_code=cls._normalize_card_code(check_in_card_code),
            zalo_id=zalo_id,
            zalo_bot_id=zalo_bot_id,
            zalo_bind_code=zalo_bind_code,
            role_ids=list(role_ids or []),
        )
        user.record_event(
            UserRegisteredEvent(
                user_id=user_id or 0,
                email=user.email,
                name=user.name,
            )
        )
        return user

    def assign_id(self, user_id: int) -> None:
        """Bind a persisted id and patch pending event ids."""
        self.id = user_id
        patched = []
        for event in self._pending_events:
            if isinstance(event, UserRegisteredEvent):
                patched.append(
                    UserRegisteredEvent(
                        user_id=user_id, email=event.email, name=event.name
                    )
                )
            elif isinstance(event, UserTimezoneUpdatedEvent):
                patched.append(
                    UserTimezoneUpdatedEvent(
                        user_id=user_id, timezone=event.timezone
                    )
                )
            elif isinstance(event, UserDeactivatedEvent):
                patched.append(UserDeactivatedEvent(user_id=user_id))
            else:
                patched.append(event)
        self._pending_events = patched

    def update_profile(
        self,
        *,
        name: str | None = None,
        email: str | None = None,
        phone_number: str | None | object = _UNSET,
        timezone: str | None = None,
        discord_id: str | None | object = _UNSET,
        check_in_card_code: str | None | object = _UNSET,
        avatar_url: str | None | object = _UNSET,
        status: UserStatus | None = None,
    ) -> None:
        """Apply validated profile changes; emit timezone event on change."""
        if name is not None:
            self.name = self._validate_name(name)
        if email is not None:
            self.email = self._normalize_email(email)
        if phone_number is not _UNSET:
            assert phone_number is None or isinstance(phone_number, str)
            self.phone_number = PhoneNumber.normalize(phone_number)
        if timezone is not None:
            validated_timezone = self._validate_timezone(timezone)
            if validated_timezone != self.timezone:
                self.timezone = validated_timezone
                self.record_event(
                    UserTimezoneUpdatedEvent(
                        user_id=self.id or 0,
                        timezone=validated_timezone,
                    )
                )
        if discord_id is not _UNSET:
            assert discord_id is None or isinstance(discord_id, str)
            self.discord_id = discord_id
        if check_in_card_code is not _UNSET:
            assert check_in_card_code is None or isinstance(check_in_card_code, str)
            self.check_in_card_code = self._normalize_card_code(check_in_card_code)
        if avatar_url is not _UNSET:
            assert avatar_url is None or isinstance(avatar_url, str)
            self.avatar_url = avatar_url
        if status is not None:
            self.status = UserStatus(status)

    def update_avatar(self, avatar_url: str) -> None:
        cleaned = (avatar_url or "").strip()
        if not cleaned:
            raise ValidationDomainError("Đường dẫn ảnh đại diện không hợp lệ")
        self.avatar_url = cleaned

    def deactivate(self) -> None:
        """Move the user to ``INACTIVE`` and record ``UserDeactivatedEvent``."""
        if self.status == UserStatus.INACTIVE:
            return
        self.status = UserStatus.INACTIVE
        self.record_event(UserDeactivatedEvent(user_id=self.id or 0))

    @property
    def user_id(self) -> int | None:
        """Alias to match AuthPrincipal.user_id interface."""
        return self.id

    @property
    def is_user(self) -> bool:
        """Matches AuthPrincipal.is_user interface."""
        return True

    @property
    def is_active(self) -> bool:
        return self.status == UserStatus.ACTIVE


# Backward-compatible alias for existing Phase 2 shared services/tests.
UserEntity = User

__all__ = ["User", "UserEntity", "UserStatus"]
