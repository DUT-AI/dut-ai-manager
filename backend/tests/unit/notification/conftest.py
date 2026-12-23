"""Wire the shared fixtures from ``tests/fixtures`` into this unit test package.

``fake_uow`` (``FakeAsyncUnitOfWork``) is defined once in
``tests/fixtures/async_uow.py``; importing the fixture function into a conftest
module registers it for every test in this directory.
"""

from tests.fixtures.async_uow import fake_uow  # noqa: F401

__all__ = ["fake_uow"]
