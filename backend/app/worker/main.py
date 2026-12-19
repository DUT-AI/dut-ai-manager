"""Dedicated background Worker entrypoint (``python -m app.worker.main``).

Runs two concurrent responsibilities in one process:

* :class:`OutboxRelayRunner` — every Worker drains the outbox safely in parallel.
* :class:`WorkerCronCoordinator` — only the Redis-elected Leader runs cron jobs.

``SIGINT`` / ``SIGTERM`` trigger a graceful shutdown that releases the Redis
leader lock and disposes the async database pool.
"""

from __future__ import annotations

import asyncio
import contextlib
import signal
from typing import Any

from dishka import AsyncContainer, make_async_container
from loguru import logger
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth.application.event_handlers import (
    OnAccountCreatedNotificationHandler,
    OnPasswordResetNotificationHandler,
    OnUserRegisteredHandler,
)
from app.auth.providers import AuthProvider
from app.billing.application.event_handlers import OnInvoiceNotificationHandler
from app.billing.providers import BillingProvider
from app.bonus_point.application.event_handlers import (
    OnBonusPointNotificationHandler,
)
from app.bonus_point.providers import BonusPointProvider
from app.chatbot.providers import ChatbotProvider
from app.core.config import settings
from app.duty.application.commands import CheckOverdueDutiesCommandHandler
from app.duty.application.event_handlers import (
    OnDutyScheduledNotificationHandler,
    OnMeetingScheduleUpdatedDutyHandler,
    OnTraineeEnrolledDutyHandler,
)
from app.duty.providers import DutyProvider
from app.expense.providers import ExpenseProvider
from app.homework.application.commands import CheckOverdueHomeworkCommandHandler
from app.homework.application.event_handlers import (
    OnHomeworkAssignedNotificationHandler,
)
from app.homework.providers import HomeworkProvider
from app.meeting.application.commands import (
    CheckEvaluationDeadlineCommandHandler,
    CheckMeetingAttendanceCommandHandler,
)
from app.meeting.application.event_handlers import (
    OnMeetingCreatedNotificationHandler,
)
from app.meeting.providers import MeetingProvider
from app.permission_request.application.event_handlers import (
    OnPermissionStatusNotificationHandler,
)
from app.permission_request.providers import PermissionRequestProvider
from app.rbac.providers import RbacProvider
from app.reminder.application.commands import (
    CleanExpiredNotificationsCommandHandler,
    ScanAndSendRemindersCommandHandler,
)
from app.reminder.providers import ReminderProvider
from app.report.providers import ReportProvider
from app.shared.providers import InfrastructureProvider
from app.team.providers import TeamProvider
from app.user.providers import UserProvider
from app.violation.application.event_handlers import (
    OnViolationNotificationHandler,
    OnViolationSourceDetectedHandler,
)
from app.violation.providers import ViolationProvider
from app.worker.cron_runner import WorkerCronCoordinator
from app.worker.outbox_relay import OutboxRelayRunner
from app.worker.registry import OutboxHandlerRegistry
from app.zalo.providers import ZaloProvider

CRON_JOB_INTERVAL_SECONDS: float = 300.0
CRON_JOB_HANDLERS: dict[str, type[Any]] = {
    "meeting_attendance_end_of_day": CheckMeetingAttendanceCommandHandler,
    "meeting_evaluation_overdue": CheckEvaluationDeadlineCommandHandler,
    "homework_overdue_scan": CheckOverdueHomeworkCommandHandler,
    "duty_overdue_scan": CheckOverdueDutiesCommandHandler,
    "reminder_scan_and_send": ScanAndSendRemindersCommandHandler,
    "reminder_housekeeping": CleanExpiredNotificationsCommandHandler,
}

# Leader-owned cron tasks kept per container so shutdown cancels them cleanly.
_cron_state: dict[int, tuple[asyncio.Event, list[asyncio.Task[None]]]] = {}


def build_registry() -> OutboxHandlerRegistry:
    """Build the handler registry for all migrated business modules."""
    registry = OutboxHandlerRegistry()
    registry.register("user.user_registered.v1", OnUserRegisteredHandler)
    registry.register(
        "auth.account_created.v1", OnAccountCreatedNotificationHandler
    )
    registry.register(
        "auth.password_reset_requested.v1",
        OnPasswordResetNotificationHandler,
    )
    registry.register(
        "meeting.trainee_enrolled.v1", OnTraineeEnrolledDutyHandler
    )
    registry.register(
        "meeting.schedule_updated.v1", OnMeetingScheduleUpdatedDutyHandler
    )
    registry.register(
        "duty.scheduled.v1", OnDutyScheduledNotificationHandler
    )
    registry.register(
        "meeting.created.v1", OnMeetingCreatedNotificationHandler
    )
    registry.register(
        "homework.assigned.v1", OnHomeworkAssignedNotificationHandler
    )
    registry.register(
        "meeting.unexcused_absence_detected.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "meeting.unexcused_late_detected.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "meeting.evaluation_overdue.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "homework.overdue_detected.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "duty.overdue_detected.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "permission_request.submitted.v1",
        OnPermissionStatusNotificationHandler,
    )
    registry.register(
        "permission_request.approved.v1",
        OnPermissionStatusNotificationHandler,
    )
    registry.register(
        "permission_request.rejected.v1",
        OnPermissionStatusNotificationHandler,
    )
    registry.register(
        "permission_request.cancelled.v1",
        OnPermissionStatusNotificationHandler,
    )
    registry.register(
        "violation.charged.v1", OnViolationNotificationHandler
    )
    registry.register(
        "violation.waived.v1", OnViolationNotificationHandler
    )
    registry.register(
        "bonus_point.awarded.v1", OnBonusPointNotificationHandler
    )
    registry.register(
        "bonus_point.reversed.v1", OnBonusPointNotificationHandler
    )
    registry.register(
        "billing.invoice_created.v1", OnInvoiceNotificationHandler
    )
    registry.register(
        "billing.invoice_paid.v1", OnInvoiceNotificationHandler
    )
    return registry


