"""Unit tests for user timezone setting, validation, and timezone-aware formatting."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from app.reminder.application.reminder_dispatcher import ReminderDispatcher
from app.reminder.domain.entity import ReminderStage, ReminderStatus, TaskType
from app.shared.domain.datetime_types import (
    DEFAULT_TIMEZONE,
    parse_to_utc_for_timezone,
    to_user_time,
    validate_iana_timezone,
)
from app.user.application.dtos import UserCreate, UserSettingsUpdate
from app.user.domain.entity import UserEntity


def test_user_entity_requires_timezone_without_default():
    """UserEntity must fail fast when timezone is omitted (No Fake Optionals)."""
    with pytest.raises(ValidationError):
        UserEntity(name="Test User", email="test@example.com")  # type: ignore[call-arg]


def test_user_create_defaults_to_vietnam_timezone():
    dto = UserCreate(name="New User", email="new@example.com")
    assert dto.timezone == DEFAULT_TIMEZONE == "Asia/Ho_Chi_Minh"


def test_user_settings_update_validates_iana_timezone():
    valid = UserSettingsUpdate(timezone="Asia/Tokyo")
    assert valid.timezone == "Asia/Tokyo"

    with pytest.raises(ValidationError):
        UserSettingsUpdate(timezone="Invalid/Zone")

    with pytest.raises(ValidationError):
        UserSettingsUpdate(timezone="   ")


def test_validate_iana_timezone_supports_dst_zones():
    assert validate_iana_timezone("America/New_York") == "America/New_York"


def test_to_user_time_and_dst_handling():
    # Winter (EST = UTC-5): 2026-01-15 15:00 UTC -> 10:00 EST
    winter_utc = datetime(2026, 1, 15, 15, 0, tzinfo=UTC)
    assert to_user_time(winter_utc, "America/New_York").strftime("%H:%M") == "10:00"

    # Summer (EDT = UTC-4): 2026-07-15 15:00 UTC -> 11:00 EDT
    summer_utc = datetime(2026, 7, 15, 15, 0, tzinfo=UTC)
    assert to_user_time(summer_utc, "America/New_York").strftime("%H:%M") == "11:00"

    # Tokyo (UTC+9): 2026-12-03 08:00 UTC -> 17:00 JST
    utc_dt = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
    assert to_user_time(utc_dt, "Asia/Tokyo").strftime("%d/%m/%Y %H:%M") == "03/12/2026 17:00"


def test_parse_to_utc_for_timezone_cross_date_boundary():
    # 2026-12-01 22:00 in America/New_York (EST UTC-5) = 2026-12-02 03:00 UTC
    parsed = parse_to_utc_for_timezone("2026-12-01 22:00:00", "America/New_York")
    assert parsed is not None
    assert parsed == datetime(2026, 12, 2, 3, 0, tzinfo=UTC)


@pytest.mark.asyncio
async def test_reminder_dispatcher_formats_deadline_in_user_timezone():
    notification_repo = MagicMock()
    user_repo = MagicMock()
    unified_dispatcher = MagicMock()
    unified_dispatcher.dispatch = AsyncMock(return_value=MagicMock(success=True))

    user_repo.get_by_id.return_value = UserEntity(
        id=42,
        name="Tokyo Member",
        email="tokyo@example.com",
        timezone="Asia/Tokyo",
    )

    dispatcher = ReminderDispatcher(
        notification_repo=notification_repo,
        user_repo=user_repo,
        unified_dispatcher=unified_dispatcher,
    )

    deadline_utc = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
    now_utc = datetime(2026, 12, 3, 4, 0, tzinfo=UTC)

    status = await dispatcher.dispatch(
        task_type=TaskType.HOMEWORK,
        task_id=100,
        task_title="Bài tập tuần 5",
        user_id=42,
        deadline=deadline_utc,
        stage=ReminderStage.OFFSET_4H,
        action_url="/homeworks/100",
        now=now_utc,
    )

    assert status == ReminderStatus.SENT
    dispatched_payload = unified_dispatcher.dispatch.call_args[0][0]
    assert "03/12/2026 17:00" in dispatched_payload.content
    assert "UTC" not in dispatched_payload.content
    assert "Asia/Tokyo" not in dispatched_payload.content


def test_homework_scanner_preserves_exact_midnight_deadline():
    from app.homework.domain.entity import Homework
    from app.reminder.application.scanners.homework_scanner import HomeworkTaskScanner

    submission_repo = MagicMock()
    submission_repo.get_submissions_by_user.return_value = []
    scanner = HomeworkTaskScanner(
        homework_repo=MagicMock(),
        homework_assignee_repo=MagicMock(),
        homework_submission_repo=submission_repo,
        homework_exercise_repo=MagicMock(),
    )
    # 2026-12-05 00:00:00+07:00 == 2026-12-04 17:00:00+00:00
    midnight_vn_in_utc = datetime(2026, 12, 4, 17, 0, tzinfo=UTC)
    now_utc = datetime(2026, 12, 4, 16, 15, tzinfo=UTC)  # 45 min before deadline
    hw = MagicMock(spec=Homework)
    hw.id = 1
    hw.title = "Test HW"
    hw.evaluate_submissions.return_value = MagicMock(is_submitted=False)
    assignee = MagicMock(user_id=42, deadline=midnight_vn_in_utc)

    candidate = scanner._evaluate_assignee_candidate(
        hw=hw, assignee=assignee, now_utc=now_utc, hw_exercises=[]
    )
    assert candidate is not None
    assert candidate.deadline == midnight_vn_in_utc
