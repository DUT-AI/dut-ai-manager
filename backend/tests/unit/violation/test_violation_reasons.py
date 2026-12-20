"""Violation reasons for meeting sources must include joined meeting info."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.meeting.contracts import MeetingSummaryDto
from app.violation.application.event_handlers.on_violation_source_detected import (
    OnViolationSourceDetectedHandler,
    format_meeting_violation_reason,
)
from app.violation.domain.constants import ViolationSourceType


class _FakeUnitOfWork:
    def __init__(self) -> None:
        self.tracked: list[tuple[object, str]] = []

    async def __aenter__(self) -> _FakeUnitOfWork:
        return self

    async def __aexit__(self, *args: object) -> bool:
        return False

    def track(self, aggregate: object, *, aggregate_type: str) -> None:
        self.tracked.append((aggregate, aggregate_type))

    async def commit(self) -> None:
        return None


def _handler(meeting: MeetingSummaryDto | None):
    repository = MagicMock()
    repository.exists_charge_by_source = AsyncMock(return_value=False)
    added: list[object] = []

    async def _add(charge: object) -> object:
        added.append(charge)
        return charge

    repository.add = AsyncMock(side_effect=_add)
    monthly_stats = MagicMock()
    monthly_stats.adjust_violation_count = AsyncMock()
    permission_query = MagicMock()
    permission_query.has_approved_request_for_target = AsyncMock(return_value=False)
    meeting_query = MagicMock()
    meeting_query.get_meeting_summary = AsyncMock(return_value=meeting)
    handler = OnViolationSourceDetectedHandler(
        repository,
        _FakeUnitOfWork(),  # type: ignore[arg-type]
        monthly_stats,
        permission_query,
        meeting_query,
    )
    return handler, added


MEETING = MeetingSummaryDto(
    id=229,
    title="Sinh hoạt tháng 12",
    # 11:00 UTC == 18:00 Asia/Ho_Chi_Minh
    start_time=datetime(2026, 12, 19, 11, 0, tzinfo=UTC),
    end_time=datetime(2026, 12, 19, 13, 0, tzinfo=UTC),
    max_seats=50,
    available_seats=10,
    require_check_in=True,
)


def test_format_meeting_reason_includes_title_and_local_time() -> None:
    reason = format_meeting_violation_reason(
        "Quá hạn nộp đánh giá buổi sinh hoạt", MEETING, MEETING.id
    )

    assert reason == (
        "Quá hạn nộp đánh giá buổi sinh hoạt: Sinh hoạt tháng 12 "
        "(mã buổi #229, 18:00 19/12/2026)"
    )


def test_format_meeting_reason_falls_back_to_id_without_meeting() -> None:
    reason = format_meeting_violation_reason(
        "Quá hạn nộp đánh giá buổi sinh hoạt", None, 229
    )

    assert reason == "Quá hạn nộp đánh giá buổi sinh hoạt (mã buổi #229)"


@pytest.mark.asyncio
async def test_evaluation_overdue_charge_reason_joins_meeting_info() -> None:
    from app.meeting.contracts import MeetingEvaluationOverdueDetectedEvent

    handler, added = _handler(MEETING)
    await handler._handle_evaluation_overdue(
        MeetingEvaluationOverdueDetectedEvent(
            meeting_id=229,
            user_id=31,
            role="TRAINEE",
            deadline_at=datetime(2026, 12, 20, 13, 0, tzinfo=UTC),
        )
    )

    assert len(added) == 1
    charge = added[0]
    assert charge.source_type == ViolationSourceType.MEETING_EVAL_OVERDUE
    assert "Sinh hoạt tháng 12" in charge.reason
    assert "18:00 19/12/2026" in charge.reason
    assert "mã buổi #229" in charge.reason


@pytest.mark.asyncio
async def test_meeting_absence_and_late_reasons_join_meeting_info() -> None:
    from app.meeting.contracts import (
        ParticipantUnexcusedAbsenceDetectedEvent,
        ParticipantUnexcusedLateDetectedEvent,
    )

    occurred_at = datetime(2026, 12, 19, 11, 15, tzinfo=UTC)

    absence_handler, absence_added = _handler(MEETING)
    await absence_handler._handle_meeting_absence(
        ParticipantUnexcusedAbsenceDetectedEvent(
            meeting_id=229,
            user_id=31,
            occurred_at=occurred_at,
        )
    )
    assert len(absence_added) == 1
    assert absence_added[0].reason == (
        "Vắng sinh hoạt không xin phép: Sinh hoạt tháng 12 "
        "(mã buổi #229, 18:00 19/12/2026)"
    )

    late_handler, late_added = _handler(MEETING)
    await late_handler._handle_meeting_late(
        ParticipantUnexcusedLateDetectedEvent(
            meeting_id=229,
            user_id=31,
            occurred_at=occurred_at,
            late_minutes=15,
        )
    )
    assert len(late_added) == 1
    assert late_added[0].reason == (
        "Đi trễ sinh hoạt không xin phép: Sinh hoạt tháng 12 "
        "(mã buổi #229, 18:00 19/12/2026)"
    )
