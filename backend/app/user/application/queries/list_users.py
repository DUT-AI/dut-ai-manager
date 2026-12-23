"""ListUsersQueryHandler — paginated read projection."""

from __future__ import annotations

from app.user.application.dtos import UserResponseDto, UserStatus
from app.user.application.ports import UserReadPort


class ListUsersQueryHandler:
    def __init__(self, read_port: UserReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        *,
        page: int,
        page_size: int,
        keyword: str | None = None,
        role: str | None = None,
        status: UserStatus | None = None,
    ) -> tuple[list[UserResponseDto], int]:
        return await self._read_port.list_users(
            page=page,
            page_size=page_size,
            keyword=keyword,
            role=role,
            status=status,
        )


__all__ = ["ListUsersQueryHandler"]
