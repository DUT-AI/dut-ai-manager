"""UpdateMeCommandHandler — updates the authenticated user's own profile."""

from __future__ import annotations

from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.application.dtos import UserResponseDto, UserSettingsUpdate
from app.user.application.mappers import user_to_response
from app.user.application.ports import UserRepositoryPort


class UpdateMeCommandHandler:
    def __init__(self, repository: UserRepositoryPort, unit_of_work: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = unit_of_work

    async def execute(self, user_id: int, data: UserSettingsUpdate) -> UserResponseDto:
        async with self._uow:
            user = await self._repository.get_by_id(user_id)
            if user is None:
                raise EntityNotFoundError(
                    "Không tìm thấy người dùng", details={"user_id": user_id}
                )

            fields = data.model_fields_set
            if "timezone" in fields and not data.timezone:
                raise ValidationDomainError("Múi giờ không được để trống")

            if "name" in fields:
                user.update_profile(name=data.name)
            if "phone_number" in fields:
                user.update_profile(phone_number=data.phone_number)
            if "avatar_url" in fields:
                user.update_profile(avatar_url=data.avatar_url)
            if "discord_id" in fields:
                user.update_profile(discord_id=data.discord_id)
            if "check_in_card_code" in fields:
                user.update_profile(
                    check_in_card_code=data.check_in_card_code
                )
            if "timezone" in fields:
                user.update_profile(timezone=data.timezone)
            self._uow.track(user, aggregate_type="user")
            updated = await self._repository.update(user)
            await self._uow.commit()
            return user_to_response(updated)


__all__ = ["UpdateMeCommandHandler"]
