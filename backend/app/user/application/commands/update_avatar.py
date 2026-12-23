"""UpdateAvatarCommandHandler — uploads avatar and persists its URL."""

from __future__ import annotations

from datetime import UTC, datetime

from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.application.dtos import UserResponseDto
from app.user.application.mappers import user_to_response
from app.user.application.ports import AvatarStoragePort, UserRepositoryPort


class UpdateAvatarCommandHandler:
    def __init__(
        self,
        repository: UserRepositoryPort,
        storage: AvatarStoragePort,
        unit_of_work: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._uow = unit_of_work

    async def execute(
        self,
        user_id: int,
        *,
        file_data: bytes,
        filename: str | None,
        content_type: str | None,
    ) -> UserResponseDto:
        if not file_data:
            raise ValidationDomainError("File ảnh đại diện không hợp lệ")

        async with self._uow:
            user = await self._repository.get_by_id(user_id)
            if user is None:
                raise EntityNotFoundError(
                    "Không tìm thấy người dùng", details={"user_id": user_id}
                )

            timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
            ext = (
                filename.rsplit(".", 1)[-1]
                if filename and "." in filename
                else "jpg"
            )
            key = f"avatars/{user_id}_{timestamp}.{ext}"
            avatar_url = await self._storage.upload_avatar(
                file_data, key, content_type or "image/jpeg"
            )
            user.update_avatar(avatar_url)
            self._uow.track(user, aggregate_type="user")
            updated = await self._repository.update(user)
            await self._uow.commit()
            return user_to_response(updated)


__all__ = ["UpdateAvatarCommandHandler"]
