"""Mapping helpers from the ``user`` aggregate to read DTOs."""

from __future__ import annotations

from app.user.application.dtos import UserResponseDto
from app.user.domain.entity import User


def user_to_response(user: User) -> UserResponseDto:
    return UserResponseDto(
        id=user.id or 0,
        name=user.name,
        email=user.email,
        phone_number=user.phone_number,
        status=user.status,
        discord_id=user.discord_id,
        timezone=user.timezone,
        avatar_url=user.avatar_url,
        zalo_bot_id=user.zalo_bot_id,
        role_ids=list(user.role_ids),
        role_names=list(user.role_names),
        permissions=sorted(user.permissions),
        check_in_card_code_configured=bool(user.check_in_card_code),
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


__all__ = ["user_to_response"]
