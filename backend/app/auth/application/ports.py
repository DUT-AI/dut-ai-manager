"""Application ports implemented by ``auth`` infrastructure adapters."""

from __future__ import annotations

from typing import Protocol

from app.auth.domain.entity import Account


class AccountRepositoryPort(Protocol):
    async def add(self, account: Account) -> Account: ...

    async def update(self, account: Account) -> Account: ...

    async def get_by_id(self, account_id: int) -> Account | None: ...

    async def get_by_user_id(self, user_id: int) -> Account | None: ...


__all__ = ["AccountRepositoryPort"]
