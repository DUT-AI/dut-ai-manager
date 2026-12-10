from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import model_validator

from app.meeting.domain.attendance_policy import AttendancePolicy
from app.meeting.domain.value_objects import (
    AttendanceFinalizationResult,
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
    UserRef,
)
from app.shared.domain.base_entity import BaseAuditEntity
from app.shared.domain.datetime_types import ensure_utc

if TYPE_CHECKING:
    from app.meeting.domain.meeting import Meeting


class MeetingParticipant(BaseAuditEntity):
    """Thành viên tham gia buổi họp (Domain Entity)"""

    user_id: int
    meeting_id: int | None = None
    role: ParticipantRole = ParticipantRole.TRAINEE
    attendance_status: AttendanceStatus = AttendanceStatus.NOT_CHECKED_IN
    punctuality_status: PunctualityStatus = PunctualityStatus.PENDING
    check_in_method: CheckInMethod | None = None
    is_manual_override: bool = False
    check_in_at: datetime | None = None
    check_out_at: datetime | None = None
    link_image: str | None = None
    check_in_event_id: str | None = None
    check_out_event_id: str | None = None
    user: UserRef | None = None

    @model_validator(mode="after")
    def _validate_status_matrix(self) -> MeetingParticipant:
        AttendancePolicy.validate_status_combination(
            self.attendance_status,
            self.punctuality_status,
        )
        return self

    def record_check_in(
        self,
        meeting: Meeting,
        check_in_time: datetime,
        method: CheckInMethod,
        late_expected_arrival: datetime | None = None,
        image_url: str | None = None,
        event_id: str | None = None,
    ) -> tuple[bool, str, bool]:
        """Record a check-in event via AttendancePolicy rules, preserving idempotency."""
        check_in_time_utc = ensure_utc(check_in_time)

        if event_id is not None and self.check_in_event_id == event_id:
            is_late_existing = self.punctuality_status in (
                PunctualityStatus.LATE_EXCUSED,
                PunctualityStatus.LATE_UNEXCUSED,
            )
            return False, "Yêu cầu điểm danh trùng lặp, đã bỏ qua", is_late_existing

        if self.attendance_status in (
            AttendanceStatus.CHECKED_IN,
            AttendanceStatus.CHECKED_OUT,
        ):
            is_late_existing = self.punctuality_status in (
                PunctualityStatus.LATE_EXCUSED,
                PunctualityStatus.LATE_UNEXCUSED,
            )
            return (
                False,
                "Thành viên đã điểm danh cho buổi họp này rồi",
                is_late_existing,
            )

        if self.attendance_status == AttendanceStatus.ABSENT:
            return (
                False,
                "Thành viên đã được chốt vắng mặt, không thể tự động điểm danh",
                False,
            )

        if method in (
            CheckInMethod.CARD,
            CheckInMethod.FACE,
        ) and not AttendancePolicy.is_within_check_in_window(
            meeting, check_in_time_utc
        ):
            return (
                False,
                "Buổi họp không nằm trong khung thời gian điểm danh hợp lệ",
                False,
            )

        punctuality = AttendancePolicy.evaluate_check_in_punctuality(
            meeting=meeting,
            check_in_time=check_in_time_utc,
            late_expected_arrival=late_expected_arrival,
        )
        AttendancePolicy.validate_status_combination(
            AttendanceStatus.CHECKED_IN,
            punctuality,
        )

        self.attendance_status = AttendanceStatus.CHECKED_IN
        self.punctuality_status = punctuality
        self.check_in_method = method
        self.check_in_at = check_in_time_utc
        self.is_manual_override = False
        if image_url:
            self.link_image = image_url
        if event_id:
            self.check_in_event_id = event_id

        is_late = punctuality in (
            PunctualityStatus.LATE_EXCUSED,
            PunctualityStatus.LATE_UNEXCUSED,
        )
        msg = "Điểm danh thành công (đi trễ)" if is_late else "Điểm danh thành công"
        return True, msg, is_late

    def record_check_out(
        self,
        check_out_time: datetime,
        event_id: str | None = None,
    ) -> tuple[bool, str]:
        """Transition CHECKED_IN -> CHECKED_OUT while preserving punctuality and check-in metadata."""
        check_out_time_utc = ensure_utc(check_out_time)

        if event_id is not None and self.check_out_event_id == event_id:
            return False, "Yêu cầu check-out trùng lặp, đã bỏ qua"

        if self.attendance_status == AttendanceStatus.CHECKED_OUT:
            return False, "Thành viên đã check-out trước đó"

        if (
            self.attendance_status != AttendanceStatus.CHECKED_IN
            or self.check_in_at is None
        ):
            return False, "Thành viên chưa check-in, không thể check-out"

        if check_out_time_utc < ensure_utc(self.check_in_at):
            raise ValueError(
                "Thời gian check-out không được nhỏ hơn thời gian check-in"
            )

        AttendancePolicy.validate_status_combination(
            AttendanceStatus.CHECKED_OUT,
            self.punctuality_status,
        )
        self.attendance_status = AttendanceStatus.CHECKED_OUT
        self.check_out_at = check_out_time_utc
        if event_id:
            self.check_out_event_id = event_id

        return True, "Check-out thành công"

    def reset_to_not_checked_in(
        self,
        meeting: Meeting,
        has_absence_permission: bool = False,
    ) -> None:
        """Reset attendance to NOT_CHECKED_IN, clearing check-in metadata and manual override."""
        self.attendance_status = AttendanceStatus.NOT_CHECKED_IN
        self.check_in_at = None
        self.check_out_at = None
        self.link_image = None
        self.check_in_method = None
        self.check_in_event_id = None
        self.check_out_event_id = None
        self.is_manual_override = False
        self.punctuality_status = AttendancePolicy.recompute_after_permission_change(
            participant=self,
            meeting=meeting,
            has_absence_permission=has_absence_permission,
        )

    def apply_manual_override(
        self,
        meeting: Meeting,
        attendance_status: AttendanceStatus,
        punctuality_status: PunctualityStatus,
        check_in_at: datetime | None = None,
        check_out_at: datetime | None = None,
        has_absence_permission: bool = False,
        default_check_in_at: datetime | None = None,
    ) -> None:
        """Apply an Admin/Trainer manual status update validated against AttendancePolicy."""
        AttendancePolicy.validate_status_combination(
            attendance_status, punctuality_status
        )

        if (
            attendance_status == AttendanceStatus.NOT_CHECKED_IN
            and punctuality_status == PunctualityStatus.PENDING
        ):
            self.reset_to_not_checked_in(
                meeting=meeting,
                has_absence_permission=has_absence_permission,
            )
            return

        if attendance_status in (
            AttendanceStatus.NOT_CHECKED_IN,
            AttendanceStatus.ABSENT,
        ):
            self.attendance_status = attendance_status
            self.punctuality_status = punctuality_status
            self.check_in_at = None
            self.check_out_at = None
            self.check_in_method = None
            self.is_manual_override = True
            return

        fallback_ci = (
            ensure_utc(self.check_in_at)
            if self.check_in_at is not None
            else (
                ensure_utc(default_check_in_at)
                if default_check_in_at is not None
                else ensure_utc(meeting.start_time)
            )
        )
        resolved_ci = (
            ensure_utc(check_in_at) if check_in_at is not None else fallback_ci
        )

        if attendance_status == AttendanceStatus.CHECKED_IN:
            self.check_in_at = resolved_ci
            self.check_out_at = None
        else:
            fallback_co = (
                ensure_utc(self.check_out_at)
                if self.check_out_at is not None
                else ensure_utc(meeting.end_time)
            )
            resolved_co = (
                ensure_utc(check_out_at) if check_out_at is not None else fallback_co
            )
            if resolved_co < resolved_ci:
                raise ValueError(
                    "Thời gian check-out không được nhỏ hơn thời gian check-in"
                )
            self.check_in_at = resolved_ci
            self.check_out_at = resolved_co

        if self.check_in_method is None:
            self.check_in_method = CheckInMethod.ADMIN
        self.attendance_status = attendance_status
        self.punctuality_status = punctuality_status
        self.is_manual_override = True

    def apply_permission_state(
        self,
        meeting: Meeting,
        has_absence_permission: bool,
        late_expected_arrival: datetime | None = None,
    ) -> PunctualityStatus:
        """Synchronize punctuality_status with active permission requests via AttendancePolicy."""
        if not self.is_manual_override:
            new_punctuality = AttendancePolicy.recompute_after_permission_change(
                participant=self,
                meeting=meeting,
                has_absence_permission=has_absence_permission,
                late_expected_arrival=late_expected_arrival,
            )
            AttendancePolicy.validate_status_combination(
                self.attendance_status,
                new_punctuality,
            )
            self.punctuality_status = new_punctuality
        return self.punctuality_status

    def finalize_attendance(
        self,
        meeting: Meeting,
        has_absence_permission: bool,
        late_expected_arrival: datetime | None = None,
    ) -> AttendanceFinalizationResult:
        """Finalize attendance for the 23:59 reconciliation job, respecting manual overrides."""
        if self.is_manual_override:
            return AttendanceFinalizationResult(
                skipped_by_manual_override=True,
                should_publish_absence=False,
                should_publish_late=False,
                attendance_status=self.attendance_status,
                punctuality_status=self.punctuality_status,
            )

        if not meeting.require_check_in:
            if self.attendance_status == AttendanceStatus.CHECKED_IN:
                end_utc = ensure_utc(meeting.end_time)
                check_in_utc = (
                    ensure_utc(self.check_in_at)
                    if self.check_in_at is not None
                    else end_utc
                )
                self.attendance_status = AttendanceStatus.CHECKED_OUT
                if self.check_out_at is None:
                    self.check_out_at = max(end_utc, check_in_utc)
                self.punctuality_status = PunctualityStatus.ON_TIME
            return AttendanceFinalizationResult(
                skipped_by_manual_override=False,
                should_publish_absence=False,
                should_publish_late=False,
                attendance_status=self.attendance_status,
                punctuality_status=self.punctuality_status,
            )

        if self.attendance_status in (
            AttendanceStatus.NOT_CHECKED_IN,
            AttendanceStatus.ABSENT,
        ):
            punctuality = AttendancePolicy.evaluate_absence_punctuality(
                has_absence_permission=has_absence_permission
            )
            AttendancePolicy.validate_status_combination(
                AttendanceStatus.ABSENT, punctuality
            )
            self.attendance_status = AttendanceStatus.ABSENT
            self.punctuality_status = punctuality
            self.check_in_at = None
            self.check_out_at = None
            self.check_in_method = None
            return AttendanceFinalizationResult(
                skipped_by_manual_override=False,
                should_publish_absence=(
                    punctuality == PunctualityStatus.ABSENT_UNEXCUSED
                ),
                should_publish_late=False,
                attendance_status=self.attendance_status,
                punctuality_status=self.punctuality_status,
            )

        if self.attendance_status == AttendanceStatus.CHECKED_IN:
            end_utc = ensure_utc(meeting.end_time)
            check_in_utc = (
                ensure_utc(self.check_in_at)
                if self.check_in_at is not None
                else end_utc
            )
            self.attendance_status = AttendanceStatus.CHECKED_OUT
            if self.check_out_at is None:
                self.check_out_at = max(end_utc, check_in_utc)

        if self.check_in_at is not None:
            self.punctuality_status = AttendancePolicy.evaluate_check_in_punctuality(
                meeting=meeting,
                check_in_time=self.check_in_at,
                late_expected_arrival=late_expected_arrival,
            )

        AttendancePolicy.validate_status_combination(
            self.attendance_status,
            self.punctuality_status,
        )
        return AttendanceFinalizationResult(
            skipped_by_manual_override=False,
            should_publish_absence=False,
            should_publish_late=(
                self.punctuality_status == PunctualityStatus.LATE_UNEXCUSED
            ),
            attendance_status=self.attendance_status,
            punctuality_status=self.punctuality_status,
        )


MeetingParticipant.model_rebuild()

__all__ = ["MeetingParticipant"]
