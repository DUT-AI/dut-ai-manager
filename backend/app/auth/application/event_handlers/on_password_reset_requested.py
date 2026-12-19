"""Outbox consumer: deliver the password reset notification asynchronously."""

from __future__ import annotations

import asyncio
import smtplib
from dataclasses import dataclass

from loguru import logger

from app.auth.contracts import PasswordResetRequestedEvent
from app.shared.domain.outbox import OutboxEventRecord
from app.shared.infrastructure.email_service import EmailService
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)
from app.user.contracts import UserQueryPort


@dataclass(frozen=True)
class _Recipient:
    id: int
    name: str
    email: str
    avatar_url: str | None = None
    discord_id: str | None = None
    zalo_bot_id: str | None = None


class OnPasswordResetNotificationHandler:
    def __init__(
        self,
        dispatcher: AsyncNotificationDispatcher,
        email_service: EmailService,
        user_query: UserQueryPort,
    ) -> None:
        self._dispatcher = dispatcher
        self._email_service = email_service
        self._user_query = user_query

    async def handle(self, record: OutboxEventRecord) -> None:
        event = PasswordResetRequestedEvent.model_validate(record.payload)
        summary = await self._user_query.get_summary(event.user_id)
        contact = await self._user_query.get_contact(event.user_id)
        name = (
            contact.name
            if contact is not None
            else summary.name
            if summary is not None
            else event.email
        )
        email = event.email or (
            contact.email if contact is not None else ""
        )
        recipient = _Recipient(
            id=event.user_id,
            name=name,
            email=email,
            avatar_url=summary.avatar_url if summary is not None else None,
            discord_id=contact.discord_id if contact is not None else None,
            zalo_bot_id=None,
        )
        payload = NotificationPayload(
            user_id=event.user_id,
            title="Khôi phục mật khẩu tài khoản",
            content=(
                f"Yêu cầu khôi phục mật khẩu cho tài khoản {email} đã được xử lý."
            ),
            category=NotificationCategory.SYSTEM,
            level=NotificationLevel.WARNING,
        )
        await self._dispatcher.dispatch(recipient, payload)
        await self._send_email_safe(
            to_email=email, name=name, password=event.reset_token
        )

    async def _send_email_safe(
        self, *, to_email: str, name: str, password: str
    ) -> None:
        try:
            await asyncio.to_thread(
                self._email_service.send_forgot_password_email,
                to_email=to_email,
                name=name,
                password=password,
            )
        except (
            smtplib.SMTPException,
            OSError,
            TimeoutError,
            ValueError,
        ) as exc:
            logger.warning(
                f"Password reset email delivery failed: {type(exc).__name__}"
            )


PasswordResetRequestedNotificationHandler = OnPasswordResetNotificationHandler

__all__ = [
    "OnPasswordResetNotificationHandler",
    "PasswordResetRequestedNotificationHandler",
]
