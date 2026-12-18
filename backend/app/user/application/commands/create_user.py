"""CreateUserCommandHandler — creates a user aggregate and outbox event."""

from __future__ import annotations

from datetime import UTC, datetime

from app.shared.domain.exceptions import ResourceConflictError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.application.dtos import UserCreate, UserResponseDto
from app.user.application.mappers import user_to_response
from app.user.application.ports import UserRepositoryPort
from app.user.domain.entity import User


class CreateUserCommandHandler:
    def __init__(self, repository: UserRepositoryPort, unit_of_work: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = unit_of_work

    async def execute(self, data: UserCreate) -> UserResponseDto:
        async with self._uow:
            existing = await self._repository.get_by_email(data.email)
            if existing is not None:
                raise ResourceConflictError(
                    "Email đã tồn tại",
                    details={"email": data.email},
                )

            user = User.register(
                name=data.name,
                email=data.email,
                phone_number=data.phone_number,
                timezone=data.timezone,
                discord_id=data.discord_id,
                status=data.status,
                role_ids=list(data.role_ids),
            )
            user.created_at = datetime.now(UTC)
            user.updated_at = datetime.now(UTC)
            saved = await self._repository.add(user)
            self._uow.track(saved, aggregate_type="user")
            await self._uow.commit()
            return user_to_response(saved)


__all__ = ["CreateUserCommandHandler"]
