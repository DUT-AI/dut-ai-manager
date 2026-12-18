"""GetUnsubmittedHomeworkReportQueryHandler — per active user unsubmitted count."""

from __future__ import annotations

from datetime import UTC, datetime

from app.homework.application.dtos import HomeworkReportResponse
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.value_objects import CompletionStatus
from app.shared.domain.value_objects import UserRef
from app.user.contracts import UserQueryPort


class GetUnsubmittedHomeworkReportQueryHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._homework_repo = homework_repo
        self._submission_repo = submission_repo
        self._assignee_repo = assignee_repo
        self._exercise_repo = exercise_repo
        self._user_query = user_query

    async def execute(self) -> list[HomeworkReportResponse]:
        active_user_ids = await self._user_query.list_active_user_ids()
        if not active_user_ids:
            return []
        users = await self._user_query.get_summaries_by_ids(active_user_ids)
        now = datetime.now(UTC)
        all_homeworks = await self._homework_repo.get_all()
        all_submissions = await self._submission_repo.get_all_submissions()
        all_hw_ids = [hw.id for hw in all_homeworks if hw.id is not None]
        exercises_by_hw = await self._exercise_repo.get_active_by_homework_ids(
            all_hw_ids
        )
        subs_map: dict[tuple[int, int], list] = {}
        for sub in all_submissions:
            subs_map.setdefault((sub.homework_id, sub.user_id), []).append(sub)
        reports: list[HomeworkReportResponse] = []
        for uid in active_user_ids:
            user = users.get(uid)
            if user is None:
                continue
            unsubmitted_count = 0
            assigned_hw_ids = await self._assignee_repo.get_assigned_homework_ids(
                uid
            )
            assigned_set = set(assigned_hw_ids)
            user_deadlines = (
                await self._assignee_repo.get_user_deadlines_for_homeworks(
                    assigned_hw_ids, uid
                )
                if assigned_hw_ids
                else {}
            )
            for hw in all_homeworks:
                if hw.id is None or hw.id not in assigned_set:
                    continue
                evaluation = hw.evaluate_submissions(
                    subs_map.get((hw.id, uid), []),
                    required_exercises=exercises_by_hw.get(hw.id, []),
                    deadline=user_deadlines.get(hw.id),
                    reference_time=now,
                )
                if evaluation.completion_status != CompletionStatus.COMPLETED:
                    unsubmitted_count += 1
            reports.append(
                HomeworkReportResponse(
                    user_id=uid,
                    owner=UserRef(
                        id=user.id,
                        name=user.name,
                        email=user.email,
                        avatar_url=user.avatar_url,
                    ),
                    unsubmitted_count=unsubmitted_count,
                )
            )
        reports.sort(key=lambda r: r.unsubmitted_count, reverse=True)
        return reports


__all__ = ["GetUnsubmittedHomeworkReportQueryHandler"]
