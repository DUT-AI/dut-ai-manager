"""Unit tests for AbsenceStrategy allowing requests for started/past meetings."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.principal import AuthPrincipal
from app.meeting.contracts import MeetingSummaryDto, ParticipantEnrollmentDto
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import AttendanceStatus, PunctualityStatus
from app.permission_request.application.strategies.absence_strategy import (
    AbsenceStrategy,
)
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import AbsencePayload
from app.permission_request.domain.value_objects import PermissionCategory
from app.shared.domain.exceptions import BusinessRuleViolationError


def _make_actor(user_id: int = 10) -> AuthPrincipal:
    return AuthPrincipal(
        id=user_id,
        actor_type="USER",
        name="Member",
        email="member@dut.vn",
        permissions=frozenset(),
    )


def _make_request(meeting_id: int = 50, user_id: int = 10) -> PermissionRequest:
    return PermissionRequest(
        id=1,
        created_by=user_id,
        category=PermissionCategory.ABSENCE,
        payload=AbsencePayload(meeting_id=meeting_id),
        note="Bị ốm đột xuất",
    )


def _make_past_meeting(now: datetime) -> MeetingSummaryDto:
    return MeetingSummaryDto(
        id=50,
        title="Sinh hoạt tuần trước",
        start_time=now - timedelta(days=1, hours=2),
        end_time=now - timedelta(days=1),
        max_seats=50,
        available_seats=10,
        require_check_in=True,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("attendance_status", ["NOT_CHECKED_IN", "ABSENT"])
async def test_absence_strategy_allows_past_meeting_when_not_attended(
    attendance_status: str,
) -> None:
    now = datetime(2026, 12, 22, 4, 0, tzinfo=UTC)
    permission_repo = MagicMock()
    permission_repo.exists_active_meeting_request = AsyncMock(return_value=False)

    meeting_query = MagicMock()
    meeting_query.get_meeting_summary = AsyncMock(return_value=_make_past_meeting(now))
    meeting_query.get_participant_enrollment = AsyncMock(
        return_value=ParticipantEnrollmentDto(
            meeting_id=50,
            user_id=10,
            role="TRAINEE",
            attendance_status=attendance_status,
            punctuality_status=(
                "ABSENT_UNEXCUSED" if attendance_status == "ABSENT" else "PENDING"
            ),
            has_excused_absence=False,
            excused_late_until=None,
        )
    )
    meeting_enrollment = MagicMock()

    strategy = AbsenceStrategy(permission_repo, meeting_query, meeting_enrollment)
    await strategy.validate(_make_request(), _make_actor(), now)


@pytest.mark.asyncio
@pytest.mark.parametrize("attendance_status", ["CHECKED_IN", "CHECKED_OUT"])
async def test_absence_strategy_rejects_when_already_checked_in_or_out(
    attendance_status: str,
) -> None:
    now = datetime(2026, 12, 22, 4, 0, tzinfo=UTC)
    permission_repo = MagicMock()
    permission_repo.exists_active_meeting_request = AsyncMock(return_value=False)

    meeting_query = MagicMock()
    meeting_query.get_meeting_summary = AsyncMock(return_value=_make_past_meeting(now))
    meeting_query.get_participant_enrollment = AsyncMock(
        return_value=ParticipantEnrollmentDto(
            meeting_id=50,
            user_id=10,
            role="TRAINEE",
            attendance_status=attendance_status,
            punctuality_status="ON_TIME",
            has_excused_absence=False,
            excused_late_until=None,
        )
    )
    meeting_enrollment = MagicMock()

    strategy = AbsenceStrategy(permission_repo, meeting_query, meeting_enrollment)
    with pytest.raises(BusinessRuleViolationError, match="đã điểm danh"):
        await strategy.validate(_make_request(), _make_actor(), now)


def test_mark_excused_absence_updates_absent_unexcused_to_excused() -> None:
    participant = MeetingParticipant(
        id=1,
        meeting_id=50,
        user_id=10,
        attendance_status=AttendanceStatus.ABSENT,
        punctuality_status=PunctualityStatus.ABSENT_UNEXCUSED,
    )
    meeting = Meeting(
        id=50,
        title="Buổi họp đã qua",
        start_time=datetime(2026, 12, 21, 10, 0, tzinfo=UTC),
        end_time=datetime(2026, 12, 21, 12, 0, tzinfo=UTC),
        participants=[participant],
    )

    meeting.mark_excused_absence(10)

    assert participant.has_excused_absence is True
    assert participant.attendance_status == AttendanceStatus.ABSENT
    assert participant.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
