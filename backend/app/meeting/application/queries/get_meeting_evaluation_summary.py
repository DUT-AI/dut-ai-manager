"""GetMeetingEvaluationSummaryQueryHandler — aggregated evaluation report."""

from __future__ import annotations

from app.meeting.application.ports import (
    MeetingEvaluationRepositoryPort,
    MeetingOverallEvaluationRepositoryPort,
    MeetingRepositoryPort,
)
from app.meeting.application.support import load_users
from app.meeting.domain.value_objects import (
    EvaluationGroupSummary,
    EvaluationType,
)
from app.meeting.schemas import (
    CriteriaAverageScoreDto,
    EvaluationResponse,
    MeetingEvaluationSummaryResponse,
    MeetingOverallEvaluationResponse,
)
from app.shared.domain.exceptions import EntityNotFoundError
from app.user.contracts import UserQueryPort


class GetMeetingEvaluationSummaryQueryHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        overall_eval_repo: MeetingOverallEvaluationRepositoryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._evaluation_repo = evaluation_repo
        self._overall_eval_repo = overall_eval_repo
        self._user_query = user_query

    async def execute(
        self, meeting_id: int, current_user_id: int | None = None
    ) -> MeetingEvaluationSummaryResponse:
        meeting = await self._meeting_repo.get_by_id(meeting_id)
        if meeting is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
            )

        all_evaluations = await self._evaluation_repo.get_by_meeting(meeting_id)
        trainer_summary = EvaluationGroupSummary.from_evaluations(
            EvaluationType.TRAINER_TO_TRAINEE, all_evaluations
        )
        trainee_summary = EvaluationGroupSummary.from_evaluations(
            EvaluationType.TRAINEE_TO_TRAINER, all_evaluations
        )

        total_count = len(all_evaluations)
        overall_avg = (
            round(
                sum(e.average_score for e in all_evaluations) / total_count, 2
            )
            if total_count > 0
            else 0.0
        )

        all_criteria_breakdown = [
            CriteriaAverageScoreDto.from_summary(cb)
            for cb in (
                trainer_summary.criteria_breakdown
                + trainee_summary.criteria_breakdown
            )
        ]

        user_ids: set[int] = set()
        for evaluation in all_evaluations:
            if not evaluation.is_anonymous:
                user_ids.add(evaluation.reviewer_id)
            user_ids.add(evaluation.target_user_id)
        overall_entity = await self._overall_eval_repo.get_by_meeting_id(meeting_id)
        if overall_entity is not None:
            user_ids.add(overall_entity.trainer_id)
        users = await load_users(self._user_query, user_ids)

        # Strict anonymity: in the summary report, NEVER expose reviewer_id or
        # reviewer profile for anonymous evaluations — not even to Admins.
        evaluation_responses = [
            EvaluationResponse.from_domain(
                e, current_user_id=None, users=users
            )
            for e in all_evaluations
        ]

        my_eval_entity = next(
            (
                e
                for e in all_evaluations
                if e.evaluation_type == EvaluationType.TRAINEE_TO_TRAINER
                and e.reviewer_id == current_user_id
            ),
            None,
        )
        my_eval_dto = (
            EvaluationResponse.from_domain(
                my_eval_entity, current_user_id=current_user_id, users=users
            )
            if my_eval_entity is not None
            else None
        )

        overall_eval_dto = (
            MeetingOverallEvaluationResponse.from_domain(overall_entity, users)
            if overall_entity is not None
            else None
        )

        return MeetingEvaluationSummaryResponse(
            meeting_id=meeting_id,
            total_evaluations=total_count,
            overall_average_score=overall_avg,
            criteria_breakdown=all_criteria_breakdown,
            evaluations=evaluation_responses,
            total_trainer_evaluations=trainer_summary.total_evaluations,
            total_trainee_evaluations=trainee_summary.total_evaluations,
            trainer_average_score=trainer_summary.average_score,
            trainee_average_score=trainee_summary.average_score,
            my_evaluation=my_eval_dto,
            overall_evaluation=overall_eval_dto,
        )


__all__ = ["GetMeetingEvaluationSummaryQueryHandler"]
