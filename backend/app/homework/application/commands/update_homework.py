"""UpdateHomeworkCommandHandler — updates metadata, selective exercises, and dual deadlines."""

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
from app.shared.domain.datetime_types import ensure_utc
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
        effective_coding, effective_game, extracted_slug = (
            self._resolve_requirements_and_slug(existing, data)
        )
        await self._validate_requirements(
            extracted_slug, effective_coding, effective_game
        )

        old_common_deadline = ensure_utc(existing.deadline)
        new_common_deadline = (
            ensure_utc(data.deadline)
            if data.deadline is not None
            else old_common_deadline
        )
        effective_selection_mode = self._resolve_selection_mode(existing, data)
        selected_entities = await self._resolve_updated_exercises(
            homework_id=homework_id,
            existing=existing,
            data=data,
            effective_coding=effective_coding,
            extracted_slug=extracted_slug,
            effective_selection_mode=effective_selection_mode,
        )

        now = datetime.now(UTC)
        updated = existing.model_copy(
            update={
                "title": data.title if data.title is not None else existing.title,
                "link": data.link if data.link is not None else existing.link,
                "slug": extracted_slug,
                "deadline": new_common_deadline,
                "selection_mode": effective_selection_mode,
                "requires_coding": effective_coding,
                "requires_game": effective_game,
                "last_synced_at": now,
                "updated_at": now,
            }
        )
        async with self._uow:
            saved = await self._homework_repo.save(updated)
            assert saved.id is not None
            await self._update_assignees_and_exercises(
                saved.id,
                data,
                old_common_deadline,
                new_common_deadline,
                effective_coding,
                selected_entities,
            )
            await self._uow.commit()

        return HomeworkResponse.from_domain(saved, deadline=new_common_deadline)

    @staticmethod
    def _resolve_requirements_and_slug(
        existing: Homework, data: HomeworkUpdate
    ) -> tuple[bool, bool, str]:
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
        return effective_coding, effective_game, extracted_slug

    @staticmethod
    def _resolve_selection_mode(existing: Homework, data: HomeworkUpdate) -> str:
        if data.selection_mode is not None:
            return data.selection_mode
        if data.selected_exercise_ids is not None:
            return "SELECTED"
        return existing.selection_mode

    async def _resolve_updated_exercises(
        self,
        *,
        homework_id: int,
        existing: Homework,
        data: HomeworkUpdate,
        effective_coding: bool,
        extracted_slug: str,
        effective_selection_mode: str,
    ) -> list[HomeworkExercise] | None:
        if not effective_coding:
            return None
        if data.selected_exercise_ids is not None:
            return await self._build_selected_exercises(
                homework_id, extracted_slug, data.selected_exercise_ids
            )
        if extracted_slug != existing.slug or effective_selection_mode == "ALL":
            return await self._fetch_all_exercises_safe(homework_id, extracted_slug)
        return None

    async def _update_assignees_and_exercises(
        self,
        homework_id: int,
        data: HomeworkUpdate,
        old_common_deadline: datetime,
        new_common_deadline: datetime,
        effective_coding: bool,
        selected_entities: list[HomeworkExercise] | None,
    ) -> None:
        if data.assignee_ids is not None:
            await self._assignee_repo.sync_assignees(
                homework_id,
                data.assignee_ids,
                default_deadline=data.deadline,
                force_override=data.force_override_deadlines,
                previous_common_deadline=old_common_deadline,
            )
        elif data.deadline is not None:
            current_uids = await self._assignee_repo.get_assigned_user_ids(
                homework_id
            )
            if current_uids:
                await self._assignee_repo.assign_users(
                    homework_id,
                    current_uids,
                    deadline=new_common_deadline,
                    force_override=data.force_override_deadlines,
                    previous_common_deadline=old_common_deadline,
                )
        if effective_coding:
            if selected_entities is not None:
                await self._exercise_repo.sync_exercises(
                    homework_id, selected_entities
                )
        else:
            await self._exercise_repo.sync_exercises(homework_id, [])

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

    async def _build_selected_exercises(
        self,
        homework_id: int,
        slug: str,
        selected_exercise_ids: list[str],
    ) -> list[HomeworkExercise]:
        unique_ids = list(
            dict.fromkeys(
                str(eid).strip() for eid in selected_exercise_ids if str(eid).strip()
            )
        )
        if not unique_ids:
            raise ValidationDomainError(
                "Vui lòng chọn ít nhất một bài tập con Coding khi bật yêu cầu Coding."
            )
        try:
            quiz_exercises = await self._quiz_api.get_lesson_exercises(slug)
        except Exception as exc:
            raise ValidationDomainError(
                f"Không thể tải danh mục bài tập con từ Quiz cho '{slug}': {exc}"
            ) from exc

        by_id = {
            str(ex["id"]): ex
            for ex in (quiz_exercises or [])
            if isinstance(ex, dict) and ex.get("id")
        }
        invalid_ids = [eid for eid in unique_ids if eid not in by_id]
        if invalid_ids:
            raise ValidationDomainError(
                f"Các bài tập con không tồn tại trên Quiz: {', '.join(invalid_ids)}"
            )
        return [
            HomeworkExercise(
                homework_id=homework_id,
                exercise_id=eid,
                title=str(by_id[eid].get("title") or f"Bài tập {idx + 1}"),
                order_index=int(by_id[eid].get("order_index") or (idx + 1)),
                is_active=True,
            )
            for idx, eid in enumerate(unique_ids)
        ]

    async def _fetch_all_exercises_safe(
        self, homework_id: int, slug: str
    ) -> list[HomeworkExercise] | None:
        try:
            quiz_exercises = await self._quiz_api.get_lesson_exercises(slug)
            if quiz_exercises is None:
                return None
            return [
                HomeworkExercise(
                    homework_id=homework_id,
                    exercise_id=str(ex["id"]),
                    title=str(ex.get("title") or f"Bài tập {idx + 1}"),
                    order_index=int(ex.get("order_index") or (idx + 1)),
                    is_active=True,
                )
                for idx, ex in enumerate(quiz_exercises)
                if isinstance(ex, dict) and ex.get("id")
            ]
        except Exception as exc:
            logger.warning(
                f"[UpdateHomework] Không thể đồng bộ danh mục bài tập con cho slug='{slug}': {exc}"
            )
            return None


__all__ = ["UpdateHomeworkCommandHandler"]
