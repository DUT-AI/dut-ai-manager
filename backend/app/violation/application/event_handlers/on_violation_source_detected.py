"""Idempotent Outbox consumer creating CHARGE entries from Phase-4 events."""

from __future__ import annotations

from datetime import datetime

from app.duty.contracts import DutyOverdueDetectedEvent
from app.homework.contracts import HomeworkOverdueDetectedEvent
from app.meeting.contracts import (
    MeetingEvaluationOverdueDetectedEvent,
    MeetingQueryPort,
    MeetingSummaryDto,
    ParticipantUnexcusedAbsenceDetectedEvent,
    ParticipantUnexcusedLateDetectedEvent,
)
from app.permission_request.contracts import (
    PermissionCategoryLiteral,
    PermissionQueryPort,
)
from app.shared.domain.datetime_types import (
    DEFAULT_TIMEZONE,
    ensure_utc,
    to_user_time,
)
from app.shared.domain.outbox import OutboxEventRecord
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserMonthlyStatsPort
from app.violation.application.period import stats_period
from app.violation.application.ports import ViolationRepositoryPort
from app.violation.domain.constants import (
    ViolationSourceType,
)
from app.violation.domain.entity import ViolationLedgerEntry


def format_meeting_violation_reason(
    action: str,
    meeting: MeetingSummaryDto | None,
    meeting_id: int,
) -> str:
    """Build a human-readable reason with the meeting title and local start time.

    Falls back to the meeting id when the meeting lookup returns nothing so
    historical/orphan events still produce a valid reason.
    """
    if meeting is None:
        return f"{action} (mã buổi #{meeting_id})"
    local_start = to_user_time(meeting.start_time, DEFAULT_TIMEZONE)
    return (
        f"{action}: {meeting.title} "
        f"(mã buổi #{meeting_id}, "
        f"{local_start.strftime('%H:%M %d/%m/%Y')})"
    )


