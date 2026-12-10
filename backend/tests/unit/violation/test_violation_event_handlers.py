from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.homework.domain.value_objects import HomeworkOverdueDetected
from app.meeting.domain.events import (
    ParticipantAbsenceRecorded,
    ParticipantLateRecorded,
)
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.events import PermissionRequestCreated
from app.permission_request.domain.payloads import AbsencePayload, LatePayload
from app.permission_request.domain.value_objects import RequestCategory
from app.violation.application.event_handlers import AutomatedViolationHandler
from app.violation.permission_handler import PermissionViolationHandler


def _make_user_repo(timezone: str = "Asia/Ho_Chi_Minh") -> MagicMock:
    repo = MagicMock()
    user = MagicMock()
    user.timezone = timezone
    repo.get_by_id.return_value = user
    return repo


def _make_violation_repo(exists: bool = False) -> MagicMock:
    repo = MagicMock()
    repo.exists_by_user_and_reason.return_value = exists
    return repo


@pytest.mark.asyncio
async def test_handle_meeting_absence_without_permission_creates_violation():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()
    permission_repo.get_requests_for_meetings.return_value = []
    user_repo = _make_user_repo()
    violation_repo = _make_violation_repo(exists=False)

    handler = AutomatedViolationHandler(
        create_violation_use_case=create_violation_uc,
        permission_repo=permission_repo,
        user_repo=user_repo,
        violation_repo=violation_repo,
    )

    event = ParticipantAbsenceRecorded(
        user_id=101,
        meeting_id=1,
        meeting_title="Họp Lab Tuần 1",
        meeting_date="2026-09-25",
    )

    await handler.handle(event)

    # Should create violation
    assert create_violation_uc.execute.call_count == 1
    call_args = create_violation_uc.execute.call_args[1]
    assert call_args["user_ids"] == [101]
    assert "Vắng sinh hoạt: Họp Lab Tuần 1 (Không xin phép)" in call_args["reason"]
    assert call_args["is_system"] is True
    violation_repo.exists_by_user_and_reason.assert_called_once_with(
        101, "Vắng sinh hoạt: Họp Lab Tuần 1 (Không xin phép)"
    )


@pytest.mark.asyncio
async def test_handle_meeting_absence_with_permission_skips_violation():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()

    excused_req = PermissionRequest(
        id=1,
        created_by=102,
        note="Bận việc gia đình",
        payload=AbsencePayload(meeting_id=1),
    )
    permission_repo.get_requests_for_meetings.return_value = [excused_req]

    handler = AutomatedViolationHandler(
        create_violation_use_case=create_violation_uc,
        permission_repo=permission_repo,
        user_repo=_make_user_repo(),
        violation_repo=_make_violation_repo(exists=False),
    )

    event = ParticipantAbsenceRecorded(
        user_id=102,
        meeting_id=1,
        meeting_title="Họp Lab Tuần 1",
        meeting_date="2026-09-25",
    )

    await handler.handle(event)

    # Should NOT create violation
    assert create_violation_uc.execute.call_count == 0


@pytest.mark.asyncio
async def test_handle_meeting_late_without_permission_creates_violation():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()
    permission_repo.get_requests_for_meetings.return_value = []
    violation_repo = _make_violation_repo(exists=False)

    handler = AutomatedViolationHandler(
        create_violation_use_case=create_violation_uc,
        permission_repo=permission_repo,
        user_repo=_make_user_repo(),
        violation_repo=violation_repo,
    )

    event = ParticipantLateRecorded(
        user_id=103,
        meeting_id=1,
        meeting_title="Họp Lab Tuần 1",
        check_in_at=datetime(2026, 9, 25, 14, 20, tzinfo=UTC),
        start_time=datetime(2026, 9, 25, 14, 0, tzinfo=UTC),
    )

    await handler.handle(event)

    # Should create violation
    assert create_violation_uc.execute.call_count == 1
    call_args = create_violation_uc.execute.call_args[1]
    assert call_args["user_ids"] == [103]
    assert "Đi trễ sinh hoạt: Họp Lab Tuần 1 (Không xin phép)" in call_args["reason"]


