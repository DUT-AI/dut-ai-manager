"""Meeting evaluation scanner using ``MeetingQueryPort`` and ``UserQueryPort``."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.core.principal import AuthPrincipal, PrincipalType
from app.meeting.contracts import MeetingQueryPort
from app.reminder.application.scanners.base_scanner import (
    BaseTaskScanner,
    ScannedCandidateTask,
    calculate_matching_stages,
)
from app.reminder.domain.entity import TaskType
from app.shared.domain.datetime_types import ensure_utc
from app.user.contracts import UserQueryPort


def _system_principal() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=None,
        actor_type=PrincipalType.API_KEY,
        name="Reminder Scanner",
        role_names=["admin"],
    )


class MeetingEvaluationTaskScanner(BaseTaskScanner):
    def __init__(
        self,
        meeting_query: MeetingQueryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_query = meeting_query
        self._user_query = user_query
        self._principal = _system_principal()

    async def scan_pending_tasks(
        self, now: datetime
    ) -> list[ScannedCandidateTask]:
        candidates: list[ScannedCandidateTask] = []
        now_utc = ensure_utc(now)
        meetings = await self._meeting_query.list_upcoming_for_actor(
            self._principal, now_utc - timedelta(days=3)
        )
        active_user_ids = await self._user_query.list_active_user_ids()
        for meeting in meetings:
            end_time = ensure_utc(meeting.end_time)
            if end_time > now_utc:
                continue
            deadline = end_time + timedelta(hours=24)
            if deadline < now_utc:
                continue
            stages = calculate_matching_stages(deadline, now_utc)
            if not stages:
                continue
            for user_id in active_user_ids:
                enrollment = await self._meeting_query.get_participant_enrollment(
                    meeting.id, user_id
                )
                if enrollment is None:
                    continue
                if enrollment.role not in ("TRAINEE", "TRAINER"):
                    continue
                if enrollment.attendance_status not in (
                    "CHECKED_IN",
                    "CHECKED_OUT",
                ):
                    continue
                candidates.append(
                    ScannedCandidateTask(
                        task_type=TaskType.MEETING_EVALUATION,
                        task_id=meeting.id,
                        task_title=f"Đánh giá buổi học: {meeting.title}",
                        user_id=user_id,
                        deadline=deadline,
                        action_url=(
                            f"/dashboard/meetings/{meeting.id}/evaluate"
                        ),
                        stages=stages,
                    )
                )
        return candidates


__all__ = ["MeetingEvaluationTaskScanner"]
