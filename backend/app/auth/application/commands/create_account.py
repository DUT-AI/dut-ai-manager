"""CreateAccountCommandHandler — idempotent account provisioning."""

from __future__ import annotations

from app.auth.application.ports import AccountRepositoryPort
from app.auth.domain.entity import Account
from app.auth.domain.service import AuthService
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class CreateAccountCommandHandler:
    def __init__(
        self,
        account_repository: AccountRepositoryPort,
        uow: AsyncUnitOfWork,
        auth_service: AuthService | None = None,
    ) -> None:
        self._account_repository = account_repository
        self._uow = uow
        self._auth_service = auth_service or AuthService()

    async def execute(self, *, user_id: int, email: str) -> Account | None:
        async with self._uow:
            existing = await self._account_repository.get_by_user_id(user_id)
            if existing is not None:
                return None
            _, account = self._auth_service.create_account(
                user_id=user_id, email=email
            )
            saved = await self._account_repository.add(account)
            self._uow.track(saved, aggregate_type="account")
            await self._uow.commit()
            return saved


__all__ = ["CreateAccountCommandHandler"]
