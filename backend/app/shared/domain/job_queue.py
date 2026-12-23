"""Pure domain port for pushing asynchronous jobs to the standalone Worker."""

from __future__ import annotations

from datetime import timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class JobQueuePort(Protocol):
    """Producer-side contract for enqueueing Direct Redis Jobs."""

    async def enqueue(
        self,
        job_name: str,
        *args: object,
        defer_by: timedelta | None = None,
        job_id: str | None = None,
        **kwargs: object,
    ) -> str | None: ...


__all__ = ["JobQueuePort"]
