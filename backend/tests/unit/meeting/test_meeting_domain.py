from datetime import UTC, datetime, timedelta

import pytest

from app.meeting.domain.attendance_policy import AttendancePolicy
from app.meeting.domain.entity import (
    AttendanceStatus,
    CheckInMethod,
    Meeting,
    MeetingParticipant,
    PunctualityStatus,
)
from app.shared.domain.datetime_types import format_user_time_with_offset
from app.shared.domain.exceptions import ValidationDomainError


def _make_meeting(
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    require_check_in: bool = True,
    participants: list[MeetingParticipant] | None = None,
) -> Meeting:
    st = start_time or datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    et = end_time or (st + timedelta(hours=2))
    return Meeting(
        id=10,
        title="Weekly Lab Meeting",
        start_time=st,
        end_time=et,
        require_check_in=require_check_in,
        participants=participants or [],
    )


# ---------------------------------------------------------------------------
# T002: format_user_time_with_offset
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("dt_utc", "tz_name", "expected"),
    [
        (
            datetime(2026, 12, 10, 7, 30, tzinfo=UTC),
            "Asia/Ho_Chi_Minh",
            "14:30 UTC+7",
        ),
        (
            datetime(2026, 12, 10, 7, 30, tzinfo=UTC),
            "Asia/Tokyo",
            "16:30 UTC+9",
        ),
        (
            datetime(2026, 1, 15, 12, 0, tzinfo=UTC),
            "America/New_York",
            "07:00 UTC-5",
        ),
        (
            datetime(2026, 7, 15, 12, 0, tzinfo=UTC),
            "America/New_York",
            "08:00 UTC-4",
        ),
        (
            datetime(2026, 12, 10, 7, 30, tzinfo=UTC),
            "Asia/Kolkata",
            "13:00 UTC+5:30",
        ),
        (
            datetime(2026, 12, 10, 7, 30, tzinfo=UTC),
            "UTC",
            "07:30 UTC+0",
        ),
    ],
)
def test_format_user_time_with_offset(
    dt_utc: datetime, tz_name: str, expected: str
) -> None:
    assert format_user_time_with_offset(dt_utc, tz_name) == expected


def test_format_user_time_with_offset_custom_format() -> None:
    dt_utc = datetime(2026, 12, 10, 7, 30, tzinfo=UTC)
    assert (
        format_user_time_with_offset(dt_utc, "Asia/Tokyo", time_fmt="%Y-%m-%d %H:%M")
        == "2026-12-10 16:30 UTC+9"
    )


# ---------------------------------------------------------------------------
# T018: AttendancePolicy
# ---------------------------------------------------------------------------


def test_attendance_policy_constants() -> None:
    assert AttendancePolicy.LATE_GRACE_MINUTES == 5
    assert AttendancePolicy.CHECK_IN_EARLY_WINDOW_MINUTES == 30


