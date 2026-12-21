"""``arq`` WorkerSettings entrypoint for the standalone Worker."""

from __future__ import annotations

import asyncio
from typing import Any

from app.core.config import settings
from arq import cron
from arq.connections import RedisSettings
from dishka import AsyncContainer
from loguru import logger
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from worker_app.container import build_container
from worker_app.cron_jobs import (
    cron_duty_overdue_scan,
    cron_homework_overdue_scan,
    cron_homework_reconcile,
    cron_meeting_attendance_end_of_day,
    cron_meeting_evaluation_overdue,
    cron_monthly_title_finalize,
    cron_reminder_housekeeping,
    cron_reminder_scan_and_send,
)
from worker_app.cron_runner import WorkerCronCoordinator
from worker_app.jobs import (
    replay_dead_letter_job,
    rescan_all_homeworks_job,
    send_web_push_job,
    sync_homework_job,
    trigger_reminder_scan_job,
)
from worker_app.outbox_relay import OutboxRelayRunner
from worker_app.registry import build_registry

CRON_MINUTES = set(range(0, 60, 5))


async def startup(ctx: dict[str, Any]) -> None:
    """Initialize Dishka container, outbox relay task and Leader coordinator."""
    container: AsyncContainer = await build_container()
    ctx["container"] = container

    session_factory = await container.get(async_sessionmaker[AsyncSession])
    redis_client = await container.get(Redis)

    stop_event = asyncio.Event()
    ctx["stop_event"] = stop_event

    relay = OutboxRelayRunner(
        container=container,
        registry=build_registry(),
        session_factory=session_factory,
        batch_size=settings.OUTBOX_BATCH_SIZE,
        poll_interval_seconds=settings.OUTBOX_POLL_INTERVAL_SECONDS,
        base_retry_seconds=settings.OUTBOX_BASE_RETRY_SECONDS,
        max_backoff_seconds=settings.OUTBOX_MAX_BACKOFF_SECONDS,
    )
    relay_task = asyncio.create_task(relay.run_forever(stop_event))
    ctx["relay_task"] = relay_task

    coordinator = WorkerCronCoordinator(
        redis_client=redis_client,
        container=container,
    )
    await coordinator.start()
    ctx["coordinator"] = coordinator

    logger.info("Standalone arq Worker startup complete")


async def shutdown(ctx: dict[str, Any]) -> None:
    """Stop relay task, release Leader lock and close Dishka container."""
    stop_event = ctx.get("stop_event")
    if isinstance(stop_event, asyncio.Event):
        stop_event.set()

    relay_task = ctx.get("relay_task")
    if isinstance(relay_task, asyncio.Task):
        if not relay_task.done():
            relay_task.cancel()
        try:
            await relay_task
        except asyncio.CancelledError:
            pass

    coordinator = ctx.get("coordinator")
    if isinstance(coordinator, WorkerCronCoordinator):
        await coordinator.stop()

    container = ctx.get("container")
    if isinstance(container, AsyncContainer):
        await container.close()

    logger.info("Standalone arq Worker shutdown complete")


class WorkerSettings:
    """arq Worker configuration with Direct Jobs, Outbox Relay and Cron Jobs."""

    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    functions = [
        sync_homework_job,
        rescan_all_homeworks_job,
        send_web_push_job,
        trigger_reminder_scan_job,
        replay_dead_letter_job,
    ]
    cron_jobs = [
        cron(
            cron_meeting_attendance_end_of_day,
            name="cron_meeting_attendance_end_of_day",
            minute=CRON_MINUTES,
            second=0,
            run_at_startup=True,
        ),
        cron(
            cron_meeting_evaluation_overdue,
            name="cron_meeting_evaluation_overdue",
            minute=CRON_MINUTES,
            second=0,
            run_at_startup=True,
        ),
        cron(
            cron_homework_overdue_scan,
            name="cron_homework_overdue_scan",
            minute=CRON_MINUTES,
            second=0,
            run_at_startup=True,
        ),
        cron(
            cron_homework_reconcile,
            name="cron_homework_reconcile",
            minute={0, 15, 30, 45},
            second=0,
            run_at_startup=False,
        ),
        cron(
            cron_duty_overdue_scan,
            name="cron_duty_overdue_scan",
            minute=CRON_MINUTES,
            second=0,
            run_at_startup=True,
        ),
        cron(
            cron_reminder_scan_and_send,
            name="cron_reminder_scan_and_send",
            minute=CRON_MINUTES,
            second=0,
            run_at_startup=True,
        ),
        cron(
            cron_reminder_housekeeping,
            name="cron_reminder_housekeeping",
            minute=CRON_MINUTES,
            second=0,
            run_at_startup=True,
        ),
        cron(
            cron_monthly_title_finalize,
            name="cron_monthly_title_finalize",
            hour=17,
            minute=5,
            second=0,
            run_at_startup=False,
        ),
    ]
    on_startup = startup
    on_shutdown = shutdown


__all__ = ["WorkerSettings", "shutdown", "startup"]
