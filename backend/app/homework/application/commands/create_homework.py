"""CreateHomeworkCommandHandler — validates via Quiz API and creates SSOT aggregate."""

from __future__ import annotations

from datetime import UTC, datetime

from loguru import logger

from app.homework.application.dtos import HomeworkCreate, HomeworkResponse
from app.homework.domain.exercise import HomeworkExercise
from app.homework.domain.homework import Homework
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.shared.domain.exceptions import ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class CreateHomeworkCommandHandler:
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

    async def execute(self, data: HomeworkCreate) -> HomeworkResponse:
        if not data.requires_coding and not data.requires_game:
            raise ValidationDomainError(
                "Vui lòng chọn ít nhất một yêu cầu cho bài tập: "
                "'Làm bài tập coding' hoặc 'Làm game'."
            )
        extracted_slug = Homework.extract_slug(data.link, data.slug)
        if not extracted_slug:
            raise ValidationDomainError(
                "Bài tập bắt buộc phải có slug (hoặc đường dẫn Quiz URL hợp lệ "
                "chứa slug) để theo dõi nộp bài trên Quiz API."
            )
        metadata = await self._quiz_api.get_lesson_metadata(extracted_slug)
        if metadata is None:
            raise ValidationDomainError(
                f"Bài học '{extracted_slug}' không tồn tại trên hệ thống Quiz. "
                "Vui lòng kiểm tra lại slug hoặc đường dẫn."
            )
        missing: list[str] = []
        if data.requires_coding and not metadata.get("has_coding", False):
            missing.append("bài tập coding")
        if data.requires_game and not metadata.get("has_game", False):
            missing.append("câu hỏi game")
        if missing:
            missing_str = " và ".join(missing)
            lesson_name = metadata.get("name") or extracted_slug
            raise ValidationDomainError(
                f"Bài học '{lesson_name}' chưa có {missing_str} trên hệ thống Quiz. "
                "Vui lòng bổ sung trên Quiz trước khi giao bài."
            )

        now = datetime.now(UTC)
        homework = Homework(
            title=data.title,
            link=data.link,
            slug=extracted_slug,
            requires_coding=data.requires_coding,
            requires_game=data.requires_game,
            last_synced_at=now,
        )
        async with self._uow:
            saved = await self._homework_repo.save(homework)
            assert saved.id is not None
            if data.assignee_ids:
                saved.assign_users(
                    data.assignee_ids, deadline=data.deadline, emit_event=True
                )
                await self._assignee_repo.assign_users(
                    saved.id, data.assignee_ids, deadline=data.deadline
                )
            if data.requires_coding:
                await self._sync_official_exercises(saved.id, extracted_slug)
            self._uow.track(saved, aggregate_type="homework")
            await self._uow.commit()
        return HomeworkResponse.from_domain(saved, deadline=data.deadline)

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
                f"[CreateHomework] Không thể khởi tạo danh mục bài tập con cho slug='{slug}': {exc}"
            )


__all__ = ["CreateHomeworkCommandHandler"]