@pytest.mark.parametrize(
    ("attendance_status", "punctuality_status", "is_valid"),
    [
        (AttendanceStatus.NOT_CHECKED_IN, PunctualityStatus.PENDING, True),
        (AttendanceStatus.NOT_CHECKED_IN, PunctualityStatus.ABSENT_EXCUSED, True),
        (AttendanceStatus.NOT_CHECKED_IN, PunctualityStatus.ON_TIME, False),
        (AttendanceStatus.NOT_CHECKED_IN, PunctualityStatus.LATE_EXCUSED, False),
        (AttendanceStatus.NOT_CHECKED_IN, PunctualityStatus.LATE_UNEXCUSED, False),
        (AttendanceStatus.NOT_CHECKED_IN, PunctualityStatus.ABSENT_UNEXCUSED, False),
        (AttendanceStatus.CHECKED_IN, PunctualityStatus.ON_TIME, True),
        (AttendanceStatus.CHECKED_IN, PunctualityStatus.LATE_EXCUSED, True),
        (AttendanceStatus.CHECKED_IN, PunctualityStatus.LATE_UNEXCUSED, True),
        (AttendanceStatus.CHECKED_IN, PunctualityStatus.PENDING, False),
        (AttendanceStatus.CHECKED_IN, PunctualityStatus.ABSENT_EXCUSED, False),
        (AttendanceStatus.CHECKED_IN, PunctualityStatus.ABSENT_UNEXCUSED, False),
        (AttendanceStatus.CHECKED_OUT, PunctualityStatus.ON_TIME, True),
        (AttendanceStatus.CHECKED_OUT, PunctualityStatus.LATE_EXCUSED, True),
        (AttendanceStatus.CHECKED_OUT, PunctualityStatus.LATE_UNEXCUSED, True),
        (AttendanceStatus.CHECKED_OUT, PunctualityStatus.PENDING, False),
        (AttendanceStatus.CHECKED_OUT, PunctualityStatus.ABSENT_EXCUSED, False),
        (AttendanceStatus.CHECKED_OUT, PunctualityStatus.ABSENT_UNEXCUSED, False),
        (AttendanceStatus.ABSENT, PunctualityStatus.ABSENT_EXCUSED, True),
        (AttendanceStatus.ABSENT, PunctualityStatus.ABSENT_UNEXCUSED, True),
        (AttendanceStatus.ABSENT, PunctualityStatus.PENDING, False),
        (AttendanceStatus.ABSENT, PunctualityStatus.ON_TIME, False),
        (AttendanceStatus.ABSENT, PunctualityStatus.LATE_EXCUSED, False),
        (AttendanceStatus.ABSENT, PunctualityStatus.LATE_UNEXCUSED, False),
    ],
)
def test_validate_status_combination_matrix(
    attendance_status: AttendanceStatus,
    punctuality_status: PunctualityStatus,
    is_valid: bool,
) -> None:
    if is_valid:
        AttendancePolicy.validate_status_combination(
            attendance_status, punctuality_status
        )
    else:
        with pytest.raises(
            ValidationDomainError, match="Tổ hợp trạng thái không hợp lệ"
        ):
            AttendancePolicy.validate_status_combination(
                attendance_status, punctuality_status
            )


def test_is_within_check_in_window_boundaries() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    end = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start, end_time=end)

    assert (
        AttendancePolicy.is_within_check_in_window(
            meeting, start - timedelta(minutes=30)
        )
        is True
    )
    assert (
        AttendancePolicy.is_within_check_in_window(
            meeting, start - timedelta(minutes=31)
        )
        is False
    )
    assert AttendancePolicy.is_within_check_in_window(meeting, end) is True
    assert (
        AttendancePolicy.is_within_check_in_window(meeting, end + timedelta(seconds=1))
        is False
    )


def test_is_late_five_minute_grace_and_require_check_in() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start, require_check_in=True)

    assert AttendancePolicy.is_late(meeting, start + timedelta(minutes=5)) is False
    assert (
        AttendancePolicy.is_late(meeting, start + timedelta(minutes=5, seconds=1))
        is True
    )

    no_checkin_meeting = _make_meeting(start_time=start, require_check_in=False)
    assert (
        AttendancePolicy.is_late(no_checkin_meeting, start + timedelta(minutes=45))
        is False
    )
    assert (
        AttendancePolicy.evaluate_check_in_punctuality(
            no_checkin_meeting, start + timedelta(minutes=45)
        )
        == PunctualityStatus.ON_TIME
    )


def test_recompute_after_permission_change_preserves_check_in_and_override() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start)

    checked_in_late = MeetingParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_EXCUSED,
        check_in_method=CheckInMethod.CARD,
        check_in_at=start + timedelta(minutes=15),
    )
    recomputed = AttendancePolicy.recompute_after_permission_change(
        participant=checked_in_late,
        meeting=meeting,
        has_absence_permission=False,
        late_expected_arrival=None,
    )
    assert recomputed == PunctualityStatus.LATE_UNEXCUSED

    manual_participant = MeetingParticipant(
        id=2,
        meeting_id=10,
        user_id=102,
        attendance_status=AttendanceStatus.ABSENT,
        punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
        is_manual_override=True,
    )
    assert (
        AttendancePolicy.recompute_after_permission_change(
            participant=manual_participant,
            meeting=meeting,
            has_absence_permission=False,
        )
        == PunctualityStatus.ABSENT_EXCUSED
    )


# ---------------------------------------------------------------------------
# T018: MeetingParticipant
# ---------------------------------------------------------------------------


def test_participant_record_check_in_on_time_within_grace() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start)
    check_in_time = start + timedelta(minutes=4)

    participant = MeetingParticipant(id=1, meeting_id=10, user_id=101)
    success, _, is_late = participant.record_check_in(
        meeting=meeting,
        check_in_time=check_in_time,
        method=CheckInMethod.CARD,
        event_id="evt_ci_1",
    )

    assert success is True
    assert is_late is False
    assert participant.attendance_status == AttendanceStatus.CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.ON_TIME
    assert participant.check_in_method == CheckInMethod.CARD
    assert participant.check_in_at == check_in_time
    assert participant.check_in_event_id == "evt_ci_1"


