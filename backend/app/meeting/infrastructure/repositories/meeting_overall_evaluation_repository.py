"""Async repository for ``MeetingOverallEvaluation`` (T004)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.meeting.application.ports import MeetingOverallEvaluationRepositoryPort
from app.meeting.domain.evaluation import MeetingOverallEvaluation
from app.meeting.infrastructure.model import MeetingOverallEvaluationModel


class AsyncMeetingOverallEvaluationRepository(MeetingOverallEvaluationRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(
        self, evaluation: MeetingOverallEvaluation
    ) -> MeetingOverallEvaluation:
        model = (
            await self._session.scalars(
                select(MeetingOverallEvaluationModel).where(
                    MeetingOverallEvaluationModel.meeting_id == evaluation.meeting_id
                )
            )
        ).first()

        if model is None:
            model = MeetingOverallEvaluationModel.from_entity(evaluation)
            self._session.add(model)
        else:
            model.trainer_id = evaluation.trainer_id
            model.scores = [score.model_dump() for score in evaluation.scores]
            model.average_score = evaluation.average_score
            model.general_feedback = evaluation.general_feedback

        await self._session.flush()
        return model.to_entity()

    async def get_by_meeting_id(
        self, meeting_id: int
    ) -> MeetingOverallEvaluation | None:
        model = (
            await self._session.scalars(
                select(MeetingOverallEvaluationModel).where(
                    MeetingOverallEvaluationModel.meeting_id == meeting_id
                )
            )
        ).first()
        return model.to_entity() if model is not None else None

    async def exists_for_meeting(self, meeting_id: int) -> bool:
        stmt = select(func.count(MeetingOverallEvaluationModel.id)).where(
            MeetingOverallEvaluationModel.meeting_id == meeting_id
        )
        return int((await self._session.scalar(stmt)) or 0) > 0


__all__ = ["AsyncMeetingOverallEvaluationRepository"]
