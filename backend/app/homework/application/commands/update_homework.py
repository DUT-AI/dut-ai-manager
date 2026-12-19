"""UpdateHomeworkCommandHandler — updates metadata, assignees and quiz catalog."""

from __future__ import annotations

from datetime import UTC, datetime

from loguru import logger

from app.homework.application.dtos import HomeworkResponse, HomeworkUpdate
from app.homework.domain.exercise import HomeworkExercise
from app.homework.domain.homework import Homework
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class UpdateHomeworkCommandHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        quiz_api: QuizApiClient,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._homework_repo = homework_repo
        self._assignee_repo = assignee_repo
        self._exercise_repo = exercise_repo
        self._quiz_api = quiz_api
        self._uow = uow

    async def execute(
        self, homework_id: int, data: HomeworkUpdate
    ) -> HomeworkResponse:
        existing = await self._homework_repo.get_by_id(homework_id)
        if existing is None:
            raise EntityNotFoundError(
                "Homework not found", details={"homework_id": homework_id}
            )
        effective_coding = (
            data.requires_coding
            if data.requires_coding is not None
            else existing.requires_coding
        )
        effective_game = (
            data.requires_game
            if data.requires_game is not None
            else existing.requires_game
        )
        if not effective_coding and not effective_game:
            raise ValidationDomainError(
                "Vui lòng chọn ít nhất một yêu cầu cho bài tập: "
                "'Làm bài tập coding' hoặc 'Làm game'."
            )
        effective_link = data.link if data.link is not None else existing.link
        effective_slug = data.slug if data.slug is not None else existing.slug
        extracted_slug = Homework.extract_slug(effective_link, effective_slug)
        if not extracted_slug:
            raise ValidationDomainError(
                "Bài tập bắt buộc phải có slug (hoặc đường dẫn Quiz URL hợp lệ "
                "chứa slug) để theo dõi nộp bài trên Quiz API."
            )
        await self._validate_requirements(
            extracted_slug, effective_coding, effective_game
        )
        now = datetime.now(UTC)
        updated = existing.model_copy(
            update={
                "title": data.title if data.title is not None else existing.title,
                "link": data.link if data.link is not None else existing.link,
                "slug": extracted_slug,
                "requires_coding": effective_coding,
                "requires_game": effective_game,
                "last_synced_at": now,
                "updated_at": now,
            }
        )
        async with self._uow:
            saved = await self._homework_repo.save(updated)
            assert saved.id is not None
            if data.assignee_ids is not None:
                await self._assignee_repo.sync_assignees(
                    saved.id,
                    data.assignee_ids,
                    default_deadline=data.deadline,
                    force_override=data.force_override_deadlines,
                )
            elif data.deadline is not None:
                current_uids = await self._assignee_repo.get_assigned_user_ids(
                    saved.id
                )
                if current_uids:
                    await self._assignee_repo.assign_users(
                        saved.id,
                        current_uids,
                        deadline=data.deadline,
                        force_override=data.force_override_deadlines,
                    )
            if effective_coding:
                await self._sync_official_exercises(saved.id, extracted_slug)
            else:
                await self._exercise_repo.sync_exercises(saved.id, [])
            await self._uow.commit()
        effective_deadline = data.deadline
        if effective_deadline is None:
            min_map = await self._assignee_repo.get_min_deadlines_by_homework_ids(
                [saved.id]
            )
            effective_deadline = min_map.get(saved.id)
        return HomeworkResponse.from_domain(saved, deadline=effective_deadline)

    async def _validate_requirements(
        self, extracted_slug: str, effective_coding: bool, effective_game: bool
    ) -> None:
        metadata = await self._quiz_api.get_lesson_metadata(extracted_slug)
        if metadata is None:
            raise ValidationDomainError(
                f"Bài học '{extracted_slug}' không tồn tại trên hệ thống Quiz. "
                "Vui lòng kiểm tra lại slug hoặc đường dẫn."
            )
        missing: list[str] = []
        if effective_coding and not metadata.get("has_coding", False):
            missing.append("bài tập coding")
        if effective_game and not metadata.get("has_game", False):
            missing.append("câu hỏi game")
        if missing:
            missing_str = " và ".join(missing)
            lesson_name = metadata.get("name") or extracted_slug
            raise ValidationDomainError(
                f"Bài học '{lesson_name}' chưa có {missing_str} trên hệ thống Quiz. "
                "Vui lòng bổ sung trên Quiz trước khi giao bài."
            )

    async def _sync_official_exercises(self, homework_id: int, slug: str) -> None:
        try:
            quiz_exercises = await self._quiz_api.get_lesson_exercises(slug)
            if quiz_exercises is not None:
                entities = [
                    HomeworkExercise(
                        homework_id=homework_id,
                        exercise_id=str(ex["id"]),
                        title=str(ex.get("title") or f"Bài tập {idx + 1}"),
                        order_index=idx + 1,
                        is_active=True,
                    )
                    for idx, ex in enumerate(quiz_exercises)
                    if isinstance(ex, dict) and ex.get("id")
                ]
                await self._exercise_repo.sync_exercises(homework_id, entities)
        except Exception as exc:
            logger.warning(
                f"[UpdateHomework] Không thể đồng bộ danh mục bài tập con cho slug='{slug}': {exc}"
            )


__all__ = ["UpdateHomeworkCommandHandler"]
