"""Account aggregate root — pure Pydantic domain, no framework imports."""

from __future__ import annotations

from datetime import datetime

from app.auth.contracts import AccountCreatedEvent, PasswordResetRequestedEvent
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.exceptions import ValidationDomainError


class Account(AggregateRoot[int]):
    """Authentication account aggregate bound 1-to-1 to a user id."""

    user_id: int | None = None
    hash_password: str
    is_deleted: bool = False

    @classmethod
    def create_for_user(
        cls,
        *,
        user_id: int,
        email: str,
        hash_password: str,
        temporary_password: str,
    ) -> Account:
        if user_id <= 0:
            raise ValidationDomainError(
                "Mã người dùng không hợp lệ", details={"user_id": user_id}
            )
        if not hash_password:
            raise ValidationDomainError("Mật khẩu đã băm không được để trống")
        account = cls(user_id=user_id, hash_password=hash_password)
        account.record_event(
            AccountCreatedEvent(
                user_id=user_id,
                email=email,
                temporary_password=temporary_password,
            )
        )
        return account

    def change_password(self, new_hash_password: str) -> None:
        if not new_hash_password:
            raise ValidationDomainError("Mật khẩu mới không được để trống")
        self.hash_password = new_hash_password

    def reset_password(
        self,
        *,
        email: str,
        new_hash_password: str,
        temporary_password: str,
        expires_at: datetime,
    ) -> None:
        if not new_hash_password:
            raise ValidationDomainError("Mật khẩu mới không được để trống")
        self.hash_password = new_hash_password
        if self.user_id is None:
            raise ValidationDomainError("Tài khoản chưa gắn với người dùng")
        self.record_event(
            PasswordResetRequestedEvent(
                user_id=self.user_id,
                email=email,
                reset_token=temporary_password,
                expires_at=expires_at,
            )
        )


__all__ = ["Account"]
