"""Integration tests for the standalone ``arq`` Worker lifecycle and jobs."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from arq.connections import RedisSettings, create_pool
from dishka import AsyncContainer
from sqlalchemy import select
from worker_app.container import build_container
from worker_app.cron_jobs import (
    cron_duty_overdue_scan,
    cron_homework_overdue_scan,
    cron_meeting_attendance_end_of_day,
    cron_meeting_evaluation_overdue,
    cron_reminder_housekeeping,
    cron_reminder_scan_and_send,
)
from worker_app.jobs import (
    replay_dead_letter_job,
    send_web_push_job,
    trigger_reminder_scan_job,
)
from worker_app.settings import WorkerSettings, shutdown, startup

from app.core.config import settings
from app.shared.domain.job_queue import JobQueuePort
from app.shared.domain.outbox import OutboxStatus
from app.shared.infrastructure.arq_job_queue import ArqJobQueueAdapter
from app.shared.infrastructure.outbox_model import OutboxEventModel
from tests.integration.helpers import seed_dead_letter_event


def _redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(settings.REDIS_URL)


@pytest.mark.asyncio
async def test_worker_startup_and_shutdown_lifecycle(isolated_database) -> None:
    pool = await create_pool(_redis_settings())
    lock_key = "dut_ai:worker:cron_leader_lock"
    await pool.delete(lock_key)
    ctx: dict[str, object] = {"redis": pool}
    try:
        await startup(ctx)
        container = ctx["container"]
        relay_task = ctx["relay_task"]
        coordinator = ctx["coordinator"]
        assert isinstance(container, AsyncContainer)
        assert isinstance(relay_task, asyncio.Task)
        assert not relay_task.done()
        assert coordinator.is_leader is True

        await shutdown(ctx)
        assert relay_task.done()
        assert coordinator.is_leader is False
        assert await pool.get(lock_key) is None
    finally:
        await pool.aclose(close_connection_pool=True)


@pytest.mark.asyncio
async def test_job_queue_port_enqueues_and_direct_jobs_execute(
    isolated_database, sync_session_factory
) -> None:
    adapter = ArqJobQueueAdapter(_redis_settings())
    pool = await create_pool(_redis_settings())
    job_id = f"worker-test:{uuid.uuid4().hex}"
    try:
        assert isinstance(adapter, JobQueuePort)
        enqueued_id = await adapter.enqueue(
            "trigger_reminder_scan_job",
            job_id=job_id,
        )
        assert enqueued_id == job_id
        assert await pool.zscore("arq:queue", job_id) is not None
        assert await adapter.enqueue(
            "trigger_reminder_scan_job",
            job_id=job_id,
        ) is None

        container = await build_container()
        try:
            ctx: dict[str, object] = {
                "container": container,
                "redis": pool,
                "job_id": job_id,
            }
            reminder_result = await trigger_reminder_scan_job(ctx)
            assert reminder_result.total_tasks_scanned >= 0

            push_result = await send_web_push_job(
                ctx,
                user_id=1,
                title="Worker test push",
                content="Worker direct job content",
                url="/dashboard/notifications",
            )
            assert push_result.sent_count == 0

            event_id = seed_dead_letter_event(sync_session_factory)
            replayed = await replay_dead_letter_job(ctx, str(event_id))
            assert replayed.status == OutboxStatus.PENDING
            assert replayed.retry_count == 0
            with sync_session_factory() as session:
                model = session.scalars(
                    select(OutboxEventModel).where(
                        OutboxEventModel.id == event_id
                    )
                ).first()
                assert model is not None
                assert model.status == OutboxStatus.PENDING.value
        finally:
            await container.close()
    finally:
        await adapter.aclose()
        await pool.aclose(close_connection_pool=True)


@pytest.mark.asyncio
async def test_six_arq_cron_jobs_run_once_per_cycle(
    isolated_database,
) -> None:
    assert [job.name for job in WorkerSettings.cron_jobs] == [
        "cron_meeting_attendance_end_of_day",
        "cron_meeting_evaluation_overdue",
        "cron_homework_overdue_scan",
        "cron_duty_overdue_scan",
        "cron_reminder_scan_and_send",
        "cron_reminder_housekeeping",
    ]
    assert [fn.__name__ for fn in WorkerSettings.functions] == [
        "sync_homework_job",
        "rescan_all_homeworks_job",
        "send_web_push_job",
        "trigger_reminder_scan_job",
        "replay_dead_letter_job",
    ]

    pool = await create_pool(_redis_settings())
    container = await build_container()
    cycle_id = f"worker-cron-cycle:{uuid.uuid4().hex}"
    ctx: dict[str, object] = {
        "container": container,
        "redis": pool,
        "job_id": cycle_id,
    }
    cron_functions = [
        cron_meeting_attendance_end_of_day,
        cron_meeting_evaluation_overdue,
        cron_homework_overdue_scan,
        cron_duty_overdue_scan,
        cron_reminder_scan_and_send,
        cron_reminder_housekeeping,
    ]
    try:
        for cron_fn in cron_functions:
            first = await cron_fn(ctx)
            second = await cron_fn(ctx)
            assert first is not None
            assert second is None
    finally:
        await container.close()
        await pool.aclose(close_connection_pool=True)
