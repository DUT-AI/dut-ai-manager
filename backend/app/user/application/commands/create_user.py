"""CreateUserCommandHandler — creates a user aggregate and outbox event."""

from __future__ import annotations

from datetime import UTC, datetime

from app.shared.domain.exceptions import (
    ResourceConflictError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.application.dtos import UserCreate, UserResponseDto
from app.user.application.mappers import user_to_response
from app.user.application.ports import UserReadPort, UserRepositoryPort
from app.user.contracts import UserRoleAssignmentPort
from app.user.domain.entity import User


class CreateUserCommandHandler:
    def __init__(
        self,
        repository: UserRepositoryPort,
        unit_of_work: AsyncUnitOfWork,
        role_assignment: UserRoleAssignmentPort,
        read_port: UserReadPort,
    ) -> None:
        self._repository = repository
        self._uow = unit_of_work
        self._role_assignment = role_assignment
        self._read_port = read_port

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
            if saved.id is None:
                raise ValidationDomainError("Không thể tạo người dùng")
            if data.role_ids:
                await self._role_assignment.replace_user_roles(
                    saved.id, data.role_ids
                )
            else:
                await self._role_assignment.ensure_default_role(saved.id)
            self._uow.track(saved, aggregate_type="user")
            await self._uow.commit()
            detail = await self._read_port.get_user_detail(saved.id)
            return detail or user_to_response(saved)


__all__ = ["CreateUserCommandHandler"]
