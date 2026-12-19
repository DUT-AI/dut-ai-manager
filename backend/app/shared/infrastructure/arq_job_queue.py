"""Arq-backed implementation of ``JobQueuePort`` for the backend producer."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from arq.connections import ArqRedis, RedisSettings, create_pool

from app.core.config import settings
from app.shared.domain.job_queue import JobQueuePort


class ArqJobQueueAdapter(JobQueuePort):
    """Enqueue Direct Redis Jobs through an ``arq`` Redis pool."""

    def __init__(self, redis_settings: RedisSettings | None = None) -> None:
        self._redis_settings = redis_settings or RedisSettings.from_dsn(
            settings.REDIS_URL
        )
        self._pool: ArqRedis | None = None

    async def _get_pool(self) -> ArqRedis:
        if self._pool is None:
            self._pool = await create_pool(self._redis_settings)
        return self._pool

    async def enqueue(
        self,
        job_name: str,
        *args: object,
        defer_by: timedelta | None = None,
        job_id: str | None = None,
        **kwargs: object,
    ) -> str | None:
        pool = await self._get_pool()
        extra_kwargs: dict[str, Any] = dict(kwargs)
        job = await pool.enqueue_job(
            job_name,
            *args,
            _job_id=job_id,
            _defer_by=defer_by,
            **extra_kwargs,
        )
        return job.job_id if job is not None else None

    async def aclose(self) -> None:
        if self._pool is not None:
            await self._pool.aclose(close_connection_pool=True)
            self._pool = None


__all__ = ["ArqJobQueueAdapter"]
