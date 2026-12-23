"""GetUserByIdQueryHandler — user detail projection."""

from __future__ import annotations

from app.shared.domain.exceptions import EntityNotFoundError
from app.user.application.dtos import UserResponseDto
from app.user.application.ports import UserReadPort


class GetUserByIdQueryHandler:
    def __init__(self, read_port: UserReadPort) -> None:
        self._read_port = read_port

    async def execute(self, user_id: int) -> UserResponseDto:
        user = await self._read_port.get_user_detail(user_id)
        if user is None:
            raise EntityNotFoundError(
                "Không tìm thấy người dùng", details={"user_id": user_id}
            )
        return user


__all__ = ["GetUserByIdQueryHandler"]
