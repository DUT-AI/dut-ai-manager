"""Notification recipient adapter built from public user query data."""

from __future__ import annotations

from dataclasses import dataclass

from app.user.contracts import UserContactDto, UserQueryPort, UserSummaryDto


@dataclass(frozen=True)
class PermissionNotificationRecipient:
    id: int
    name: str
    email: str
    avatar_url: str | None = None
    discord_id: str | None = None
    zalo_bot_id: str | None = None


async def build_recipient(
    user_query: UserQueryPort, user_id: int
) -> PermissionNotificationRecipient | None:
    summary: UserSummaryDto | None = await user_query.get_summary(user_id)
    contact: UserContactDto | None = await user_query.get_contact(user_id)
    if summary is None:
        if contact is None:
            return None
        name = contact.name
        email = contact.email
        avatar_url = None
    else:
        name = summary.name
        email = summary.email
        avatar_url = summary.avatar_url
    return PermissionNotificationRecipient(
        id=user_id,
        name=name,
        email=email,
        avatar_url=avatar_url,
        discord_id=contact.discord_id if contact is not None else None,
        zalo_bot_id=contact.zalo_bot_id if contact is not None else None,
    )


__all__ = ["PermissionNotificationRecipient", "build_recipient"]
