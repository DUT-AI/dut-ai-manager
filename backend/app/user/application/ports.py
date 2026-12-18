"""Application-layer ports implemented by ``user`` infrastructure adapters."""

from __future__ import annotations

from typing import Protocol

from app.user.application.dtos import UserOptionDto, UserResponseDto, UserStatus
from app.user.domain.entity import User


class UserRepositoryPort(Protocol):
    async def add(self, user: User) -> User: ...

    async def update(self, user: User) -> User: ...

    async def get_by_id(self, user_id: int) -> User | None: ...

    async def get_by_email(self, email: str) -> User | None: ...

    async def get_by_check_in_card_code(self, code: str) -> User | None: ...


class UserReadPort(Protocol):
    async def list_users(
        self,
        *,
        page: int,
        page_size: int,
        keyword: str | None = None,
        role: str | None = None,
        status: UserStatus | None = None,
    ) -> tuple[list[UserResponseDto], int]: ...

    async def get_user_detail(self, user_id: int) -> UserResponseDto | None: ...

    async def list_options(self) -> list[UserOptionDto]: ...


class AvatarStoragePort(Protocol):
    async def upload_avatar(
        self, file_data: bytes, filename: str, content_type: str
    ) -> str: ...
