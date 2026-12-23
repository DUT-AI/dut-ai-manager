"""GetUserHomeworksQueryHandler — student list, stats, filter, search, pagination."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from app.homework.application.dtos import (
    HomeworkResponse,
    MyHomeworksPageResponse,
    MyHomeworksStats,
)
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.value_objects import CompletionStatus, TimelinessStatus

HomeworkFilterStatus = Literal["all", "uncompleted", "completed", "overdue"]


class GetUserHomeworksQueryHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
    ) -> None:
        self._homework_repo = homework_repo
        self._submission_repo = submission_repo
        self._assignee_repo = assignee_repo
        self._exercise_repo = exercise_repo

    async def execute(
        self,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: HomeworkFilterStatus = "all",
        search: str | None = None,
    ) -> tuple[MyHomeworksPageResponse, int]:
        all_assigned = await self._homework_repo.get_all_assigned_to_user(
            user_id=user_id, deleted=False
        )
        if not all_assigned:
            return MyHomeworksPageResponse(items=[], stats=MyHomeworksStats()), 0
        now = datetime.now(UTC)
        all_hw_ids = [hw.id for hw in all_assigned if hw.id is not None]
        user_submissions = (
            await self._submission_repo.get_user_submissions_for_homeworks(
                all_hw_ids, user_id
            )
        )
        user_deadlines = (
            await self._assignee_repo.get_user_deadlines_for_homeworks(
                all_hw_ids, user_id
            )
        )
        exercises_by_hw = await self._exercise_repo.get_active_by_homework_ids(
            all_hw_ids
        )
        submissions_by_hw: dict[int, list] = {}
        for sub in user_submissions:
            submissions_by_hw.setdefault(sub.homework_id, []).append(sub)
        evaluated_responses = [
            HomeworkResponse.from_evaluation(
                hw,
                hw.evaluate_submissions(
                    submissions_by_hw.get(hw.id, []),
                    required_exercises=exercises_by_hw.get(hw.id, []),
                    deadline=user_deadlines.get(hw.id),
                    reference_time=now,
                ),
                deadline=user_deadlines.get(hw.id),
            )
            for hw in all_assigned
            if hw.id is not None
        ]
        stats = self._compute_stats(evaluated_responses)
        filtered = self._filter_responses(evaluated_responses, status, search)
        total_filtered = len(filtered)
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        offset = (safe_page - 1) * safe_size
        return (
            MyHomeworksPageResponse(
                items=filtered[offset : offset + safe_size], stats=stats
            ),
            total_filtered,
        )

    @staticmethod
    def _compute_stats(responses: list[HomeworkResponse]) -> MyHomeworksStats:
        completed = [
            r for r in responses if r.completion_status == CompletionStatus.COMPLETED
        ]
        uncompleted = [
            r for r in responses if r.completion_status != CompletionStatus.COMPLETED
        ]
        return MyHomeworksStats(
            total=len(responses),
            completed=len(completed),
            completed_on_time=sum(
                1 for r in completed if r.timeliness_status != TimelinessStatus.LATE
            ),
            completed_late=sum(
                1 for r in completed if r.timeliness_status == TimelinessStatus.LATE
            ),
            uncompleted=len(uncompleted),
            overdue=sum(
                1
                for r in uncompleted
                if r.timeliness_status == TimelinessStatus.OVERDUE
            ),
        )

    @staticmethod
    def _matches_status(resp: HomeworkResponse, status: HomeworkFilterStatus) -> bool:
        if status == "uncompleted":
            return resp.completion_status != CompletionStatus.COMPLETED
        if status == "completed":
            return resp.completion_status == CompletionStatus.COMPLETED
        if status == "overdue":
            return resp.timeliness_status == TimelinessStatus.OVERDUE
        return True

    @classmethod
    def _filter_responses(
        cls,
        responses: list[HomeworkResponse],
        status: HomeworkFilterStatus,
        search: str | None,
    ) -> list[HomeworkResponse]:
        term = search.strip().lower() if search and search.strip() else None
        return [
            resp
            for resp in responses
            if (not term or term in resp.title.lower())
            and cls._matches_status(resp, status)
        ]


__all__ = ["GetUserHomeworksQueryHandler", "HomeworkFilterStatus"]
