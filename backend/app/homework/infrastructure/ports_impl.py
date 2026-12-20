"""SQL adapters implementing the public homework contracts (Tier 4)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import HomeworkPermission, PermissionRequestPermission
from app.core.principal import AuthPrincipal
from app.homework.contracts import (
    HomeworkDeadlinePort,
    HomeworkQueryPort,
    HomeworkSummaryDto,
    UserHomeworkComplianceDto,
)
from app.homework.domain.value_objects import CompletionStatus
from app.homework.infrastructure.homework_assignee_repository import (
    HomeworkAssigneeRepository,
)
from app.homework.infrastructure.homework_exercise_repository import (
    HomeworkExerciseRepository,
)
from app.homework.infrastructure.homework_repository import HomeworkRepository
from app.homework.infrastructure.homework_submission_repository import (
    HomeworkSubmissionRepository,
)
from app.shared.domain.datetime_types import ensure_utc, parse_datetime_to_utc
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class SqlHomeworkQueryPort(HomeworkQueryPort):
    """Read projection over homework tables implementing ``HomeworkQueryPort``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_homework_for_user(
        self, homework_id: int, user_id: int
    ) -> HomeworkSummaryDto | None:
        homework_repo = HomeworkRepository(self._session)
        homework = await homework_repo.get_by_id(homework_id)
        if homework is None or homework.id is None:
            return None
        assignee_repo = HomeworkAssigneeRepository(self._session)
        deadline = await assignee_repo.get_user_deadline(homework.id, user_id)
        if deadline is None:
            return None
        return HomeworkSummaryDto(
            id=homework.id,
            title=homework.title,
            assignee_deadline=ensure_utc(deadline),
        )

    async def get_homework_summary(
        self, homework_id: int, user_id: int | None = None
    ) -> HomeworkSummaryDto | None:
        homework_repo = HomeworkRepository(self._session)
        homework = await homework_repo.get_by_id(homework_id)
        if homework is None or homework.id is None:
            return None
        deadline: datetime | None = None
        if user_id is not None:
            assignee_repo = HomeworkAssigneeRepository(self._session)
            raw_deadline = await assignee_repo.get_user_deadline(
                homework.id, user_id
            )
            if raw_deadline is not None:
                deadline = ensure_utc(raw_deadline)
        return HomeworkSummaryDto(
            id=homework.id,
            title=homework.title,
            assignee_deadline=deadline,
        )

    async def list_unsubmitted_for_actor(
        self, principal: AuthPrincipal, target_user_id: int
    ) -> list[UserHomeworkComplianceDto]:
        principal.require_user_resource_access(
            target_user_id,
            manage_permission=HomeworkPermission.MANAGE,
            message="Bạn không có quyền xem bài tập của người dùng khác",
        )
        homework_repo = HomeworkRepository(self._session)
        assignee_repo = HomeworkAssigneeRepository(self._session)
        exercise_repo = HomeworkExerciseRepository(self._session)
        submission_repo = HomeworkSubmissionRepository(self._session)

        assigned = await homework_repo.get_all_assigned_to_user(
            user_id=target_user_id
        )
        if not assigned:
            return []
        hw_ids = [hw.id for hw in assigned if hw.id is not None]
        deadlines = await assignee_repo.get_user_deadlines_for_homeworks(
            hw_ids, target_user_id
        )
        exercises_by_hw = await exercise_repo.get_active_by_homework_ids(hw_ids)
        submissions = await submission_repo.get_user_submissions_for_homeworks(
            hw_ids, target_user_id
        )
        subs_by_hw: dict[int, list] = {}
        for sub in submissions:
            subs_by_hw.setdefault(sub.homework_id, []).append(sub)

        result: list[UserHomeworkComplianceDto] = []
        for hw in assigned:
            if hw.id is None:
                continue
            deadline = deadlines.get(hw.id)
            if deadline is None:
                continue
            evaluation = hw.evaluate_submissions(
                subs_by_hw.get(hw.id, []),
                required_exercises=exercises_by_hw.get(hw.id, []),
                deadline=deadline,
            )
            if evaluation.completion_status != CompletionStatus.COMPLETED:
                result.append(
                    UserHomeworkComplianceDto(
                        homework_id=hw.id,
                        user_id=target_user_id,
                        deadline=ensure_utc(deadline),
                        is_submitted=False,
                    )
                )
        return result


class SqlHomeworkDeadlinePort(HomeworkDeadlinePort):
    """Transactional deadline operations implementing ``HomeworkDeadlinePort``."""

    def __init__(self, uow: AsyncUnitOfWork, session: AsyncSession) -> None:
        self._uow = uow
        self._session = session

    @staticmethod
    def _authorize(actor: AuthPrincipal) -> None:
        if actor.has_permission(HomeworkPermission.MANAGE) or actor.has_permission(
            PermissionRequestPermission.MANAGE
        ):
            return
        raise ForbiddenError("Bạn không có quyền thay đổi hạn nộp bài tập")

    @staticmethod
    def _validate_deadline(deadline: datetime | str | None) -> datetime:
        if deadline is None:
            raise ValidationDomainError("Hạn nộp không được để trống")
        if isinstance(deadline, str):
            parsed = parse_datetime_to_utc(deadline)
            if parsed is None:
                raise ValidationDomainError("Hạn nộp không hợp lệ")
            return parsed
        return ensure_utc(deadline)

    async def extend_assignee_deadline(
        self,
        homework_id: int,
        user_id: int,
        new_deadline: datetime,
        actor: AuthPrincipal,
    ) -> datetime:
        self._authorize(actor)
        deadline = self._validate_deadline(new_deadline)
        async with self._uow:
            homework_repo = HomeworkRepository(self._session)
            assignee_repo = HomeworkAssigneeRepository(self._session)
            homework = await homework_repo.get_by_id(homework_id)
            if homework is None or homework.id is None:
                raise EntityNotFoundError(
                    "Không tìm thấy bài tập",
                    details={"homework_id": homework_id},
                )
            assignee = await assignee_repo.get_assignee(homework_id, user_id)
            if assignee is None:
                raise EntityNotFoundError(
                    "Không tìm thấy học viên được giao bài tập",
                    details={"homework_id": homework_id, "user_id": user_id},
                )
            resulting = homework.extend_assignee_deadline(assignee, deadline)
            await assignee_repo.update_deadline(
                homework_id, user_id, resulting
            )
            await self._uow.commit()
            return resulting

    async def restore_assignee_deadline(
        self,
        homework_id: int,
        user_id: int,
        restored_deadline: datetime,
        actor: AuthPrincipal,
    ) -> None:
        self._authorize(actor)
        deadline = self._validate_deadline(restored_deadline)
        async with self._uow:
            homework_repo = HomeworkRepository(self._session)
            assignee_repo = HomeworkAssigneeRepository(self._session)
            homework = await homework_repo.get_by_id(homework_id)
            if homework is None or homework.id is None:
                raise EntityNotFoundError(
                    "Không tìm thấy bài tập",
                    details={"homework_id": homework_id},
                )
            assignee = await assignee_repo.get_assignee(homework_id, user_id)
            if assignee is None:
                raise EntityNotFoundError(
                    "Không tìm thấy học viên được giao bài tập",
                    details={"homework_id": homework_id, "user_id": user_id},
                )
            homework.restore_assignee_deadline(assignee, deadline)
            await assignee_repo.update_deadline(
                homework_id, user_id, deadline
            )
            await self._uow.commit()


__all__ = ["SqlHomeworkDeadlinePort", "SqlHomeworkQueryPort"]