@pytest.mark.asyncio
async def test_handle_meeting_late_with_valid_permission_skips_violation():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()

    late_req = PermissionRequest(
        id=2,
        created_by=104,
        note="Kẹt xe",
        payload=LatePayload(
            meeting_id=1,
            start_time=datetime(2026, 9, 25, 14, 30, tzinfo=UTC),
        ),
    )
    permission_repo.get_requests_for_meetings.return_value = [late_req]

    handler = AutomatedViolationHandler(
        create_violation_use_case=create_violation_uc,
        permission_repo=permission_repo,
        user_repo=_make_user_repo(),
        violation_repo=_make_violation_repo(exists=False),
    )

    # Arrived at 14:20 UTC (before 14:30 UTC permitted)
    event = ParticipantLateRecorded(
        user_id=104,
        meeting_id=1,
        meeting_title="Họp Lab Tuần 1",
        check_in_at=datetime(2026, 9, 25, 14, 20, tzinfo=UTC),
        start_time=datetime(2026, 9, 25, 14, 0, tzinfo=UTC),
    )

    await handler.handle(event)

    # Should NOT create violation
    assert create_violation_uc.execute.call_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("user_tz", "expected_label"),
    [
        ("Asia/Tokyo", "16:30 UTC+9"),
        ("Asia/Ho_Chi_Minh", "14:30 UTC+7"),
    ],
)
async def test_handle_meeting_late_exceeded_formats_user_timezone_with_offset(
    user_tz: str, expected_label: str
):
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()

    # 07:30 UTC == 14:30 UTC+7 == 16:30 UTC+9
    late_req = PermissionRequest(
        id=3,
        created_by=105,
        note="Xin đến trễ",
        payload=LatePayload(
            meeting_id=1,
            start_time=datetime(2026, 9, 25, 7, 30, tzinfo=UTC),
        ),
    )
    permission_repo.get_requests_for_meetings.return_value = [late_req]

    handler = AutomatedViolationHandler(
        create_violation_use_case=create_violation_uc,
        permission_repo=permission_repo,
        user_repo=_make_user_repo(user_tz),
        violation_repo=_make_violation_repo(exists=False),
    )

    event = ParticipantLateRecorded(
        user_id=105,
        meeting_id=1,
        meeting_title="Họp Lab Tuần 1",
        check_in_at=datetime(2026, 9, 25, 7, 45, tzinfo=UTC),
        start_time=datetime(2026, 9, 25, 7, 0, tzinfo=UTC),
    )

    await handler.handle(event)

    assert create_violation_uc.execute.call_count == 1
    call_args = create_violation_uc.execute.call_args[1]
    assert (
        call_args["reason"]
        == f"Đi trễ hơn thời gian xin phép ({expected_label}): Họp Lab Tuần 1"
    )


@pytest.mark.asyncio
async def test_handle_meeting_late_exceeded_falls_back_to_default_tz_when_user_missing():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()

    late_req = PermissionRequest(
        id=4,
        created_by=106,
        note="Xin đến trễ",
        payload=LatePayload(
            meeting_id=1,
            start_time=datetime(2026, 9, 25, 7, 30, tzinfo=UTC),
        ),
    )
    permission_repo.get_requests_for_meetings.return_value = [late_req]
    user_repo = MagicMock()
    user_repo.get_by_id.return_value = None

    handler = AutomatedViolationHandler(
        create_violation_use_case=create_violation_uc,
        permission_repo=permission_repo,
        user_repo=user_repo,
        violation_repo=_make_violation_repo(exists=False),
    )

    event = ParticipantLateRecorded(
        user_id=106,
        meeting_id=1,
        meeting_title="Họp Lab Tuần 1",
        check_in_at=datetime(2026, 9, 25, 7, 45, tzinfo=UTC),
        start_time=datetime(2026, 9, 25, 7, 0, tzinfo=UTC),
    )

    await handler.handle(event)

    assert create_violation_uc.execute.call_count == 1
    assert (
        create_violation_uc.execute.call_args[1]["reason"]
        == "Đi trễ hơn thời gian xin phép (14:30 UTC+7): Họp Lab Tuần 1"
    )


@pytest.mark.asyncio
async def test_handle_homework_overdue_creates_violation():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()

    handler = AutomatedViolationHandler(
        create_violation_use_case=create_violation_uc,
        permission_repo=permission_repo,
        user_repo=_make_user_repo(),
        violation_repo=_make_violation_repo(exists=False),
    )

    event = HomeworkOverdueDetected(
        user_id=201,
        homework_id=5,
        homework_title="Bài tập Pytest",
        deadline_date="2026-09-25",
        reason="Chưa hoàn thành bài tập coding (Bài tập Pytest)",
    )

    await handler.handle(event)

    assert create_violation_uc.execute.call_count == 1
    call_args = create_violation_uc.execute.call_args[1]
    assert call_args["user_ids"] == [201]
    assert "Chưa hoàn thành bài tập coding (Bài tập Pytest)" in call_args["reason"]


