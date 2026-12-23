"""ChangePasswordCommandHandler — verify old password and update hash."""

from __future__ import annotations

from app.auth.application.ports import AccountRepositoryPort
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.utils.password import get_password_hash, verify_password


class ChangePasswordCommandHandler:
    def __init__(
        self, account_repository: AccountRepositoryPort, uow: AsyncUnitOfWork
    ) -> None:
        self._account_repository = account_repository
        self._uow = uow

    async def execute(
        self,
        user_id: int,
        old_password: str,
        new_password: str,
        confirm_password: str | None = None,
    ) -> bool:
        if confirm_password is not None and new_password != confirm_password:
            raise ValidationDomainError("Mật khẩu xác nhận không khớp")
        if not new_password:
            raise ValidationDomainError("Mật khẩu mới không được để trống")

        async with self._uow:
            account = await self._account_repository.get_by_user_id(user_id)
            if account is None:
                raise EntityNotFoundError(
                    "Không tìm thấy tài khoản", details={"user_id": user_id}
                )
            if not verify_password(old_password, account.hash_password):
                raise ValidationDomainError("Mật khẩu cũ không đúng")
            account.change_password(get_password_hash(new_password))
            await self._account_repository.update(account)
            await self._uow.commit()
        return True


__all__ = ["ChangePasswordCommandHandler"]