def test_participant_record_check_in_late_excused_and_exceeded() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start)
    expected_arrival = start + timedelta(minutes=20)

    p_excused = MeetingParticipant(id=2, meeting_id=10, user_id=102)
    ok1, _, is_late1 = p_excused.record_check_in(
        meeting=meeting,
        check_in_time=start + timedelta(minutes=18),
        method=CheckInMethod.FACE,
        late_expected_arrival=expected_arrival,
        image_url="https://minio/face.jpg",
    )
    assert ok1 is True
    assert is_late1 is True
    assert p_excused.attendance_status == AttendanceStatus.CHECKED_IN
    assert p_excused.punctuality_status == PunctualityStatus.LATE_EXCUSED
    assert p_excused.check_in_method == CheckInMethod.FACE
    assert p_excused.link_image == "https://minio/face.jpg"

    p_exceeded = MeetingParticipant(id=3, meeting_id=10, user_id=103)
    ok2, _, is_late2 = p_exceeded.record_check_in(
        meeting=meeting,
        check_in_time=start + timedelta(minutes=25),
        method=CheckInMethod.CARD,
        late_expected_arrival=expected_arrival,
    )
    assert ok2 is True
    assert is_late2 is True
    assert p_exceeded.punctuality_status == PunctualityStatus.LATE_UNEXCUSED


def test_participant_record_check_in_idempotent_when_already_checked_in() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start)
    original_ci = start + timedelta(minutes=15)

    participant = MeetingParticipant(
        id=4,
        meeting_id=10,
        user_id=104,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_EXCUSED,
        check_in_method=CheckInMethod.CARD,
        check_in_at=original_ci,
        check_in_event_id="evt_1",
    )

    ok_dup, _, is_late = participant.record_check_in(
        meeting=meeting,
        check_in_time=start + timedelta(minutes=25),
        method=CheckInMethod.FACE,
        image_url="https://minio/new.jpg",
        event_id="evt_2",
    )
    assert ok_dup is False
    assert is_late is True
    assert participant.check_in_at == original_ci
    assert participant.check_in_method == CheckInMethod.CARD
    assert participant.link_image is None
    assert participant.check_in_event_id == "evt_1"


def test_participant_record_check_in_rejected_after_meeting_end() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    end = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start, end_time=end)

    participant = MeetingParticipant(id=5, meeting_id=10, user_id=105)
    ok, _, _ = participant.record_check_in(
        meeting=meeting,
        check_in_time=end + timedelta(minutes=5),
        method=CheckInMethod.FACE,
    )
    assert ok is False
    assert participant.attendance_status == AttendanceStatus.NOT_CHECKED_IN


def test_participant_record_check_in_overrides_prior_absence_permission() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start)

    participant = MeetingParticipant(
        id=6,
        meeting_id=10,
        user_id=106,
        attendance_status=AttendanceStatus.NOT_CHECKED_IN,
        punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
    )
    ok, _, is_late = participant.record_check_in(
        meeting=meeting,
        check_in_time=start + timedelta(minutes=2),
        method=CheckInMethod.CARD,
    )
    assert ok is True
    assert is_late is False
    assert participant.attendance_status == AttendanceStatus.CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.ON_TIME


def test_participant_record_check_out_preserves_punctuality_and_check_in_event_id() -> (
    None
):
    check_in_time = datetime(2026, 12, 10, 7, 15, tzinfo=UTC)
    check_out_time = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    participant = MeetingParticipant(
        id=7,
        meeting_id=10,
        user_id=107,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_UNEXCUSED,
        check_in_method=CheckInMethod.FACE,
        check_in_at=check_in_time,
        check_in_event_id="evt_in",
    )

    ok, _ = participant.record_check_out(
        check_out_time=check_out_time,
        event_id="evt_out",
    )
    assert ok is True
    assert participant.attendance_status == AttendanceStatus.CHECKED_OUT
    assert participant.punctuality_status == PunctualityStatus.LATE_UNEXCUSED
    assert participant.check_in_method == CheckInMethod.FACE
    assert participant.check_in_event_id == "evt_in"
    assert participant.check_out_event_id == "evt_out"
    assert participant.check_out_at == check_out_time

    # Idempotent retry
    ok_retry, _ = participant.record_check_out(
        check_out_time=check_out_time + timedelta(minutes=5),
        event_id="evt_out",
    )
    assert ok_retry is False
    assert participant.check_out_at == check_out_time


