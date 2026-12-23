"""Authentication domain service — strong temporary password generation."""

from __future__ import annotations

import secrets
import string

from app.auth.domain.entity import Account
from app.utils.password import hash_password


class AuthService:
    """Generates random temporary passwords and account aggregates."""

    _SYMBOLS = "@#$!%*?&"

    @classmethod
    def generate_strong_password(cls, length: int | None = None) -> str:
        size = length or 12
        chars = [
            secrets.choice(string.ascii_uppercase),
            secrets.choice(string.ascii_lowercase),
            secrets.choice(string.digits),
            secrets.choice(cls._SYMBOLS),
        ]
        alphabet = string.ascii_letters + string.digits + cls._SYMBOLS
        chars.extend(secrets.choice(alphabet) for _ in range(size - 4))
        secrets.SystemRandom().shuffle(chars)
        return "".join(chars)

    def create_account(self, *, user_id: int, email: str) -> tuple[str, Account]:
        password = self.generate_strong_password()
        account = Account.create_for_user(
            user_id=user_id,
            email=email,
            hash_password=hash_password(password),
            temporary_password=password,
        )
        return password, account


__all__ = ["AuthService"]
