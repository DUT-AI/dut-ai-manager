"""SubmitPermissionRequestCommandHandler — submit + policy + facade sync."""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.principal import AuthPrincipal
from app.permission_request.application.facade_actor import resolve_facade_actor
from app.permission_request.application.ports import PermissionRequestRepositoryPort
from app.permission_request.application.strategies.registry import (
    PermissionStrategyRegistry,
)
from app.permission_request.domain.approval_policy import resolve_approval_policy
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import (
    AbsencePayload,
    ChangeMeetingPayload,
    JoinMeetingPayload,
    LatePayload,
    OtherPayload,
    PermissionPayloadUnion,
    PostponePayload,
)
from app.permission_request.domain.value_objects import PermissionCategory
from app.permission_request.schemas import (
    PermissionRequestDetailDto,
    PermissionRequestSubmitRequest,
    to_detail_dto,
)
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


def _build_absence(data: PermissionRequestSubmitRequest) -> AbsencePayload:
    if data.meeting_id is None:
        raise ValidationDomainError(
            "Vui lòng chọn buổi sinh hoạt cần xin vắng"
        )
    return AbsencePayload(meeting_id=data.meeting_id)


def _build_late(data: PermissionRequestSubmitRequest) -> LatePayload:
    if data.meeting_id is None:
        raise ValidationDomainError(
            "Vui lòng chọn buổi sinh hoạt cần xin đi trễ"
        )
    if data.start_time is None:
        raise ValidationDomainError(
            "Vui lòng chọn thời gian dự kiến đến buổi sinh hoạt"
        )
    return LatePayload(
        meeting_id=data.meeting_id,
        start_time=ensure_utc(data.start_time),
    )


def _build_postpone(data: PermissionRequestSubmitRequest) -> PostponePayload:
    if data.homework_id is None:
        raise ValidationDomainError("Vui lòng chọn bài tập cần hoãn")
    if data.start_time is None:
        raise ValidationDomainError(
            "Vui lòng chọn thời gian gia hạn bài tập"
        )
    return PostponePayload(
        homework_id=data.homework_id,
        start_time=ensure_utc(data.start_time),
    )


def _build_change_meeting(
    data: PermissionRequestSubmitRequest,
) -> ChangeMeetingPayload:
    if data.old_meeting_id is None:
        raise ValidationDomainError(
            "Vui lòng chọn buổi sinh hoạt hiện tại"
        )
    if data.meeting_id is None:
        raise ValidationDomainError(
            "Vui lòng chọn buổi họp đích muốn chuyển đến"
        )
    return ChangeMeetingPayload(
        meeting_id=data.meeting_id,
        old_meeting_id=data.old_meeting_id,
    )


def _build_join_meeting(
    data: PermissionRequestSubmitRequest,
) -> JoinMeetingPayload:
    if data.meeting_id is None:
        raise ValidationDomainError(
            "Vui lòng chọn buổi sinh hoạt muốn tham gia"
        )
    return JoinMeetingPayload(meeting_id=data.meeting_id)


def _build_payload(data: PermissionRequestSubmitRequest) -> PermissionPayloadUnion:
    match data.category:
        case PermissionCategory.ABSENCE:
            return _build_absence(data)
        case PermissionCategory.LATE:
            return _build_late(data)
        case PermissionCategory.POSTPONE:
            return _build_postpone(data)
        case PermissionCategory.CHANGE_MEETING:
            return _build_change_meeting(data)
        case PermissionCategory.JOIN_MEETING:
            return _build_join_meeting(data)
        case PermissionCategory.OTHER:
            return OtherPayload()


class SubmitPermissionRequestCommandHandler:
    """Create a request, apply ApprovalPolicy and sync Phase-4 facades."""

    def __init__(
        self,
        repository: PermissionRequestRepositoryPort,
        uow: AsyncUnitOfWork,
        strategy_registry: PermissionStrategyRegistry,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._strategy_registry = strategy_registry

    async def execute(
        self,
        data: PermissionRequestSubmitRequest,
        actor: AuthPrincipal,
    ) -> PermissionRequestDetailDto:
        now = datetime.now(UTC)
        payload = _build_payload(data)
        request = PermissionRequest.submit(
            created_by=actor.user_id,
            category=data.category,
            payload=payload,
            note=data.note,
            now=now,
        )
        strategy = self._strategy_registry.get(data.category)
        await strategy.validate(request, actor, now)
        policy = resolve_approval_policy(data.category)
        facade_actor = resolve_facade_actor(actor)

        # Execute facade mutations inside the same outer UoW so nested UoW
        # blocks only flush; the outermost commit persists both the facade
        # changes and the permission request + outbox events atomically.
        async with self._uow:
            if not policy.requires_manual_approval(data.category):
                await strategy.on_created(request, facade_actor)
                request.approve(
                    decided_by=actor.user_id,
                    decision_note="Tự động duyệt theo chính sách",
                    now=now,
                )
            await self._repository.add(request)
            self._uow.track(request, aggregate_type="permission_request")
            await self._uow.commit()

        return to_detail_dto(request)


__all__ = ["SubmitPermissionRequestCommandHandler"]