def build_cron_jobs() -> dict[str, type[Any]]:
    """Return the four Leader-only overdue/end-of-day cron handlers."""
    return dict(CRON_JOB_HANDLERS)


async def run_cron_job(name: str, container: AsyncContainer) -> None:
    """Execute one named cron job inside an isolated Dishka request scope."""
    handler_cls = CRON_JOB_HANDLERS[name]
    async with container() as scope:
        handler = await scope.get(handler_cls)
        await handler.execute()


async def _cron_job_loop(
    name: str,
    container: AsyncContainer,
    stop_event: asyncio.Event,
    interval_seconds: float,
) -> None:
    while not stop_event.is_set():
        try:
            await run_cron_job(name, container)
        except Exception as exc:
            logger.error(f"Cron job '{name}' failed: {exc}")
        try:
            await asyncio.wait_for(
                stop_event.wait(), timeout=interval_seconds
            )
        except TimeoutError:
            continue


async def _start_cron_jobs(container: AsyncContainer) -> None:
    stop_event = asyncio.Event()
    tasks = [
        asyncio.create_task(
            _cron_job_loop(
                name, container, stop_event, CRON_JOB_INTERVAL_SECONDS
            )
        )
        for name in CRON_JOB_HANDLERS
    ]
    _cron_state[id(container)] = (stop_event, tasks)
    logger.info(
        f"Leader cron jobs started: {', '.join(CRON_JOB_HANDLERS)}"
    )


async def _stop_cron_jobs(container: AsyncContainer) -> None:
    state = _cron_state.pop(id(container), None)
    if state is None:
        return
    stop_event, tasks = state
    stop_event.set()
    for task in tasks:
        if not task.done():
            task.cancel()
    for task in tasks:
        with contextlib.suppress(asyncio.CancelledError):
            await task


async def build_container() -> AsyncContainer:
    """Create the Worker's Dishka container."""
    return make_async_container(
        InfrastructureProvider(),
        UserProvider(),
        RbacProvider(),
        TeamProvider(),
        AuthProvider(),
        MeetingProvider(),
        HomeworkProvider(),
        DutyProvider(),
        PermissionRequestProvider(),
        ViolationProvider(),
        BonusPointProvider(),
        ZaloProvider(),
        BillingProvider(),
        ExpenseProvider(),
        ReminderProvider(),
        ReportProvider(),
        ChatbotProvider(),
    )


async def run_worker(container: AsyncContainer, stop_event: asyncio.Event) -> None:
    """Run outbox relay + cron coordinator until ``stop_event`` is set."""
    session_factory = await container.get(async_sessionmaker[AsyncSession])
    redis_client = await container.get(Redis)

    registry = build_registry()
    relay = OutboxRelayRunner(
        container=container,
        registry=registry,
        session_factory=session_factory,
        batch_size=settings.OUTBOX_BATCH_SIZE,
        poll_interval_seconds=settings.OUTBOX_POLL_INTERVAL_SECONDS,
        base_retry_seconds=settings.OUTBOX_BASE_RETRY_SECONDS,
        max_backoff_seconds=settings.OUTBOX_MAX_BACKOFF_SECONDS,
    )
    cron = WorkerCronCoordinator(
        redis_client=redis_client,
        container=container,
        start_jobs=_start_cron_jobs,
        stop_jobs=_stop_cron_jobs,
    )

    relay_task = asyncio.create_task(relay.run_forever(stop_event))
    cron_task = asyncio.create_task(cron.start())

    try:
        await stop_event.wait()
    finally:
        await cron.stop()
        for task in (relay_task, cron_task):
            if not task.done():
                task.cancel()
        for task in (relay_task, cron_task):
            try:
                await task
            except asyncio.CancelledError:
                pass


async def amain() -> None:
    container = await build_container()
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:  # pragma: no cover - non-POSIX platforms
            pass

    logger.info("Worker started: outbox relay + cron coordination")
    try:
        await run_worker(container, stop_event)
    finally:
        await container.close()
        logger.info("Worker stopped gracefully")


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
