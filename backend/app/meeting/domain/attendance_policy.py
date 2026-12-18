from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, ClassVar

from app.meeting.domain.value_objects import AttendanceStatus, PunctualityStatus
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import ValidationDomainError

if TYPE_CHECKING:
    from app.meeting.domain.meeting import Meeting
    from app.meeting.domain.participant import MeetingParticipant


class AttendancePolicy:
    """Stateless Domain Service serving as the Single Source of Truth for attendance rules."""

    LATE_GRACE_MINUTES: ClassVar[int] = 5
    CHECK_IN_EARLY_WINDOW_MINUTES: ClassVar[int] = 30

    VALID_STATUS_COMBINATIONS: ClassVar[
        dict[AttendanceStatus, frozenset[PunctualityStatus]]
    ] = {
        AttendanceStatus.NOT_CHECKED_IN: frozenset(
            {
                PunctualityStatus.PENDING,
                PunctualityStatus.ABSENT_EXCUSED,
            }
        ),
        AttendanceStatus.CHECKED_IN: frozenset(
            {
                PunctualityStatus.ON_TIME,
                PunctualityStatus.LATE_EXCUSED,
                PunctualityStatus.LATE_UNEXCUSED,
            }
        ),
        AttendanceStatus.CHECKED_OUT: frozenset(
            {
                PunctualityStatus.ON_TIME,
                PunctualityStatus.LATE_EXCUSED,
                PunctualityStatus.LATE_UNEXCUSED,
            }
        ),
        AttendanceStatus.ABSENT: frozenset(
            {
                PunctualityStatus.ABSENT_EXCUSED,
                PunctualityStatus.ABSENT_UNEXCUSED,
            }
        ),
    }

    @classmethod
    def validate_status_combination(
        cls,
        attendance_status: AttendanceStatus,
        punctuality_status: PunctualityStatus,
    ) -> None:
        """Validate that (attendance_status, punctuality_status) belongs to the allowed matrix."""
        allowed = cls.VALID_STATUS_COMBINATIONS.get(attendance_status, frozenset())
        if punctuality_status not in allowed:
            raise ValidationDomainError(
                f"Tổ hợp trạng thái không hợp lệ: {attendance_status.value} "
                f"không thể đi cùng {punctuality_status.value}"
            )

    @classmethod
    def is_within_check_in_window(
        cls,
        meeting: Meeting,
        check_in_time: datetime,
    ) -> bool:
        """Check whether check_in_time falls within [start_time - 30m, end_time]."""
        ci = ensure_utc(check_in_time)
        window_start = ensure_utc(meeting.start_time) - timedelta(
            minutes=cls.CHECK_IN_EARLY_WINDOW_MINUTES
        )
        window_end = ensure_utc(meeting.end_time)
        return window_start <= ci <= window_end

    @classmethod
    def is_late(
        cls,
        meeting: Meeting,
        check_in_time: datetime,
    ) -> bool:
        """Return True if meeting requires check-in and check_in_time > start_time + 5m."""
        if not meeting.require_check_in:
            return False
        ci = ensure_utc(check_in_time)
        st = ensure_utc(meeting.start_time)
        return ci > (st + timedelta(minutes=cls.LATE_GRACE_MINUTES))

    @classmethod
    def evaluate_check_in_punctuality(
        cls,
        meeting: Meeting,
        check_in_time: datetime,
        late_expected_arrival: datetime | None = None,
    ) -> PunctualityStatus:
        """Determine punctuality status for a check-in timestamp."""
        if not cls.is_late(meeting, check_in_time):
            return PunctualityStatus.ON_TIME

        if late_expected_arrival is not None and ensure_utc(check_in_time) <= ensure_utc(
            late_expected_arrival
        ):
            return PunctualityStatus.LATE_EXCUSED

        return PunctualityStatus.LATE_UNEXCUSED

    @classmethod
    def evaluate_absence_punctuality(
        cls,
        has_absence_permission: bool,
    ) -> PunctualityStatus:
        """Determine punctuality status for an absent participant."""
        if has_absence_permission:
            return PunctualityStatus.ABSENT_EXCUSED
        return PunctualityStatus.ABSENT_UNEXCUSED

    @classmethod
    def recompute_after_permission_change(
        cls,
        participant: MeetingParticipant,
        meeting: Meeting,
        has_absence_permission: bool,
        late_expected_arrival: datetime | None = None,
    ) -> PunctualityStatus:
        """
        Purely recompute punctuality_status when an ABSENCE/LATE permission is created,
        deleted, or restored, preserving manual overrides and physical check-in state.
        """
        if participant.is_manual_override:
            return participant.punctuality_status

        if participant.attendance_status == AttendanceStatus.NOT_CHECKED_IN:
            return (
                PunctualityStatus.ABSENT_EXCUSED
                if has_absence_permission
                else PunctualityStatus.PENDING
            )

        if participant.attendance_status in (
            AttendanceStatus.CHECKED_IN,
            AttendanceStatus.CHECKED_OUT,
        ):
            if participant.check_in_at is not None:
                return cls.evaluate_check_in_punctuality(
                    meeting=meeting,
                    check_in_time=participant.check_in_at,
                    late_expected_arrival=late_expected_arrival,
                )
            return participant.punctuality_status

        return cls.evaluate_absence_punctuality(
            has_absence_permission=has_absence_permission
        )


__all__ = ["AttendancePolicy"]
