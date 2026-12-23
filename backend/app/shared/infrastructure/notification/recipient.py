"""Structural recipient contract shared by notification channels.

Business modules build their own recipient adapters from their public query
ports, keeping the shared notification stack free of business ORM/domain
imports.
"""

from __future__ import annotations

from typing import Protocol


class NotificationRecipient(Protocol):
    @property
    def id(self) -> int | None: ...

    @property
    def name(self) -> str: ...

    @property
    def email(self) -> str: ...

    @property
    def avatar_url(self) -> str | None: ...

    @property
    def discord_id(self) -> str | None: ...

    @property
    def zalo_bot_id(self) -> str | None: ...


__all__ = ["NotificationRecipient"]
