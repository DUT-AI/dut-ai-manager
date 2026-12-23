"""Shared fixtures for meeting unit tests.

Re-exports the shared ``fake_uow`` fixture (``FakeAsyncUnitOfWork``) from
``tests.fixtures.async_uow`` so every test in this package can request it.
"""

from tests.fixtures.async_uow import fake_uow  # noqa: F401

__all__ = ["fake_uow"]
