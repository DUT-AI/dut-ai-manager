"""
Check Overdue Duties Use Case (for Daily Scheduled Job at 23:59).
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import cast
from zoneinfo import ZoneInfo

from loguru import logger

from app.duty.domain.constants import DUTY_VIOLATION_CHECK_DELAY_DAYS
from app.duty.domain.entity import CleaningDuty, DutyStatus
from app.duty.domain.events import DutyViolated
from app.duty.infrastructure.repository import DutyRepository
from app.meeting.domain.value_objects import AttendanceStatus, PunctualityStatus
from app.meeting.infrastructure.repository import MeetingRepository
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.event_bus import DomainEvent, EventBus
from app.team.infrastructure.repository import TeamRepository
from app.violation.application.create_violation_use_case import CreateViolationUseCase


class CheckOverdueDutiesUseCase:
    """
    Kiểm tra các ca trực nhật trong ngày lúc 23:59.
    Nếu ca trực vẫn PENDING hoặc REJECTED (chưa nộp hoặc bị từ chối và chưa nộp lại),
    tự động phạt những học viên thuộc nhóm trực đã check-in thực tế.
    """

    def __init__(
        self,
        duty_repo: DutyRepository,
        meeting_repo: MeetingRepository,
        team_repo: TeamRepository,
        create_violation_use_case: CreateViolationUseCase,
        event_bus: type[EventBus] = EventBus,
    ):
        self.duty_repo = duty_repo
        self.meeting_repo = meeting_repo
        self.team_repo = team_repo
        self.create_violation_use_case = create_violation_use_case
        self.event_bus = event_bus

    async def execute(self, target_date: date | None = None) -> int:
        if target_date is None:
            now_vn = datetime.now(UTC).astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
            target_date = now_vn.date() - timedelta(
                days=DUTY_VIOLATION_CHECK_DELAY_DAYS
            )

        pending_duties = self.duty_repo.get_pending_duties_for_date(target_date)
        if not pending_duties:
            logger.info(f"Không có ca trực nhật nào quá hạn trong ngày {target_date}")
            return 0

        date_str = target_date.strftime("%d/%m/%Y")
        violations_count = 0
        for duty in pending_duties:
            violations_count += await self._process_duty(duty, date_str)
        return violations_count

    def _resolve_team_member_ids(self, duty: CleaningDuty) -> set[int]:
        t_ids = duty.team_id if isinstance(duty.team_id, list) else [duty.team_id]
        team_member_ids: set[int] = set()
        for t_id in t_ids:
            team = self.team_repo.get_by_id(t_id)
            if team and team.member_ids:
                team_member_ids.update(team.member_ids)
            elif team and team.members:
                team_member_ids.update(m.user_id for m in team.members if m.user_id)
        return team_member_ids

    @staticmethod
    def _resolve_assigned_user_ids(duty: CleaningDuty) -> list[int]:
        if duty.checklist:
            # Chỉ lấy những bạn được phân công đầu việc nhưng CHƯA hoàn thành (chưa tick / chưa approved)
            return [
                item["assignee_id"]
                for item in duty.checklist
                if item.get("assignee_id")
                and not item.get("checked")
                and item.get("status") != "APPROVED"
            ]
        if duty.responsible_ids:
            return list(duty.responsible_ids)
        return []

    @staticmethod
    def _collect_meeting_penalized_users(
        meeting, target_scope_ids: set[int]
    ) -> list[int]:
        if not meeting or not meeting.participants:
            return []

        meeting_creator_id = getattr(meeting, "created_by", None)
        candidates: list[int] = []
        for p in meeting.participants:
            if getattr(p, "is_deleted", False):
                continue
            if meeting_creator_id and p.user_id == meeting_creator_id:
                continue
            if (
                p.attendance_status == AttendanceStatus.ABSENT
                or p.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
            ):
                continue
            if p.check_in_at is not None and p.user_id in target_scope_ids:
                candidates.append(p.user_id)
        return list(dict.fromkeys(candidates))

    @staticmethod
    def _resolve_occurrence_date(duty: CleaningDuty, meeting) -> datetime:
        if duty.meeting_id and meeting and meeting.end_time:
            return ensure_utc(meeting.end_time)
        if duty.meeting_id and meeting and meeting.start_time:
            return ensure_utc(meeting.start_time)
        end_of_day_vn = datetime.combine(duty.duty_date, time(23, 59, 59))
        return ensure_utc(end_of_day_vn)

    async def _process_duty(self, duty: CleaningDuty, date_str: str) -> int:
        assert duty.id is not None

        # Bỏ qua nếu ca trực không ở trạng thái vi phạm
        if duty.status not in (DutyStatus.PENDING, DutyStatus.REJECTED):
            return 0

        team_member_ids = self._resolve_team_member_ids(duty)
        assigned_user_ids = self._resolve_assigned_user_ids(duty)
        meeting = None

        if duty.meeting_id:
            meeting = self.meeting_repo.get_by_id(duty.meeting_id)
            target_scope_ids = (
                set(assigned_user_ids) if assigned_user_ids else team_member_ids
            )
            penalized_user_ids = self._collect_meeting_penalized_users(
                meeting, target_scope_ids
            )
            cancel_msg = (
                f"Ca trực {duty.id} (nhóm {duty.team_id}) không có thành viên check-in -> Chuyển CANCELLED"
            )
            reason = (
                f"Có mặt tại buổi học nhưng không hoàn thành trực nhật phòng Lab ngày {date_str}"
            )
        else:
            penalized_user_ids = list(
                dict.fromkeys(assigned_user_ids)
                if assigned_user_ids
                else team_member_ids
            )
            cancel_msg = (
                f"Ca trực tự do {duty.id} (nhóm {duty.team_id}) không có thành viên -> Chuyển CANCELLED"
            )
            reason = f"Không hoàn thành trực nhật phòng Lab ngày {date_str}"

        if not penalized_user_ids:
            duty.status = DutyStatus.CANCELLED
            self.duty_repo.save(duty)
            logger.info(cancel_msg)
            return 0

        occurrence_date = self._resolve_occurrence_date(duty, meeting)
        logger.warning(
            f"Tạo vi phạm cho {len(penalized_user_ids)} học viên vì không trực nhật ca {duty.id}"
        )
        await self.create_violation_use_case.execute(
            user_ids=penalized_user_ids,
            reason=reason,
            date=occurrence_date,
            is_system=True,
        )

        duty.status = DutyStatus.VIOLATED
        self.duty_repo.save(duty)

        await self.event_bus.publish(
            cast(
                DomainEvent,
                DutyViolated(
                    duty_id=duty.id,
                    team_id=duty.team_id,
                    duty_date=str(duty.duty_date),
                    penalized_user_ids=penalized_user_ids,
                ),
            )
        )
        return len(penalized_user_ids)
