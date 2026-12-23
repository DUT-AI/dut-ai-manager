"""Public contract for the ``reminder`` module (Tier 9 — depends_on: ["user", "team", "meeting", "homework", "duty", "permission_request", "violation", "bonus_point", "billing", "zalo"])."""

from typing import Protocol

from pydantic import BaseModel, ConfigDict


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class PlainTextNotificationDto(_FrozenDto):
    recipient_user_id: int
    title: str
    content: str
    category: str
    level: str
    action_url: str | None = None
    task_type: str | None = None
    task_id: int | None = None
    reminder_stage: str | None = None


class NotificationDispatchPort(Protocol):
    async def enqueue_user_notification(
        self, notification: PlainTextNotificationDto
    ) -> None: ...
