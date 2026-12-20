"""CreateHomeworkCommandHandler — fail-fast selective exercise validation and SSOT aggregate creation."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.homework.application.dtos import HomeworkCreate, HomeworkResponse
from app.homework.domain.exercise import HomeworkExercise
from app.homework.domain.homework import Homework
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.shared.domain.datetime_types import ensure_utc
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
        extracted_slug = self._validate_basic_input(data)
        await self._validate_quiz_metadata(
            extracted_slug, data.requires_coding, data.requires_game
        )

        selected_raw_exercises: list[dict[str, Any]] = []
        effective_selection_mode = data.selection_mode
        if data.requires_coding:
            selected_raw_exercises, effective_selection_mode = (
                await self._resolve_coding_exercises_fail_fast(
                    extracted_slug,
                    data.selection_mode,
                    data.selected_exercise_ids,
                )
            )

        now = datetime.now(UTC)
        common_deadline = ensure_utc(data.deadline)
        homework = Homework(
            title=data.title,
            link=data.link,
            slug=extracted_slug,
            deadline=common_deadline,
            selection_mode=effective_selection_mode,
            requires_coding=data.requires_coding,
            requires_game=data.requires_game,
            last_synced_at=now,
        )
        async with self._uow:
            saved = await self._homework_repo.save(homework)
            assert saved.id is not None
            await self._persist_assignments_and_exercises(
                saved,
                data.assignee_ids,
                common_deadline,
                data.requires_coding,
                selected_raw_exercises,
            )
            self._uow.track(saved, aggregate_type="homework")
            await self._uow.commit()
        return HomeworkResponse.from_domain(saved, deadline=common_deadline)

    @staticmethod
    def _validate_basic_input(data: HomeworkCreate) -> str:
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
        return extracted_slug

    async def _validate_quiz_metadata(
        self, slug: str, requires_coding: bool, requires_game: bool
    ) -> None:
        try:
            metadata = await self._quiz_api.get_lesson_metadata(slug)
        except Exception as exc:
            raise ValidationDomainError(
                f"Không thể kết nối tới Quiz để kiểm tra bài học '{slug}': {exc}"
            ) from exc

        if metadata is None:
            raise ValidationDomainError(
                f"Bài học '{slug}' không tồn tại trên hệ thống Quiz. "
                "Vui lòng kiểm tra lại slug hoặc đường dẫn."
            )
        missing: list[str] = []
        if requires_coding and not metadata.get("has_coding", False):
            missing.append("bài tập coding")
        if requires_game and not metadata.get("has_game", False):
            missing.append("câu hỏi game")
        if missing:
            missing_str = " và ".join(missing)
            lesson_name = metadata.get("name") or slug
            raise ValidationDomainError(
                f"Bài học '{lesson_name}' chưa có {missing_str} trên hệ thống Quiz. "
                "Vui lòng bổ sung trên Quiz trước khi giao bài."
            )

    async def _persist_assignments_and_exercises(
        self,
        saved: Homework,
        assignee_ids: list[int],
        common_deadline: datetime,
        requires_coding: bool,
        selected_raw_exercises: list[dict[str, Any]],
    ) -> None:
        assert saved.id is not None
        if assignee_ids:
            saved.assign_users(
                assignee_ids, deadline=common_deadline, emit_event=True
            )
            await self._assignee_repo.assign_users(
                saved.id, assignee_ids, deadline=common_deadline
            )
        if requires_coding and selected_raw_exercises:
            entities = [
                HomeworkExercise(
                    homework_id=saved.id,
                    exercise_id=str(ex["id"]),
                    title=str(ex.get("title") or f"Bài tập {idx + 1}"),
                    order_index=int(ex.get("order_index") or (idx + 1)),
                    is_active=True,
                )
                for idx, ex in enumerate(selected_raw_exercises)
            ]
            await self._exercise_repo.sync_exercises(saved.id, entities)

    async def _resolve_coding_exercises_fail_fast(
        self,
        slug: str,
        requested_mode: str,
        selected_exercise_ids: list[str] | None,
    ) -> tuple[list[dict[str, Any]], str]:
        try:
            quiz_exercises = await self._quiz_api.get_lesson_exercises(slug)
        except Exception as exc:
            raise ValidationDomainError(
                f"Không thể tải danh mục bài tập con từ Quiz cho '{slug}': {exc}"
            ) from exc

        valid_exercises = [
            ex
            for ex in (quiz_exercises or [])
            if isinstance(ex, dict) and ex.get("id")
        ]
        if not valid_exercises:
            raise ValidationDomainError(
                f"Bài học '{slug}' không có bài tập con Coding nào trên Quiz. "
                "Không thể tạo bài tập rỗng danh mục bài con."
            )

        by_id = {str(ex["id"]): ex for ex in valid_exercises}

        if selected_exercise_ids is not None:
            unique_ids = list(
                dict.fromkeys(
                    str(eid).strip()
                    for eid in selected_exercise_ids
                    if str(eid).strip()
                )
            )
            if not unique_ids:
                raise ValidationDomainError(
                    "Vui lòng chọn ít nhất một bài tập con Coding khi bật yêu cầu Coding."
                )
            invalid_ids = [eid for eid in unique_ids if eid not in by_id]
            if invalid_ids:
                raise ValidationDomainError(
                    f"Các bài tập con không tồn tại trên Quiz: {', '.join(invalid_ids)}"
                )
            return [by_id[eid] for eid in unique_ids], "SELECTED"

        return valid_exercises, "ALL" if requested_mode != "ALL" else "ALL"


__all__ = ["CreateHomeworkCommandHandler"]
