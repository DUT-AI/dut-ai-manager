"""Async write repository for the ``auth`` Account aggregate."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.application.ports import AccountRepositoryPort
from app.auth.domain.entity import Account
from app.auth.infrastructure.model import AccountModel


class AsyncAccountRepository(AccountRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, account: Account) -> Account:
        model = AccountModel.from_entity(account)
        self._session.add(model)
        await self._session.flush()
        account.id = model.id
        account.created_at = model.created_at
        account.updated_at = model.updated_at
        return account

    async def update(self, account: Account) -> Account:
        if account.id is None:
            return account
        model = await self._session.get(AccountModel, account.id)
        if model is None:
            return account
        model.hash_password = account.hash_password
        model.user_id = account.user_id
        model.is_deleted = account.is_deleted
        self._session.add(model)
        await self._session.flush()
        account.updated_at = model.updated_at
        return account

    async def get_by_id(self, account_id: int) -> Account | None:
        model = await self._session.get(AccountModel, account_id)
        if model is None or model.is_deleted:
            return None
        return model.to_entity()

    async def get_by_user_id(self, user_id: int) -> Account | None:
        model = (
            await self._session.scalars(
                select(AccountModel).where(
                    AccountModel.user_id == user_id,
                    AccountModel.is_deleted.is_(False),
                )
            )
        ).first()
        return model.to_entity() if model is not None else None


__all__ = ["AsyncAccountRepository"]
