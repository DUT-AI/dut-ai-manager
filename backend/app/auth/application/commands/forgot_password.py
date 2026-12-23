"""ForgotPasswordCommandHandler — reset password and emit Outbox event."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.auth.application.ports import AccountRepositoryPort
from app.auth.domain.service import AuthService
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort
from app.utils.password import get_password_hash


class ForgotPasswordCommandHandler:
    def __init__(
        self,
        account_repository: AccountRepositoryPort,
        user_query: UserQueryPort,
        uow: AsyncUnitOfWork,
        auth_service: AuthService | None = None,
    ) -> None:
        self._account_repository = account_repository
        self._user_query = user_query
        self._uow = uow
        self._auth_service = auth_service or AuthService()

    async def execute(self, email: str) -> bool:
        summary = await self._user_query.get_summary_by_email(email)
        if summary is None:
            raise EntityNotFoundError(
                "Email không tồn tại trong hệ thống", details={"email": email}
            )
        if not summary.is_active:
            raise ValidationDomainError("Tài khoản này đang bị khóa")

        new_password = self._auth_service.generate_strong_password()
        expires_at = datetime.now(UTC) + timedelta(minutes=15)
        async with self._uow:
            account = await self._account_repository.get_by_user_id(summary.id)
            if account is None:
                raise EntityNotFoundError(
                    "Không tìm thấy tài khoản tương ứng",
                    details={"user_id": summary.id},
                )
            account.reset_password(
                email=summary.email,
                new_hash_password=get_password_hash(new_password),
                temporary_password=new_password,
                expires_at=expires_at,
            )
            saved = await self._account_repository.update(account)
            self._uow.track(saved, aggregate_type="account")
            await self._uow.commit()
        return True


__all__ = ["ForgotPasswordCommandHandler"]
