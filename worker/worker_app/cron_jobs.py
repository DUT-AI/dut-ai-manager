"""``arq.cron`` job functions guarded by a single-execution Redis lock."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.duty.application.commands import CheckOverdueDutiesCommandHandler
from app.homework.application.commands import (
    CheckOverdueHomeworkCommandHandler,
    ReconcileActiveHomeworksCommandHandler,
)
from app.meeting.application.commands import (
    CheckEvaluationDeadlineCommandHandler,
    CheckMeetingAttendanceCommandHandler,
)
from app.reminder.application.commands import (
    CleanExpiredNotificationsCommandHandler,
    ScanAndSendRemindersCommandHandler,
)
from app.report.application.commands import (
    FinalizePreviousMonthTitlesCommandHandler,
    resolve_previous_month_vn,
)
from arq.connections import ArqRedis
from dishka import AsyncContainer
from loguru import logger


async def run_leader_cron[HandlerT](
    ctx: dict[str, Any],
    job_name: str,
    handler_cls: type[HandlerT],
) -> Any:
    """Execute a cron handler only once per Redis job cycle."""
    redis = ctx.get("redis")
    if not isinstance(redis, ArqRedis):
        raise RuntimeError("Worker Redis pool is not initialized in ctx")

    job_id = ctx.get("job_id")
    cycle_id = job_id if isinstance(job_id, str) and job_id else (
        f"{job_name}:{datetime.now(UTC).timestamp()}"
    )
    lock_key = f"dut_ai:worker:cron:{job_name}:{cycle_id}"
    acquired = await redis.set(lock_key, "1", nx=True, ex=60)
    if not acquired:
        logger.info(
            f"Cron job '{job_name}' skipped for cycle {cycle_id}: lock already held"
        )
        return None

    container = ctx.get("container")
    if not isinstance(container, AsyncContainer):
        raise RuntimeError("Worker container is not initialized in ctx")

    async with container() as scope:
        handler = await scope.get(handler_cls)
        return await handler.execute()


async def cron_meeting_attendance_end_of_day(ctx: dict[str, Any]) -> Any:
    return await run_leader_cron(
        ctx,
        "cron_meeting_attendance_end_of_day",
        CheckMeetingAttendanceCommandHandler,
    )


async def cron_meeting_evaluation_overdue(ctx: dict[str, Any]) -> Any:
    return await run_leader_cron(
        ctx,
        "cron_meeting_evaluation_overdue",
        CheckEvaluationDeadlineCommandHandler,
    )


async def cron_homework_overdue_scan(ctx: dict[str, Any]) -> Any:
    return await run_leader_cron(
        ctx,
        "cron_homework_overdue_scan",
        CheckOverdueHomeworkCommandHandler,
    )


async def cron_homework_reconcile(ctx: dict[str, Any]) -> Any:
    return await run_leader_cron(
        ctx,
        "cron_homework_reconcile",
        ReconcileActiveHomeworksCommandHandler,
    )


async def cron_duty_overdue_scan(ctx: dict[str, Any]) -> Any:
    return await run_leader_cron(
        ctx,
        "cron_duty_overdue_scan",
        CheckOverdueDutiesCommandHandler,
    )


async def cron_reminder_scan_and_send(ctx: dict[str, Any]) -> Any:
    return await run_leader_cron(
        ctx,
        "cron_reminder_scan_and_send",
        ScanAndSendRemindersCommandHandler,
    )


async def cron_reminder_housekeeping(ctx: dict[str, Any]) -> Any:
    return await run_leader_cron(
        ctx,
        "cron_reminder_housekeeping",
        CleanExpiredNotificationsCommandHandler,
    )


async def cron_monthly_title_finalize(ctx: dict[str, Any]) -> Any:
    """Finalize previous month's stats & titles on day 1 (VN) with a 48h monthly Redis lock."""
    day_vn, prev_month, prev_year = resolve_previous_month_vn()
    if day_vn != 1:
        return None

    redis = ctx.get("redis")
    if not isinstance(redis, ArqRedis):
        raise RuntimeError("Worker Redis pool is not initialized in ctx")

    lock_key = (
        f"dut_ai:worker:cron:monthly_title_finalize:{prev_year}-{prev_month:02d}"
    )
    acquired = await redis.set(lock_key, "1", nx=True, ex=172800)
    if not acquired:
        logger.info(
            f"Monthly title finalization already executed for {prev_month:02d}/{prev_year}"
        )
        return None

    container = ctx.get("container")
    if not isinstance(container, AsyncContainer):
        raise RuntimeError("Worker container is not initialized in ctx")

    async with container() as scope:
        handler = await scope.get(FinalizePreviousMonthTitlesCommandHandler)
        return await handler.execute()


__all__ = [
    "cron_duty_overdue_scan",
    "cron_homework_overdue_scan",
    "cron_homework_reconcile",
    "cron_meeting_attendance_end_of_day",
    "cron_meeting_evaluation_overdue",
    "cron_monthly_title_finalize",
    "cron_reminder_housekeeping",
    "cron_reminder_scan_and_send",
    "run_leader_cron",
]
