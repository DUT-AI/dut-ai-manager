"""Test fixtures package."""

from tests.fixtures.async_uow import FakeAsyncUnitOfWork, fake_uow
from tests.fixtures.homework_fixtures import (
    FakeQuizApiClient,
    SpyEventBus,
    fake_quiz_api,
    in_memory_assignee_repo,
    in_memory_homework_repo,
    in_memory_submission_repo,
    spy_event_bus,
)

__all__ = [
    "FakeAsyncUnitOfWork",
    "FakeQuizApiClient",
    "SpyEventBus",
    "fake_quiz_api",
    "fake_uow",
    "in_memory_assignee_repo",
    "in_memory_homework_repo",
    "in_memory_submission_repo",
    "spy_event_bus",
]
