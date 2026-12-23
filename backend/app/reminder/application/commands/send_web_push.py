"""SendWebPushCommandHandler — send test Web Push to active devices."""

from __future__ import annotations

from loguru import logger

from app.core.principal import AuthPrincipal
from app.reminder.application.dtos import TestPushResponseDto
from app.reminder.application.ports import WebPushPort
from app.reminder.domain.exceptions import (
    DeadTokenException,
    WebPushServiceException,
)
from app.reminder.domain.repository import PushSubscriptionRepositoryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class SendWebPushCommandHandler:
    def __init__(
        self,
        repository: PushSubscriptionRepositoryPort,
        uow: AsyncUnitOfWork,
        web_push: WebPushPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._web_push = web_push

    @staticmethod
    def _build_payload(
        title: str,
        body: str,
        action_url: str | None = None,
        tag: str | None = None,
        category: str | None = None,
    ) -> dict[str, object]:
        return {
            "title": title,
            "body": body,
            "icon": "/icons/icon-192x192.png",
            "badge": "/icons/icon-192x192.png",
            "tag": tag or "general-notification",
            "data": {
                "url": action_url or "/dashboard/notifications",
                "category": category or "SYSTEM",
            },
        }

    async def execute(
        self,
        actor: AuthPrincipal,
        title: str = "Thông báo thử nghiệm DUT AI",
        body: str = (
            "Hệ thống Web Push PWA đang hoạt động hoàn hảo trên thiết bị của bạn!"
        ),
        action_url: str | None = "/dashboard/notifications",
        tag: str | None = "test-push",
        category: str | None = "SYSTEM",
    ) -> TestPushResponseDto:
        subscriptions = await self._repository.get_active_by_user_id(
            actor.user_id
        )
        if not subscriptions:
            logger.debug(
                f"User {actor.user_id} không có thiết bị Web Push nào đang hoạt động."
            )
            return TestPushResponseDto(sent_count=0, failed_count=0)
        payload = self._build_payload(title, body, action_url, tag, category)
        sent_count = 0
        failed_count = 0
        used_ids: list[int] = []
        dead_endpoints: list[str] = []
        for subscription in subscriptions:
            try:
                success = await self._web_push.send_notification(
                    subscription, payload
                )
                if success:
                    sent_count += 1
                    if subscription.id is not None:
                        used_ids.append(subscription.id)
                else:
                    failed_count += 1
            except DeadTokenException:
                logger.info(
                    f"Phát hiện dead token (404/410) cho user {actor.user_id}, "
                    f"vô hiệu hóa endpoint: {subscription.endpoint[:40]}..."
                )
                dead_endpoints.append(subscription.endpoint)
                failed_count += 1
            except WebPushServiceException as exc:
                logger.warning(
                    f"Lỗi gửi Web Push tới endpoint {subscription.endpoint[:40]}...: {exc}"
                )
                failed_count += 1
        if used_ids or dead_endpoints:
            async with self._uow:
                for subscription_id in used_ids:
                    await self._repository.update_last_used(subscription_id)
                for endpoint in dead_endpoints:
                    await self._repository.deactivate_endpoint(endpoint)
                await self._uow.commit()
        return TestPushResponseDto(
            sent_count=sent_count, failed_count=failed_count
        )


__all__ = ["SendWebPushCommandHandler"]
