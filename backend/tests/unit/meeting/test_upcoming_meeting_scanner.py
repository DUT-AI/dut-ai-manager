"""
Unit tests for UpcomingMeetingTaskScanner.

The scanner is async and consumes ``MeetingQueryPort`` + ``UserQueryPort``
read models (``MeetingSummaryDto`` / ``ParticipantEnrollmentDto``), so the
fakes below are query-port doubles, not repositories.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import ANY, AsyncMock

import pytest

from app.meeting.contracts import MeetingSummaryDto, ParticipantEnrollmentDto
from app.reminder.application.scanners.upcoming_meeting_scanner import (
    UpcomingMeetingTaskScanner,
)
from app.reminder.domain.entity import ReminderStage, TaskType


def _meeting_dto(
    *,
    meeting_id: int = 10,
    title: str = "Họp Ban Công Nghệ",
    start_time: datetime,
    end_time: datetime,
) -> MeetingSummaryDto:
    return MeetingSummaryDto(
        id=meeting_id,
        title=title,
        start_time=start_time,
        end_time=end_time,
        max_seats=20,
        available_seats=10,
        require_check_in=True,
    )


def _enrollment(
    user_id: int,
    *,
    role: str = "TRAINEE",
    attendance_status: str = "NOT_CHECKED_IN",
    punctuality_status: str = "PENDING",
    has_excused_absence: bool = False,
) -> ParticipantEnrollmentDto:
    return ParticipantEnrollmentDto(
        meeting_id=10,
        user_id=user_id,
        role=role,
        attendance_status=attendance_status,
        punctuality_status=punctuality_status,
        has_excused_absence=has_excused_absence,
        excused_late_until=None,
    )


def _scanner(
    meetings: list[MeetingSummaryDto],
    enrollments: dict[int, ParticipantEnrollmentDto],
    user_ids: list[int],
) -> UpcomingMeetingTaskScanner:
    meeting_query = AsyncMock()
    meeting_query.list_upcoming_for_actor.return_value = meetings
    meeting_query.get_participant_enrollment.side_effect = lambda meeting_id, user_id: (
        enrollments.get(user_id)
    )
    user_query = AsyncMock()
    user_query.list_active_user_ids.return_value = user_ids
    return UpcomingMeetingTaskScanner(meeting_query, user_query)


@pytest.mark.asyncio
async def test_upcoming_meeting_scanner_finds_candidate_for_offset_1h():
    """Buổi họp bắt đầu sau 1 giờ (OFFSET_1H) phải sinh ứng viên cho thành viên NOT_CHECKED_IN."""
    now = datetime(2026, 10, 21, 14, 0, 0, tzinfo=UTC)
    start_time = now + timedelta(hours=1)
    end_time = start_time + timedelta(hours=2)

    meeting_query = AsyncMock()
    meeting_query.list_upcoming_for_actor.return_value = [
        _meeting_dto(start_time=start_time, end_time=end_time)
    ]
    meeting_query.get_participant_enrollment.return_value = _enrollment(101)
    user_query = AsyncMock()
    user_query.list_active_user_ids.return_value = [101]

    scanner = UpcomingMeetingTaskScanner(meeting_query, user_query)
    candidates = await scanner.scan_pending_tasks(now=now)

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.task_type == TaskType.MEETING
    assert candidate.task_id == 10
    assert candidate.user_id == 101
    assert candidate.task_title == "Cuộc họp: Họp Ban Công Nghệ"
    assert candidate.deadline == start_time
    assert candidate.action_url == "/dashboard/meetings/10"
    assert ReminderStage.OFFSET_1H in candidate.stages
    meeting_query.list_upcoming_for_actor.assert_awaited_once_with(ANY, now)


@pytest.mark.asyncio
async def test_upcoming_meeting_scanner_ignores_already_checked_in_participants():
    """Thành viên đã điểm danh (CHECKED_IN, CHECKED_OUT) hoặc ABSENT không được nhắc nhở."""
    now = datetime(2026, 10, 21, 14, 0, 0, tzinfo=UTC)
    start_time = now + timedelta(hours=1)
    end_time = start_time + timedelta(hours=2)

    enrollments = {
        101: _enrollment(
            101, attendance_status="CHECKED_IN", punctuality_status="ON_TIME"
        ),
        102: _enrollment(
            102, attendance_status="CHECKED_OUT", punctuality_status="LATE_EXCUSED"
        ),
        103: _enrollment(
            103, attendance_status="ABSENT", punctuality_status="ABSENT_UNEXCUSED"
        ),
    }
    scanner = _scanner(
        [_meeting_dto(start_time=start_time, end_time=end_time)],
        enrollments,
        [101, 102, 103],
    )
    candidates = await scanner.scan_pending_tasks(now=now)

    assert candidates == []


@pytest.mark.asyncio
async def test_upcoming_meeting_scanner_ignores_excused_absence():
    """Thành viên có đơn xin vắng được duyệt (ABSENT_EXCUSED) phải được tự động loại trừ."""
    now = datetime(2026, 10, 21, 14, 0, 0, tzinfo=UTC)
    start_time = now + timedelta(hours=1)
    end_time = start_time + timedelta(hours=2)

    enrollments = {
        101: _enrollment(101, punctuality_status="ABSENT_EXCUSED"),
        102: _enrollment(102),
    }
    scanner = _scanner(
        [_meeting_dto(start_time=start_time, end_time=end_time)],
        enrollments,
        [101, 102],
    )
    candidates = await scanner.scan_pending_tasks(now=now)

    assert len(candidates) == 1
    assert candidates[0].user_id == 102


@pytest.mark.asyncio
async def test_upcoming_meeting_scanner_ignores_finished_meeting():
    """Buổi họp đã bắt đầu từ lâu (không còn stage nào khớp) không sinh ứng viên."""
    now = datetime(2026, 10, 21, 18, 0, 0, tzinfo=UTC)
    start_time = datetime(2026, 10, 21, 14, 0, 0, tzinfo=UTC)
    end_time = datetime(2026, 10, 21, 16, 0, 0, tzinfo=UTC)

    meeting_query = AsyncMock()
    meeting_query.list_upcoming_for_actor.return_value = [
        _meeting_dto(start_time=start_time, end_time=end_time)
    ]
    meeting_query.get_participant_enrollment.return_value = _enrollment(101)
    user_query = AsyncMock()
    user_query.list_active_user_ids.return_value = [101]

    scanner = UpcomingMeetingTaskScanner(meeting_query, user_query)
    candidates = await scanner.scan_pending_tasks(now=now)

    assert candidates == []
    meeting_query.get_participant_enrollment.assert_not_awaited()


@pytest.mark.asyncio
async def test_upcoming_meeting_scanner_no_matching_stage():
    """Buổi họp bắt đầu sau 10 giờ (không rơi vào mốc stage nào) không sinh ứng viên."""
    now = datetime(2026, 10, 21, 14, 0, 0, tzinfo=UTC)
    start_time = now + timedelta(hours=10)
    end_time = start_time + timedelta(hours=2)

    scanner = _scanner(
        [_meeting_dto(start_time=start_time, end_time=end_time)],
        {101: _enrollment(101)},
        [101],
    )
    candidates = await scanner.scan_pending_tasks(now=now)

    assert candidates == []
