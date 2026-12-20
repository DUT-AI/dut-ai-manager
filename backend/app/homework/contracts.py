"""Public contract for the ``homework`` module (Tier 4 — depends_on: ["user", "team"])."""

from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal
from app.shared.domain.events import IntegrationEvent


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class HomeworkSummaryDto(_FrozenDto):
    id: int
    title: str
    assignee_deadline: datetime | None


class UserHomeworkComplianceDto(_FrozenDto):
    homework_id: int
    user_id: int
    deadline: datetime
    is_submitted: bool


class HomeworkQueryPort(Protocol):
    async def get_homework_for_user(
        self, homework_id: int, user_id: int
    ) -> HomeworkSummaryDto | None: ...

    async def get_homework_summary(
        self, homework_id: int, user_id: int | None = None
    ) -> HomeworkSummaryDto | None: ...

    async def list_unsubmitted_for_actor(
        self, principal: AuthPrincipal, target_user_id: int
    ) -> list[UserHomeworkComplianceDto]: ...


class HomeworkDeadlinePort(Protocol):
    async def extend_assignee_deadline(
        self,
        homework_id: int,
        user_id: int,
        new_deadline: datetime,
        actor: AuthPrincipal,
    ) -> datetime: ...

    async def restore_assignee_deadline(
        self,
        homework_id: int,
        user_id: int,
        restored_deadline: datetime,
        actor: AuthPrincipal,
    ) -> None: ...


class HomeworkAssignedEvent(IntegrationEvent):
    homework_id: int
    title: str
    assignee_deadlines: dict[int, datetime]


class HomeworkGradedEvent(IntegrationEvent):
    homework_id: int
    user_id: int
    score: float
    feedback: str | None


class HomeworkOverdueDetectedEvent(IntegrationEvent):
    homework_id: int
    title: str
    user_id: int
    deadline_at: datetime