def test_participant_record_check_out_before_check_in_raises() -> None:
    check_in_time = datetime(2026, 12, 10, 7, 15, tzinfo=UTC)
    participant = MeetingParticipant(
        id=8,
        meeting_id=10,
        user_id=108,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.CARD,
        check_in_at=check_in_time,
    )
    with pytest.raises(ValidationDomainError, match="check-out"):
        participant.record_check_out(
            check_out_time=check_in_time - timedelta(minutes=1)
        )


def test_participant_manual_override_and_reset() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start)
    participant = MeetingParticipant(id=9, meeting_id=10, user_id=109)

    participant.apply_manual_override(
        meeting=meeting,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
    )
    assert participant.attendance_status == AttendanceStatus.CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.ON_TIME
    assert participant.check_in_method == CheckInMethod.ADMIN
    assert participant.check_in_at == start
    assert participant.is_manual_override is True

    # Invalid combination rejected
    with pytest.raises(ValidationDomainError, match="Tổ hợp trạng thái không hợp lệ"):
        participant.apply_manual_override(
            meeting=meeting,
            attendance_status=AttendanceStatus.CHECKED_IN,
            punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
        )

    # Reset clears fields & sets ABSENT_EXCUSED if absence permission remains
    participant.reset_to_not_checked_in(meeting=meeting, has_absence_permission=True)
    assert participant.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
    assert participant.check_in_at is None
    assert participant.check_out_at is None
    assert participant.check_in_method is None
    assert participant.is_manual_override is False


def test_participant_finalize_attendance_respects_manual_override() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    end = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
    meeting = _make_meeting(start_time=start, end_time=end)

    overridden = MeetingParticipant(
        id=10,
        meeting_id=10,
        user_id=110,
        attendance_status=AttendanceStatus.ABSENT,
        punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
        is_manual_override=True,
    )
    res_override = overridden.finalize_attendance(
        meeting=meeting,
        has_absence_permission=False,
    )
    assert res_override.skipped_by_manual_override is True
    assert res_override.should_publish_absence is False
    assert res_override.should_publish_late is False
    assert overridden.punctuality_status == PunctualityStatus.ABSENT_EXCUSED

    unexcused_absent = MeetingParticipant(id=11, meeting_id=10, user_id=111)
    res_absent = unexcused_absent.finalize_attendance(
        meeting=meeting,
        has_absence_permission=False,
    )
    assert res_absent.skipped_by_manual_override is False
    assert res_absent.should_publish_absence is True
    assert unexcused_absent.attendance_status == AttendanceStatus.ABSENT
    assert unexcused_absent.punctuality_status == PunctualityStatus.ABSENT_UNEXCUSED

    checked_in_late = MeetingParticipant(
        id=12,
        meeting_id=10,
        user_id=112,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_UNEXCUSED,
        check_in_method=CheckInMethod.CARD,
        check_in_at=start + timedelta(minutes=20),
    )
    res_late = checked_in_late.finalize_attendance(
        meeting=meeting,
        has_absence_permission=False,
    )
    assert res_late.should_publish_late is True
    assert checked_in_late.attendance_status == AttendanceStatus.CHECKED_OUT
    assert checked_in_late.check_out_at == end
    assert checked_in_late.punctuality_status == PunctualityStatus.LATE_UNEXCUSED


# ---------------------------------------------------------------------------
# T018: Meeting delegation & calculate_available_seats
# ---------------------------------------------------------------------------


def test_meeting_is_late_and_calculate_available_seats() -> None:
    start = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    p1 = MeetingParticipant(id=1, meeting_id=10, user_id=1)
    p2 = MeetingParticipant(
        id=2,
        meeting_id=10,
        user_id=2,
        attendance_status=AttendanceStatus.NOT_CHECKED_IN,
        punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
        has_excused_absence=True,
    )
    p3 = MeetingParticipant(id=3, meeting_id=10, user_id=3)
    meeting = _make_meeting(start_time=start, participants=[p1, p2, p3])

    assert meeting.is_late(start + timedelta(minutes=5)) is False
    assert meeting.is_late(start + timedelta(minutes=6)) is True

    # Current contract: p2 releases its seat via has_excused_absence,
    # p3 is excluded through the absence_user_ids projection argument.
    assert meeting.calculate_available_seats(max_seats=10, absence_user_ids={3}) == 9
