"""
Helper for opening an isolated Dishka REQUEST scope for background asyncio tasks.
Ensures background notification workers use DI-managed collaborators and a fresh
SQLAlchemy Session rather than sharing the HTTP request's session.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from dishka import AsyncContainer, Scope

from app.shared.infrastructure.request_context import get_app_container


@asynccontextmanager
async def background_request_container() -> AsyncIterator[AsyncContainer]:
    """Open an isolated REQUEST-scoped Dishka container for a background task."""
    app_container = get_app_container()
    if app_container is None:
        raise RuntimeError("Dishka app container has not been initialized")

    async with app_container(scope=Scope.REQUEST) as request_container:
        yield request_container
