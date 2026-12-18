"""Async SQL repository for append-only homework submissions."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.domain.entity import (
    HomeworkSubmission as HomeworkSubmissionEntity,
)
from app.homework.domain.entity import SubmissionType
from app.homework.domain.ports import HomeworkSubmissionRepositoryPort
from app.homework.domain.value_objects import (
    CodingSubmissionDetails,
    GameSubmissionDetails,
)
from app.homework.infrastructure.model import HomeworkSubmissionModel


class HomeworkSubmissionRepository(HomeworkSubmissionRepositoryPort):
    """Async repository for ``homework_submissions`` (append-only)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_submission(
        self, submission: HomeworkSubmissionEntity
    ) -> HomeworkSubmissionEntity:
        model = HomeworkSubmissionModel.from_entity(submission)
        self.session.add(model)
        await self.session.flush()
        submission.id = model.id
        return model.to_entity()

    async def get_submissions_by_user(
        self, homework_id: int, user_id: int
    ) -> list[HomeworkSubmissionEntity]:
        models = (
            await self.session.scalars(
                select(HomeworkSubmissionModel)
                .where(
                    HomeworkSubmissionModel.homework_id == homework_id,
                    HomeworkSubmissionModel.user_id == user_id,
                )
                .order_by(desc(HomeworkSubmissionModel.submitted_at))
            )
        ).all()
        return [m.to_entity() for m in models]

    async def get_submissions_for_user(
        self, user_id: int, homework_id: int | None = None
    ) -> list[HomeworkSubmissionEntity]:
        statement = select(HomeworkSubmissionModel).where(
            HomeworkSubmissionModel.user_id == user_id
        )
        if homework_id is not None:
            statement = statement.where(
                HomeworkSubmissionModel.homework_id == homework_id
            )
        statement = statement.order_by(desc(HomeworkSubmissionModel.submitted_at))
        models = (await self.session.scalars(statement)).all()
        return [m.to_entity() for m in models]

    async def get_user_submissions_for_homeworks(
        self, homework_ids: list[int], user_id: int
    ) -> list[HomeworkSubmissionEntity]:
        if not homework_ids:
            return []
        models = (
            await self.session.scalars(
                select(HomeworkSubmissionModel)
                .where(
                    HomeworkSubmissionModel.homework_id.in_(homework_ids),
                    HomeworkSubmissionModel.user_id == user_id,
                )
                .order_by(desc(HomeworkSubmissionModel.submitted_at))
            )
        ).all()
        return [m.to_entity() for m in models]

    async def get_all_submissions(self) -> list[HomeworkSubmissionEntity]:
        models = (await self.session.scalars(select(HomeworkSubmissionModel))).all()
        return [m.to_entity() for m in models]

    async def get_submissions_by_homework(
        self, homework_id: int
    ) -> list[HomeworkSubmissionEntity]:
        models = (
            await self.session.scalars(
                select(HomeworkSubmissionModel)
                .where(HomeworkSubmissionModel.homework_id == homework_id)
                .order_by(desc(HomeworkSubmissionModel.submitted_at))
            )
        ).all()
        return [m.to_entity() for m in models]

    async def find_submission_match(
        self,
        homework_id: int,
        user_id: int,
        submission_type: SubmissionType | str,
        exercise_id: str | None = None,
        external_submission_id: str | None = None,
        submitted_at: datetime | None = None,
    ) -> HomeworkSubmissionEntity | None:
        type_str = str(
            submission_type.value
            if hasattr(submission_type, "value")
            else submission_type
        ).upper()
        if external_submission_id:
            clean_ext_id = str(external_submission_id).strip()
            stmt = select(HomeworkSubmissionModel).where(
                HomeworkSubmissionModel.homework_id == homework_id,
                HomeworkSubmissionModel.user_id == user_id,
                func.upper(HomeworkSubmissionModel.submission_type) == type_str,
                HomeworkSubmissionModel.external_submission_id == clean_ext_id,
            )
            found = (await self.session.scalars(stmt)).first()
            return found.to_entity() if found is not None else None
        if submitted_at:
            stmt = select(HomeworkSubmissionModel).where(
                HomeworkSubmissionModel.homework_id == homework_id,
                HomeworkSubmissionModel.user_id == user_id,
                func.upper(HomeworkSubmissionModel.submission_type) == type_str,
                HomeworkSubmissionModel.submitted_at == submitted_at,
            )
            if exercise_id and type_str == "CODING":
                stmt = stmt.where(
                    HomeworkSubmissionModel.exercise_id == str(exercise_id)
                )
            found = (await self.session.scalars(stmt)).first()
            return found.to_entity() if found is not None else None
        return None

    async def update_submission(
        self,
        submission: HomeworkSubmissionEntity,
        submitted_at: datetime | None = None,
        is_passed: bool | None = None,
        exercise_id: str | None = None,
        exercise_title: str | None = None,
        score: float | None = None,
        attempt_number: int | None = None,
        details: CodingSubmissionDetails | GameSubmissionDetails | None = None,
        external_submission_id: str | None = None,
    ) -> HomeworkSubmissionEntity:
        model = await self._resolve_model(submission)
        updates = {
            "submitted_at": submitted_at,
            "is_passed": is_passed,
            "exercise_id": exercise_id,
            "external_submission_id": external_submission_id,
            "exercise_title": exercise_title,
            "score": score,
            "attempt_number": attempt_number,
        }
        for attr, val in updates.items():
            if val is not None:
                setattr(model, attr, val)
        if details is not None:
            model.details = self._merge_details(model, details)
        await self.session.flush()
        return model.to_entity()

    async def _resolve_model(
        self, submission: HomeworkSubmissionEntity
    ) -> HomeworkSubmissionModel:
        assert submission.id is not None
        model = await self.session.get(HomeworkSubmissionModel, submission.id)
        if model is None:
            from app.shared.domain.exceptions import EntityNotFoundError

            raise EntityNotFoundError(
                "Không tìm thấy lượt nộp bài",
                details={"submission_id": submission.id},
            )
        return model

    @staticmethod
    def _merge_details(
        model: HomeworkSubmissionModel,
        details: CodingSubmissionDetails | GameSubmissionDetails | dict[str, Any],
    ) -> CodingSubmissionDetails | GameSubmissionDetails:
        current_dict = (
            model.details.model_dump()
            if isinstance(model.details, BaseModel)
            else dict(model.details or {})
        )
        update_dict = (
            details.model_dump()
            if isinstance(details, BaseModel)
            else dict(details)
        )
        current_dict.update(update_dict)
        if str(model.submission_type).upper() == "GAME":
            return GameSubmissionDetails(**current_dict)
        return CodingSubmissionDetails(**current_dict)


__all__ = ["HomeworkSubmissionRepository"]
