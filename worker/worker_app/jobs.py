"""Direct Redis Job functions executed by the standalone ``arq`` Worker."""

from __future__ import annotations

from typing import Any

from app.core.principal import AuthPrincipal, PrincipalType
from app.homework.application.commands import (
    RescanAllHomeworksCommandHandler,
    SyncHomeworkFromQuizCommandHandler,
)
from app.reminder.application.commands import (
    ScanAndSendRemindersCommandHandler,
    SendWebPushCommandHandler,
)
from app.shared.infrastructure.outbox_repository import AsyncOutboxRepository


def _container(ctx: dict[str, Any]) -> Any:
    container = ctx.get("container")
    if container is None:
        raise RuntimeError("Worker container is not initialized in ctx")
    return container


async def sync_homework_job(ctx: dict[str, Any], homework_id: int) -> Any:
    """Pull catalog and submissions for one homework from Quiz API."""
    container = _container(ctx)
    async with container() as scope:
        handler = await scope.get(SyncHomeworkFromQuizCommandHandler)
        return await handler.execute(homework_id)


async def rescan_all_homeworks_job(ctx: dict[str, Any]) -> int:
    """Rescan overdue homework deadlines for all past dates."""
    container = _container(ctx)
    async with container() as scope:
        handler = await scope.get(RescanAllHomeworksCommandHandler)
        return await handler.execute()


async def send_web_push_job(
    ctx: dict[str, Any],
    user_id: int,
    title: str,
    content: str,
    url: str | None = None,
) -> Any:
    """Send a Web Push notification to active devices of one user."""
    container = _container(ctx)
    actor = AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"User {user_id}",
    )
    async with container() as scope:
        handler = await scope.get(SendWebPushCommandHandler)
        return await handler.execute(
            actor,
            title=title,
            body=content,
            action_url=url,
            tag="worker-job",
            category="SYSTEM",
        )


async def trigger_reminder_scan_job(ctx: dict[str, Any]) -> Any:
    """Run the deduplicated reminder scan and dispatch."""
    container = _container(ctx)
    async with container() as scope:
        handler = await scope.get(ScanAndSendRemindersCommandHandler)
        return await handler.execute()


async def replay_dead_letter_job(ctx: dict[str, Any], event_id: str) -> Any:
    """Replay one DEAD_LETTER outbox event back to PENDING."""
    container = _container(ctx)
    async with container() as scope:
        repository = await scope.get(AsyncOutboxRepository)
        return await repository.replay_dead_letter(event_id)


__all__ = [
    "replay_dead_letter_job",
    "rescan_all_homeworks_job",
    "send_web_push_job",
    "sync_homework_job",
    "trigger_reminder_scan_job",
]