@pytest.mark.asyncio
async def test_handle_meeting_absence_and_late_are_idempotent():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()
    permission_repo.get_requests_for_meetings.return_value = []
    violation_repo = _make_violation_repo(exists=True)

    handler = AutomatedViolationHandler(
        create_violation_use_case=create_violation_uc,
        permission_repo=permission_repo,
        user_repo=_make_user_repo(),
        violation_repo=violation_repo,
    )

    await handler.handle(
        ParticipantAbsenceRecorded(
            user_id=105,
            meeting_id=1,
            meeting_title="Họp Lab Tuần 1",
            meeting_date="2026-09-25",
        )
    )
    await handler.handle(
        ParticipantLateRecorded(
            user_id=105,
            meeting_id=1,
            meeting_title="Họp Lab Tuần 1",
            check_in_at=datetime(2026, 9, 25, 14, 20, tzinfo=UTC),
            start_time=datetime(2026, 9, 25, 14, 0, tzinfo=UTC),
        )
    )

    # Exceeded-late idempotency check
    permission_repo.get_requests_for_meetings.return_value = [
        PermissionRequest(
            id=9,
            created_by=105,
            note="Trễ",
            payload=LatePayload(
                meeting_id=1,
                start_time=datetime(2026, 9, 25, 14, 10, tzinfo=UTC),
            ),
        )
    ]
    await handler.handle(
        ParticipantLateRecorded(
            user_id=105,
            meeting_id=1,
            meeting_title="Họp Lab Tuần 1",
            check_in_at=datetime(2026, 9, 25, 14, 20, tzinfo=UTC),
            start_time=datetime(2026, 9, 25, 14, 0, tzinfo=UTC),
        )
    )

    assert create_violation_uc.execute.call_count == 0
    assert violation_repo.exists_by_user_and_reason.call_count == 3


@pytest.mark.asyncio
async def test_permission_violation_handler_skips_when_count_is_one():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()
    permission_repo.count_by_user_category_month.return_value = 1

    handler = PermissionViolationHandler(
        create_violation_uc=create_violation_uc,
        permission_repo=permission_repo,
    )

    event = PermissionRequestCreated(
        request_id=1,
        user_id=10,
        category=RequestCategory.ABSENCE,
        note="Xin vắng lần 1",
    )

    await handler.handle(event)

    permission_repo.count_by_user_category_month.assert_called_once()
    assert create_violation_uc.execute.call_count == 0


@pytest.mark.asyncio
async def test_permission_violation_handler_creates_violation_when_exceeding_threshold():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()
    permission_repo.count_by_user_category_month.return_value = 2

    handler = PermissionViolationHandler(
        create_violation_uc=create_violation_uc,
        permission_repo=permission_repo,
    )

    event = PermissionRequestCreated(
        request_id=2,
        user_id=10,
        category=RequestCategory.ABSENCE,
        note="Xin vắng lần 2",
    )

    await handler.handle(event)

    assert create_violation_uc.execute.call_count == 1
    call_args = create_violation_uc.execute.call_args[1]
    assert call_args["user_ids"] == [10]
    assert "Xin vắng sinh hoạt lần 2 trong tháng" in call_args["reason"]
    assert call_args["is_system"] is True


@pytest.mark.asyncio
async def test_permission_violation_handler_creates_violation_for_postpone():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()
    permission_repo.count_by_user_category_month.return_value = 3

    handler = PermissionViolationHandler(
        create_violation_uc=create_violation_uc,
        permission_repo=permission_repo,
    )

    event = PermissionRequestCreated(
        request_id=3,
        user_id=15,
        category=RequestCategory.POSTPONE,
        note="Xin hoãn lần 3",
        start_time=datetime(2026, 11, 5, 12, 0, tzinfo=UTC),
    )

    await handler.handle(event)

    assert create_violation_uc.execute.call_count == 1
    call_args = create_violation_uc.execute.call_args[1]
    assert call_args["user_ids"] == [15]
    assert "Xin tạm hoãn bài tập lần 3 trong tháng 11/2026" in call_args["reason"]


@pytest.mark.asyncio
async def test_permission_violation_handler_skips_unsupported_category():
    create_violation_uc = MagicMock()
    create_violation_uc.execute = AsyncMock()
    permission_repo = MagicMock()

    handler = PermissionViolationHandler(
        create_violation_uc=create_violation_uc,
        permission_repo=permission_repo,
    )

    event = PermissionRequestCreated(
        request_id=4,
        user_id=10,
        category=RequestCategory.LATE,
        note="Đi trễ",
    )

    await handler.handle(event)

    permission_repo.count_by_user_category_month.assert_not_called()
    assert create_violation_uc.execute.call_count == 0