class OnViolationSourceDetectedHandler:
    """Create one CHARGE per source event, skipping duplicates and approved exemptions."""

    def __init__(
        self,
        repository: ViolationRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
        permission_query: PermissionQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._monthly_stats = monthly_stats
        self._permission_query = permission_query
        self._meeting_query = meeting_query

    async def _meeting_reason(self, action: str, meeting_id: int) -> str:
        meeting = await self._meeting_query.get_meeting_summary(meeting_id)
        return format_meeting_violation_reason(action, meeting, meeting_id)

    async def handle(self, record: OutboxEventRecord) -> None:
        async with self._uow:
            match record.event_type:
                case "meeting.unexcused_absence_detected.v1":
                    event = ParticipantUnexcusedAbsenceDetectedEvent.model_validate(
                        record.payload
                    )
                    await self._handle_meeting_absence(event)
                case "meeting.unexcused_late_detected.v1":
                    event = ParticipantUnexcusedLateDetectedEvent.model_validate(
                        record.payload
                    )
                    await self._handle_meeting_late(event)
                case "meeting.evaluation_overdue.v1":
                    event = MeetingEvaluationOverdueDetectedEvent.model_validate(
                        record.payload
                    )
                    await self._handle_evaluation_overdue(event)
                case "homework.overdue_detected.v1":
                    event = HomeworkOverdueDetectedEvent.model_validate(
                        record.payload
                    )
                    await self._handle_homework_overdue(event)
                case "duty.overdue_detected.v1":
                    event = DutyOverdueDetectedEvent.model_validate(
                        record.payload
                    )
                    await self._handle_duty_overdue(event)
                case _:
                    return
            await self._uow.commit()

    async def _handle_meeting_absence(
        self, event: ParticipantUnexcusedAbsenceDetectedEvent
    ) -> None:
        occurred_at = ensure_utc(event.occurred_at)
        if await self._has_approved_request(
            event.user_id,
            category="ABSENCE",
            meeting_id=event.meeting_id,
            occurred_at=occurred_at,
        ):
            return
        await self._create_charge(
            user_id=event.user_id,
            source_type=ViolationSourceType.MEETING_ABSENCE,
            source_id=f"meeting:{event.meeting_id}:user:{event.user_id}",
            reason=await self._meeting_reason(
                "Vắng sinh hoạt không xin phép", event.meeting_id
            ),
            occurred_at=occurred_at,
        )

    async def _handle_meeting_late(
        self, event: ParticipantUnexcusedLateDetectedEvent
    ) -> None:
        occurred_at = ensure_utc(event.occurred_at)
        if await self._has_approved_request(
            event.user_id,
            category="LATE",
            meeting_id=event.meeting_id,
            occurred_at=occurred_at,
        ):
            return
        await self._create_charge(
            user_id=event.user_id,
            source_type=ViolationSourceType.MEETING_LATE,
            source_id=f"meeting:{event.meeting_id}:user:{event.user_id}",
            reason=await self._meeting_reason(
                "Đi trễ sinh hoạt không xin phép", event.meeting_id
            ),
            occurred_at=occurred_at,
        )

    async def _handle_evaluation_overdue(
        self, event: MeetingEvaluationOverdueDetectedEvent
    ) -> None:
        occurred_at = ensure_utc(event.deadline_at)
        await self._create_charge(
            user_id=event.user_id,
            source_type=ViolationSourceType.MEETING_EVAL_OVERDUE,
            source_id=(
                f"meeting:{event.meeting_id}:user:{event.user_id}:evaluation"
            ),
            reason=await self._meeting_reason(
                "Quá hạn nộp đánh giá buổi sinh hoạt", event.meeting_id
            ),
            occurred_at=occurred_at,
        )

    async def _handle_homework_overdue(
        self, event: HomeworkOverdueDetectedEvent
    ) -> None:
        occurred_at = ensure_utc(event.deadline_at)
        if await self._has_approved_request(
            event.user_id,
            category="POSTPONE",
            homework_id=event.homework_id,
            occurred_at=occurred_at,
        ):
            return
        await self._create_charge(
            user_id=event.user_id,
            source_type=ViolationSourceType.HOMEWORK_OVERDUE,
            source_id=f"homework:{event.homework_id}:user:{event.user_id}",
            reason=f"Quá hạn nộp bài tập: {event.title}",
            occurred_at=occurred_at,
        )

    async def _handle_duty_overdue(self, event: DutyOverdueDetectedEvent) -> None:
        occurred_at = ensure_utc(event.occurred_at)
        for user_id in event.user_ids:
            await self._create_charge(
                user_id=user_id,
                source_type=ViolationSourceType.DUTY_OVERDUE,
                source_id=f"duty:{event.duty_id}:user:{user_id}",
                reason=event.reason,
                occurred_at=occurred_at,
            )

    async def _has_approved_request(
        self,
        user_id: int,
        *,
        category: PermissionCategoryLiteral,
        occurred_at: datetime,
        meeting_id: int | None = None,
        homework_id: int | None = None,
    ) -> bool:
        del occurred_at
        return await self._permission_query.has_approved_request_for_target(
            user_id,
            category=category,
            meeting_id=meeting_id,
            homework_id=homework_id,
        )

    async def _create_charge(
        self,
        *,
        user_id: int,
        source_type: ViolationSourceType,
        source_id: str,
        reason: str,
        occurred_at: datetime,
    ) -> None:
        if await self._repository.exists_charge_by_source(
            user_id, source_type, source_id
        ):
            return
        charge = ViolationLedgerEntry.create_charge(
            user_id=user_id,
            source_type=source_type,
            source_id=source_id,
            reason=reason,
            occurred_at=occurred_at,
            created_by=None,
        )
        await self._repository.add(charge)
        year, month = stats_period(occurred_at)
        await self._monthly_stats.adjust_violation_count(
            user_id, year, month, 1
        )
        self._uow.track(charge, aggregate_type="violation")


__all__ = ["OnViolationSourceDetectedHandler"]
