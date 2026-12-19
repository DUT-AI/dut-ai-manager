"""Duty scanner using only ``DutyQueryPort``."""

from __future__ import annotations

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from app.core.principal import AuthPrincipal, PrincipalType
from app.duty.contracts import DutyQueryPort
from app.reminder.application.scanners.base_scanner import (
    BaseTaskScanner,
    ScannedCandidateTask,
    calculate_matching_stages,
)
from app.reminder.domain.entity import TaskType
from app.shared.domain.datetime_types import ensure_utc

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _system_principal() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=None,
        actor_type=PrincipalType.API_KEY,
        name="Reminder Scanner",
        role_names=["admin"],
    )


class DutyTaskScanner(BaseTaskScanner):
    def __init__(self, duty_query: DutyQueryPort) -> None:
        self._duty_query = duty_query
        self._principal = _system_principal()

    async def scan_pending_tasks(
        self, now: datetime
    ) -> list[ScannedCandidateTask]:
        candidates: list[ScannedCandidateTask] = []
        now_utc = ensure_utc(now)
        today_vn = now_utc.astimezone(_VN_TZ).date()
        duties = await self._duty_query.list_duties_for_actor(self._principal)
        for duty in duties:
            if duty.status not in ("PENDING", "REJECTED"):
                continue
            duty_date = ensure_utc(duty.duty_date).astimezone(_VN_TZ).date()
            if duty_date != today_vn:
                continue
            deadline = datetime.combine(
                today_vn, time(22, 0), tzinfo=_VN_TZ
            ).astimezone(UTC)
            stages = calculate_matching_stages(deadline, now_utc)
            if not stages:
                continue
            title = (
                f"Trực nhật vệ sinh ngày {today_vn.strftime('%d/%m/%Y')}"
            )
            for user_id in duty.responsible_user_ids:
                candidates.append(
                    ScannedCandidateTask(
                        task_type=TaskType.DUTY,
                        task_id=duty.id,
                        task_title=title,
                        user_id=user_id,
                        deadline=deadline,
                        action_url="/dashboard/duties",
                        stages=stages,
                    )
                )
        return candidates


__all__ = ["DutyTaskScanner"]
