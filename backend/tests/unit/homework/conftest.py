"""Wire the shared fixtures from ``tests/fixtures`` into this unit test package.

The fixture definitions live in ``tests/fixtures/async_uow.py`` and
``tests/fixtures/homework_fixtures.py`` and are reused here unchanged; importing
the fixture functions into a conftest module registers them for this directory.
"""

from tests.fixtures.async_uow import fake_uow
from tests.fixtures.homework_fixtures import (
    fake_quiz_api,
    in_memory_assignee_repo,
    in_memory_exercise_repo,
    in_memory_homework_repo,
    in_memory_submission_repo,
    spy_event_bus,
)

__all__ = [
    "fake_uow",
    "fake_quiz_api",
    "in_memory_assignee_repo",
    "in_memory_exercise_repo",
    "in_memory_homework_repo",
    "in_memory_submission_repo",
    "spy_event_bus",
]
