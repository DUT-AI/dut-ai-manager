"""POSTPONE strategy using HomeworkQueryPort and HomeworkDeadlinePort."""

from __future__ import annotations

from datetime import datetime

from app.core.principal import AuthPrincipal
from app.homework.contracts import HomeworkDeadlinePort, HomeworkQueryPort
from app.permission_request.application.strategies.base import PermissionStrategy
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import PostponePayload
from app.permission_request.domain.value_objects import PermissionCategory
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import (
    BusinessRuleViolationError,
    EntityNotFoundError,
    ValidationDomainError,
)

_MAX_POSTPONE_SECONDS = 4 * 24 * 3600


class PostponeStrategy(PermissionStrategy):
    """Validate and sync per-assignee homework deadline extensions."""

    def __init__(
        self,
        homework_query: HomeworkQueryPort,
        homework_deadline: HomeworkDeadlinePort,
    ) -> None:
        self._homework_query = homework_query
        self._homework_deadline = homework_deadline

    @property
    def category(self) -> PermissionCategory:
        return PermissionCategory.POSTPONE

    async def validate(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
        now: datetime,
    ) -> None:
        match request.payload:
            case PostponePayload(homework_id=homework_id, start_time=extended_deadline):
                pass
            case _:
                raise ValidationDomainError("Đơn POSTPONE phải dùng PostponePayload")

        now_utc = ensure_utc(now)
        extended = ensure_utc(extended_deadline)
        if extended <= now_utc:
            raise BusinessRuleViolationError(
                "Thời gian gia hạn mới phải ở tương lai",
                details={"homework_id": homework_id},
            )

        homework = await self._homework_query.get_homework_for_user(
            homework_id, request.created_by
        )
        if homework is None:
            raise EntityNotFoundError(
                "Không tìm thấy bài tập hoặc học viên được giao bài tập",
                details={"homework_id": homework_id, "user_id": request.created_by},
            )
        if homework.assignee_deadline is None:
            raise BusinessRuleViolationError(
                "Bạn không được phân công bài tập này",
                details={"homework_id": homework_id, "user_id": request.created_by},
            )
        current_deadline = ensure_utc(homework.assignee_deadline)
        if current_deadline <= now_utc:
            raise BusinessRuleViolationError(
                "Bài tập đã quá hạn, không thể tạo đơn xin hoãn",
                details={"homework_id": homework_id, "user_id": request.created_by},
            )

        unsubmitted = await self._homework_query.list_unsubmitted_for_actor(
            actor, request.created_by
        )
        if not any(item.homework_id == homework_id for item in unsubmitted):
            raise BusinessRuleViolationError(
                "Bạn đã hoàn thành bài tập này, không thể xin hoãn",
                details={"homework_id": homework_id, "user_id": request.created_by},
            )

        delta = extended - current_deadline
        if delta.total_seconds() > _MAX_POSTPONE_SECONDS:
            raise BusinessRuleViolationError(
                "Thời gian xin hoãn không được vượt quá 4 ngày so với deadline hiện tại",
                details={"homework_id": homework_id},
            )
        if delta.total_seconds() <= 0:
            raise BusinessRuleViolationError(
                "Thời gian gia hạn mới phải sau deadline hiện tại",
                details={"homework_id": homework_id},
            )

    async def on_created(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        match request.payload:
            case PostponePayload(homework_id=homework_id, start_time=new_deadline):
                homework = await self._homework_query.get_homework_for_user(
                    homework_id, request.created_by
                )
                if homework is None or homework.assignee_deadline is None:
                    raise EntityNotFoundError(
                        "Không tìm thấy deadline của học viên được giao bài tập",
                        details={
                            "homework_id": homework_id,
                            "user_id": request.created_by,
                        },
                    )
                current_deadline = ensure_utc(homework.assignee_deadline)
                request.payload = request.payload.model_copy(
                    update={"old_deadline": current_deadline}
                )
                await self._homework_deadline.extend_assignee_deadline(
                    homework_id,
                    request.created_by,
                    ensure_utc(new_deadline),
                    actor,
                )
            case _:
                raise ValidationDomainError("Đơn POSTPONE phải dùng PostponePayload")

    async def on_deleted(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        match request.payload:
            case PostponePayload(homework_id=homework_id, old_deadline=old_deadline):
                if old_deadline is None:
                    raise ValidationDomainError(
                        "Đơn POSTPONE thiếu old_deadline để hoàn tác",
                        details={"homework_id": homework_id},
                    )
                await self._homework_deadline.restore_assignee_deadline(
                    homework_id,
                    request.created_by,
                    ensure_utc(old_deadline),
                    actor,
                )
            case _:
                raise ValidationDomainError("Đơn POSTPONE phải dùng PostponePayload")


__all__ = ["PostponeStrategy"]
