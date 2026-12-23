"""Async repository for ``MeetingEvaluation`` (T004)."""

from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.meeting.application.ports import MeetingEvaluationRepositoryPort
from app.meeting.domain.evaluation import MeetingEvaluation
from app.meeting.infrastructure.model import MeetingEvaluationModel


class AsyncMeetingEvaluationRepository(MeetingEvaluationRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, evaluation: MeetingEvaluation) -> MeetingEvaluation:
        model: MeetingEvaluationModel | None = None
        if evaluation.id is not None:
            model = await self._session.get(MeetingEvaluationModel, evaluation.id)

        if model is None:
            model = MeetingEvaluationModel.from_entity(evaluation)
            self._session.add(model)
        else:
            model.reviewer_id = evaluation.reviewer_id
            model.target_user_id = evaluation.target_user_id
            model.evaluation_type = evaluation.evaluation_type.value
            model.is_anonymous = evaluation.is_anonymous
            model.scores = [score.model_dump() for score in evaluation.scores]
            model.average_score = evaluation.average_score
            model.feedback_text = evaluation.feedback_text

        await self._session.flush()
        return model.to_entity()

    async def get_by_meeting(
        self, meeting_id: int, evaluation_type: str | None = None
    ) -> list[MeetingEvaluation]:
        stmt = select(MeetingEvaluationModel).where(
            MeetingEvaluationModel.meeting_id == meeting_id
        )
        if evaluation_type is not None:
            stmt = stmt.where(
                MeetingEvaluationModel.evaluation_type == evaluation_type
            )
        stmt = stmt.order_by(desc(MeetingEvaluationModel.created_at))
        models = (await self._session.scalars(stmt)).all()
        return [model.to_entity() for model in models]

    async def get_by_meeting_and_users(
        self, meeting_id: int, reviewer_id: int, target_user_id: int
    ) -> MeetingEvaluation | None:
        stmt = select(MeetingEvaluationModel).where(
            MeetingEvaluationModel.meeting_id == meeting_id,
            MeetingEvaluationModel.reviewer_id == reviewer_id,
            MeetingEvaluationModel.target_user_id == target_user_id,
        )
        model = (await self._session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def get_for_user_in_meeting(
        self, meeting_id: int, target_user_id: int
    ) -> list[MeetingEvaluation]:
        stmt = select(MeetingEvaluationModel).where(
            MeetingEvaluationModel.meeting_id == meeting_id,
            MeetingEvaluationModel.target_user_id == target_user_id,
        )
        models = (await self._session.scalars(stmt)).all()
        return [model.to_entity() for model in models]


__all__ = ["AsyncMeetingEvaluationRepository"]
