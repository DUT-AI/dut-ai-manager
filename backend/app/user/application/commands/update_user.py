"""UpdateUserCommandHandler — administrative profile update."""

from __future__ import annotations

from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ResourceConflictError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.application.dtos import UserResponseDto, UserUpdate
from app.user.application.mappers import user_to_response
from app.user.application.ports import UserRepositoryPort
from app.user.domain.entity import User


class UpdateUserCommandHandler:
    def __init__(
        self, repository: UserRepositoryPort, unit_of_work: AsyncUnitOfWork
    ) -> None:
        self._repository = repository
        self._uow = unit_of_work

    async def _validate_email(self, user_id: int, data: UserUpdate) -> None:
        if data.email is None:
            return
        other = await self._repository.get_by_email(str(data.email))
        if other is not None and other.id != user_id:
            raise ResourceConflictError(
                "Email đã tồn tại", details={"email": str(data.email)}
            )

    async def _validate_card_code(
        self, user_id: int, data: UserUpdate
    ) -> None:
        if data.check_in_card_code is None:
            return
        code = data.check_in_card_code.strip()
        if not code:
            return
        other = await self._repository.get_by_check_in_card_code(code)
        if other is not None and other.id != user_id:
            raise ValidationDomainError(
                "Mã thẻ check-in đã được người khác sử dụng"
            )

    @staticmethod
    def _validate_timezone(data: UserUpdate) -> None:
        if "timezone" in data.model_fields_set and data.timezone is None:
            raise ValidationDomainError("Múi giờ không được để trống")

    @staticmethod
    def _apply_profile_fields(user: User, data: UserUpdate) -> None:
        fields = data.model_fields_set
        if "name" in fields:
            user.update_profile(name=data.name)
        if "email" in fields:
            user.update_profile(email=data.email)
        if "phone_number" in fields:
            user.update_profile(phone_number=data.phone_number)
        if "timezone" in fields:
            user.update_profile(timezone=data.timezone)
        if "discord_id" in fields:
            user.update_profile(discord_id=data.discord_id)
        if "check_in_card_code" in fields:
            user.update_profile(check_in_card_code=data.check_in_card_code)
        if "status" in fields and data.status is not None:
            user.update_profile(status=data.status)

    async def execute(
        self, user_id: int, data: UserUpdate
    ) -> UserResponseDto:
        async with self._uow:
            user = await self._repository.get_by_id(user_id)
            if user is None:
                raise EntityNotFoundError(
                    "Không tìm thấy người dùng", details={"user_id": user_id}
                )
            await self._validate_email(user_id, data)
            await self._validate_card_code(user_id, data)
            self._validate_timezone(data)
            self._apply_profile_fields(user, data)
            self._uow.track(user, aggregate_type="user")
            updated = await self._repository.update(user)
            await self._uow.commit()
            return user_to_response(updated)


__all__ = ["UpdateUserCommandHandler"]
