"""SyncHomeworkFromQuizCommandHandler — safe catalog sync & SSOT is_passed evaluation."""

from __future__ import annotations

from datetime import UTC, datetime

from loguru import logger

from app.homework.application.dtos import SyncHomeworkResult
from app.homework.domain.evaluation_rules import (
    evaluate_coding_submission_passed,
    evaluate_game_submission_passed,
)
from app.homework.domain.exercise import HomeworkExercise
from app.homework.domain.homework import Homework
from app.homework.domain.ports import (
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.submission import HomeworkSubmission
from app.homework.domain.submission_type import SubmissionType
from app.homework.domain.value_objects import (
    CodingSubmissionDetails,
    GameSubmissionDetails,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.shared.domain.datetime_types import parse_datetime_to_utc
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class SyncHomeworkFromQuizCommandHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        quiz_api: QuizApiClient,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._homework_repo = homework_repo
        self._submission_repo = submission_repo
        self._exercise_repo = exercise_repo
        self._quiz_api = quiz_api
        self._uow = uow

    async def execute(
        self,
        homework_id: int,
        sync_submissions: bool = True,
        source: str = "manual_sync",
    ) -> SyncHomeworkResult:
        async with self._uow:
            homework = await self._homework_repo.get_by_id(homework_id)
            if not homework or not homework.id:
                raise EntityNotFoundError(
                    "Không tìm thấy bài tập để đồng bộ",
                    details={"homework_id": homework_id},
                )
            slug = homework.effective_slug
            if not slug:
                raise ValidationDomainError(
                    "Bài tập không có đường dẫn/slug hợp lệ để đồng bộ từ Quiz"
                )

            (
                coding_exercises_count,
                game_questions_count,
            ) = await self._refresh_quiz_metadata_and_exercises(homework, slug)

            synced_coding = updated_coding = synced_game = updated_game = 0
            if sync_submissions:
                if homework.requires_coding:
                    synced_coding, updated_coding = (
                        await self._sync_coding_submissions(
                            homework.id, slug, source=source
                        )
                    )
                if homework.requires_game:
                    synced_game, updated_game = await self._sync_game_submissions(
                        homework.id, slug, source=source
                    )

            synced_at = datetime.now(UTC)
            homework.last_synced_at = synced_at
            await self._homework_repo.save(homework)
            await self._uow.commit()

        parts: list[str] = []
        if homework.requires_coding:
            parts.append(f"{coding_exercises_count} bài tập coding")
        if homework.requires_game:
            parts.append(f"{game_questions_count} câu hỏi game")
        summary_scope = " & ".join(parts) if parts else "không yêu cầu coding/game"
        message = (
            f"Đồng bộ thành công: Nhận diện {summary_scope}. "
            f"Coding (+{synced_coding} mới, ~{updated_coding} cập nhật), "
            f"Game (+{synced_game} mới, ~{updated_game} cập nhật)."
        )
        return SyncHomeworkResult(
            homework_id=homework.id or homework_id,
            title=homework.title,
            requires_coding=homework.requires_coding,
            requires_game=homework.requires_game,
            coding_exercises_count=coding_exercises_count,
            game_questions_count=game_questions_count,
            synced_coding_count=synced_coding,
            updated_coding_count=updated_coding,
            synced_game_count=synced_game,
            updated_game_count=updated_game,
            last_synced_at=synced_at,
            message=message,
        )

    async def _refresh_quiz_metadata_and_exercises(
        self, homework: Homework, slug: str
    ) -> tuple[int, int]:
        """Safe catalog sync: NEVER overwrites requires_coding / requires_game,
        soft-deletes Quiz-removed exercises, respects selection_mode, and keeps
        existing catalog intact if Quiz API fails."""
        assert homework.id is not None
        coding_count = 0
        game_count = 0
        try:
            metadata = await self._quiz_api.get_lesson_metadata(slug)
            if metadata:
                coding_count = int(metadata.get("coding_count") or 0)
                game_count = int(metadata.get("game_question_count") or 0)
        except Exception as exc:
            logger.warning(
                f"[SyncFromQuiz] Không thể lấy metadata từ Quiz cho slug='{slug}' "
                f"(ID={homework.id}): {exc}"
            )

        if not homework.requires_coding:
            return 0, game_count

        existing_active = await self._exercise_repo.get_active_by_homework(homework.id)
        try:
            exercises = await self._quiz_api.get_lesson_exercises(slug)
            if exercises is None:
                return len(existing_active), game_count

            quiz_by_id = {
                str(ex["id"]): ex
                for ex in exercises
                if isinstance(ex, dict) and ex.get("id")
            }

            if homework.selection_mode == "SELECTED" and existing_active:
                entities = [
                    HomeworkExercise(
                        homework_id=homework.id,
                        exercise_id=ex.exercise_id,
                        title=str(
                            quiz_by_id[ex.exercise_id].get("title") or ex.title
                        ),
                        order_index=int(
                            quiz_by_id[ex.exercise_id].get("order_index")
                            or ex.order_index
                        ),
                        is_active=True,
                    )
                    for ex in existing_active
                    if ex.exercise_id in quiz_by_id
                ]
            else:
                entities = [
                    HomeworkExercise(
                        homework_id=homework.id,
                        exercise_id=str(ex["id"]),
                        title=str(ex.get("title") or f"Bài tập {idx + 1}"),
                        order_index=int(ex.get("order_index") or (idx + 1)),
                        is_active=True,
                    )
                    for idx, ex in enumerate(exercises)
                    if isinstance(ex, dict) and ex.get("id")
                ]

            synced_entities = await self._exercise_repo.sync_exercises(
                homework.id, entities
            )
            coding_count = len(synced_entities)
        except Exception as exc:
            logger.warning(
                f"[SyncFromQuiz] Không thể lấy danh sách bài tập con từ Quiz cho slug='{slug}' "
                f"(ID={homework.id}), giữ nguyên danh mục cũ: {exc}"
            )
            coding_count = len(existing_active)
        return coding_count, game_count

    async def _sync_coding_submissions(
        self, homework_id: int, slug: str, *, source: str = "manual_sync"
    ) -> tuple[int, int]:
        synced = 0
        updated = 0
        try:
            submissions = await self._quiz_api.get_homework_submissions_for_sync(
                slug
            )
            if submissions is not None:
                for sub in submissions:
                    uid = sub.get("user_id")
                    if not uid or uid >= 1_000_000:
                        continue
                    sub_time = parse_datetime_to_utc(sub.get("submitted_at"))
                    if not sub_time:
                        continue
                    sub_id = sub.get("submission_id")
                    ext_id = (
                        str(sub_id).strip()
                        if sub_id is not None and str(sub_id).strip()
                        else None
                    )
                    exercise_id = sub.get("exercise_id") or sub.get("homework_id")
                    exercise_title = sub.get("exercise_title")
                    score = (
                        float(sub["score"]) if sub.get("score") is not None else None
                    )
                    attempt_number = (
                        int(sub.get("attempt_number", 1))
                        if sub.get("attempt_number") is not None
                        else 1
                    )
                    grading_status_raw = sub.get("grading_status") or sub.get("status")
                    grading_status = (
                        str(grading_status_raw).strip()
                        if grading_status_raw is not None
                        else None
                    )
                    is_passed = evaluate_coding_submission_passed(grading_status, score)
                    details = CodingSubmissionDetails(
                        submission_id=ext_id,
                        original_filename=sub.get("original_filename"),
                        grading_status=grading_status,
                        status=grading_status,
                        score_details=sub.get("score_details"),
                        source=source,
                    )
                    existing = await self._submission_repo.find_submission_match(
                        homework_id,
                        uid,
                        SubmissionType.CODING,
                        exercise_id=str(exercise_id) if exercise_id else None,
                        external_submission_id=ext_id,
                        submitted_at=sub_time,
                    )
                    if existing:
                        await self._submission_repo.update_submission(
                            existing,
                            submitted_at=sub_time,
                            is_passed=is_passed,
                            exercise_id=str(exercise_id) if exercise_id else None,
                            external_submission_id=ext_id,
                            exercise_title=exercise_title,
                            score=score,
                            attempt_number=attempt_number,
                            details=details,
                        )
                        updated += 1
                    else:
                        final_exercise_id = (
                            str(exercise_id)
                            if exercise_id
                            else f"sync-{homework_id}-{ext_id or uid}"
                        )
                        await self._submission_repo.add_submission(
                            HomeworkSubmission.create_coding(
                                homework_id=homework_id,
                                user_id=uid,
                                exercise_id=final_exercise_id,
                                external_submission_id=ext_id,
                                exercise_title=exercise_title,
                                score=score,
                                attempt_number=attempt_number,
                                submitted_at=sub_time,
                                is_passed=is_passed,
                                details=details,
                            )
                        )
                        synced += 1
        except Exception as e:
            logger.warning(f"Error syncing coding submissions for slug={slug}: {e}")
        return synced, updated

    async def _sync_game_submissions(
        self, homework_id: int, slug: str, *, source: str = "manual_sync"
    ) -> tuple[int, int]:
        synced = 0
        updated = 0
        try:
            game_sessions = await self._quiz_api.get_game_sessions_for_sync(slug)
            if game_sessions is not None:
                for s in game_sessions:
                    uid = s.get("user_id")
                    if not uid or uid >= 1_000_000:
                        continue
                    sub_time = parse_datetime_to_utc(
                        s.get("completed_at")
                        or s.get("submitted_at")
                        or s.get("started_at")
                    )
                    if not sub_time:
                        continue
                    session_id = s.get("session_id")
                    ext_id = (
                        str(session_id).strip()
                        if session_id is not None and str(session_id).strip()
                        else None
                    )
                    game_score = s.get("final_score")
                    if game_score is not None:
                        game_score = float(game_score)
                    is_completed = bool(s.get("is_completed", False))
                    answered_count = int(s.get("answered_count") or 0)
                    total_questions = int(s.get("total_questions") or 0)
                    correct_count = int(s.get("correct_count") or 0)
                    is_game_over = bool(s.get("is_game_over", False))
                    raw_lives = s.get("remaining_lives")
                    remaining_lives = (
                        int(raw_lives) if raw_lives is not None else None
                    )
                    is_passed = evaluate_game_submission_passed(
                        is_completed=is_completed,
                        answered_count=answered_count,
                        total_questions=total_questions,
                        is_game_over=is_game_over,
                        remaining_lives=remaining_lives,
                    )
                    details = GameSubmissionDetails(
                        session_id=ext_id,
                        final_score=game_score,
                        gold=int(s.get("gold") or 0),
                        is_completed=is_completed,
                        answered_count=answered_count,
                        total_questions=total_questions,
                        correct_count=correct_count,
                        is_game_over=is_game_over,
                        remaining_lives=remaining_lives,
                        attempt_count=int(s.get("attempt_count") or 1),
                        source=source,
                    )
                    existing = await self._submission_repo.find_submission_match(
                        homework_id,
                        uid,
                        SubmissionType.GAME,
                        external_submission_id=ext_id,
                        submitted_at=sub_time,
                    )
                    if existing:
                        await self._submission_repo.update_submission(
                            existing,
                            submitted_at=sub_time,
                            score=(
                                game_score
                                if game_score is not None
                                else existing.score
                            ),
                            is_passed=is_passed,
                            external_submission_id=ext_id,
                            details=details,
                        )
                        updated += 1
                    else:
                        await self._submission_repo.add_submission(
                            HomeworkSubmission.create_game(
                                homework_id=homework_id,
                                user_id=uid,
                                external_submission_id=ext_id,
                                submitted_at=sub_time,
                                score=game_score,
                                is_passed=is_passed,
                                details=details,
                            )
                        )
                        synced += 1
        except Exception as e:
            logger.warning(f"Error syncing game sessions for slug={slug}: {e}")
        return synced, updated


__all__ = ["SyncHomeworkFromQuizCommandHandler"]
