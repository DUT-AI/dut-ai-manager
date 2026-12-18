"""CheckOverdueDutiesCommandHandler — emits DutyOverdueDetectedEvent."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from loguru import logger

from app.duty.application.ports import DutyRepositoryPort
from app.duty.domain.constants import DUTY_VIOLATION_CHECK_DELAY_DAYS
from app.duty.domain.entity import CleaningDuty, DutyStatus
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort


class CheckOverdueDutiesCommandHandler:
    def __init__(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> None:
        self._duty_repo = duty_repo
        self._uow = uow
        self._team_query = team_query
        self._meeting_query = meeting_query

    async def execute(self, target_date: date | None = None) -> int:
        if target_date is None:
            today_vn = datetime.now(UTC).astimezone(
                ZoneInfo("Asia/Ho_Chi_Minh")
            ).date()
            target_date = today_vn - timedelta(
                days=DUTY_VIOLATION_CHECK_DELAY_DAYS
            )
        pending = await self._duty_repo.list_pending_overdue(
            target_date, time(22, 0)
        )
        if not pending:
            logger.info(
                f"Không có ca trực nhật nào quá hạn trong ngày {target_date}"
            )
            return 0
        date_str = target_date.strftime("%d/%m/%Y")
        total = 0
        async with self._uow:
            for duty in pending:
                total += await self._process(duty, date_str)
            await self._uow.commit()
        return total

    async def _resolve_team_member_ids(self, duty: CleaningDuty) -> list[int]:
        member_ids: list[int] = []
        for team_id in duty.team_ids:
            team = await self._team_query.get_team(team_id)
            if team is None:
                continue
            for uid in team.member_ids:
                if uid not in member_ids:
                    member_ids.append(uid)
        return member_ids

    @staticmethod
    def _resolve_assigned_user_ids(duty: CleaningDuty) -> list[int]:
        if duty.checklist:
            ids = [
                item.assignee_id
                for item in duty.checklist
                if item.assignee_id is not None
                and not item.checked
                and not item.completed
                and item.status != "APPROVED"
            ]
            if ids:
                return list(dict.fromkeys(ids))
        return list(dict.fromkeys(duty.responsible_ids))

    async def _process(self, duty: CleaningDuty, date_str: str) -> int:
        if duty.id is None:
            return 0
        if duty.status not in (DutyStatus.PENDING, DutyStatus.REJECTED):
            return 0
        assigned = self._resolve_assigned_user_ids(duty)
        penalized = assigned or await self._resolve_team_member_ids(duty)
        if not penalized:
            duty.status = DutyStatus.CANCELLED
            await self._duty_repo.update(duty)
            return 0
        occurred_at = datetime.combine(
            duty.duty_date, time(23, 59, 59)
        ).replace(tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")).astimezone(UTC)
        if duty.meeting_id is not None:
            meeting = await self._meeting_query.get_meeting_summary(
                duty.meeting_id
            )
            if meeting is not None and meeting.end_time is not None:
                occurred_at = ensure_utc(meeting.end_time)
        reason = f"Không hoàn thành trực nhật phòng Lab ngày {date_str}"
        duty.mark_overdue(occurred_at, reason, user_ids=penalized)
        await self._duty_repo.update(duty)
        self._uow.track(duty, aggregate_type="duty")
        return len(penalized)


__all__ = ["CheckOverdueDutiesCommandHandler"]
