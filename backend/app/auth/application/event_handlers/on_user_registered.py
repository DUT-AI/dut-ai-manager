"""Outbox consumer: idempotently provision RBAC + auth account for a new user."""

from __future__ import annotations

from app.auth.application.commands.create_account import (
    CreateAccountCommandHandler,
)
from app.rbac.contracts import RbacAssignmentPort
from app.shared.domain.outbox import OutboxEventRecord
from app.user.contracts import UserRegisteredEvent


class OnUserRegisteredHandler:
    def __init__(
        self,
        rbac_assignment: RbacAssignmentPort,
        create_account: CreateAccountCommandHandler,
    ) -> None:
        self._rbac_assignment = rbac_assignment
        self._create_account = create_account

    async def handle(self, event: OutboxEventRecord) -> None:
        payload = UserRegisteredEvent.model_validate(event.payload)
        await self._rbac_assignment.assign_default_role(payload.user_id)
        await self._create_account.execute(
            user_id=payload.user_id, email=payload.email
        )


UserRegisteredHandler = OnUserRegisteredHandler

__all__ = ["OnUserRegisteredHandler", "UserRegisteredHandler"]
