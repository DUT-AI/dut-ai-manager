"""Homework scanner using only ``HomeworkQueryPort`` and ``UserQueryPort``."""

from __future__ import annotations

from datetime import datetime

from app.core.principal import AuthPrincipal, PrincipalType
from app.homework.contracts import HomeworkQueryPort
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


class HomeworkTaskScanner(BaseTaskScanner):
    def __init__(
        self,
        homework_query: HomeworkQueryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._homework_query = homework_query
        self._user_query = user_query
        self._principal = _system_principal()

    async def scan_pending_tasks(
        self, now: datetime
    ) -> list[ScannedCandidateTask]:
        candidates: list[ScannedCandidateTask] = []
        now_utc = ensure_utc(now)
        active_user_ids = await self._user_query.list_active_user_ids()
        for user_id in active_user_ids:
            unsubmitted = await self._homework_query.list_unsubmitted_for_actor(
                self._principal, user_id
            )
            for compliance in unsubmitted:
                deadline = ensure_utc(compliance.deadline)
                stages = calculate_matching_stages(deadline, now_utc)
                if not stages:
                    continue
                summary = await self._homework_query.get_homework_for_user(
                    compliance.homework_id, user_id
                )
                title = (
                    summary.title
                    if summary is not None
                    else f"Bài tập #{compliance.homework_id}"
                )
                candidates.append(
                    ScannedCandidateTask(
                        task_type=TaskType.HOMEWORK,
                        task_id=compliance.homework_id,
                        task_title=title,
                        user_id=user_id,
                        deadline=deadline,
                        action_url="/dashboard/my-homeworks",
                        stages=stages,
                    )
                )
        return candidates


__all__ = ["HomeworkTaskScanner"]
