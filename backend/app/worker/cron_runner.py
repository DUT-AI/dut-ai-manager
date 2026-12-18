"""One-Worker exclusive Cron coordination on top of a Redis leader lock.

Every Worker starts this coordinator, but only the single process holding
``dut_ai:worker:cron_leader_lock`` executes the registered cron jobs. The lock
TTL is renewed by a heartbeat; a graceful stop releases the lock immediately so
a standby Worker takes over without waiting for the TTL to expire.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from dishka import AsyncContainer
from loguru import logger
from redis.asyncio import Redis

from app.core.scheduler_coordinator import RedisSchedulerCoordinator
from app.core.scheduler_types import LeaderRole

CronJobsHook = Callable[[AsyncContainer], Awaitable[None]]


async def _default_start_jobs(container: AsyncContainer) -> None:
    """Attach cron jobs.

    Business cron jobs live in ``app.jobs`` and still depend on the legacy sync
    core, so they are intentionally re-attached in Phases 3-6 once each module
    migrates. The leader-election mechanism itself is fully active in Phase 2.
    """
    logger.warning(
        "Cron jobs are not attached yet; business modules migrate in Phases 3-6."
    )


async def _default_stop_jobs(container: AsyncContainer) -> None:
    """Detach cron jobs (no-op until ``app.jobs`` is migrated)."""
    return None


class WorkerCronCoordinator:
    """Elect exactly one Leader Worker that executes the cron jobs."""

    def __init__(
        self,
        redis_client: Redis,
        container: AsyncContainer,
        *,
        lock_key: str = "dut_ai:worker:cron_leader_lock",
        lock_ttl: int = 30,
        heartbeat_interval: float = 10.0,
        standby_poll_interval: float = 1.0,
        start_jobs: CronJobsHook | None = None,
        stop_jobs: CronJobsHook | None = None,
    ) -> None:
        self._container = container
        self._leader = RedisSchedulerCoordinator(
            redis_client=redis_client,
            dishka_container=container,
            lock_key=lock_key,
            lock_ttl=lock_ttl,
            heartbeat_interval=int(heartbeat_interval),
            standby_poll_interval=int(standby_poll_interval),
        )
        self._heartbeat_interval = heartbeat_interval
        self._standby_poll_interval = standby_poll_interval
        self._start_jobs = start_jobs or _default_start_jobs
        self._stop_jobs = stop_jobs or _default_stop_jobs
        self._running = False
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._standby_task: asyncio.Task[None] | None = None

    @property
    def is_leader(self) -> bool:
        return self._leader.role == LeaderRole.LEADER

    @property
    def role(self) -> LeaderRole:
        return self._leader.role

    async def start(self) -> None:
        """Try to become Leader, otherwise wait in standby for failover."""
        self._running = True
        if await self._leader.acquire_leadership():
            await self._become_leader()
        else:
            self._standby_task = asyncio.create_task(self._standby_loop())

    async def stop(self) -> None:
        """Step down, stop cron jobs and release the lock for a standby."""
        self._running = False

        tasks = [
            task
            for task in (self._heartbeat_task, self._standby_task)
            if task is not None and not task.done()
        ]
        for task in tasks:
            task.cancel()
        for task in tasks:
            try:
                await task
            except asyncio.CancelledError:
                pass

        if self.is_leader:
            await self._stop_jobs(self._container)
            await self._leader.release_leadership()

    async def _become_leader(self) -> None:
        logger.info("WorkerCronCoordinator: this Worker is now the CRON LEADER")
        await self._start_jobs(self._container)
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())

    async def _heartbeat_loop(self) -> None:
        while self._running and self.is_leader:
            await asyncio.sleep(self._heartbeat_interval)
            if not self._running or not self.is_leader:
                return
            if await self._leader.renew_leadership():
                continue

            logger.warning(
                "WorkerCronCoordinator: leader lock lost, demoting to STANDBY"
            )
            await self._stop_jobs(self._container)
            await self._leader.release_leadership()
            self._standby_task = asyncio.create_task(self._standby_loop())
            return

    async def _standby_loop(self) -> None:
        while self._running and not self.is_leader:
            await asyncio.sleep(self._standby_poll_interval)
            if not self._running or self.is_leader:
                return
            if await self._leader.acquire_leadership():
                await self._become_leader()
                return


__all__ = ["WorkerCronCoordinator"]
