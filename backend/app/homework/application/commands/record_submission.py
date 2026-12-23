"""RecordSubmissionCommandHandler — append-only idempotent webhook ingestion with SSOT is_passed."""

from __future__ import annotations

from typing import Any

from loguru import logger

from app.homework.application.dtos import (
    HomeworkSubmissionWebhookIn,
    HomeworkWebhookResponse,
)
from app.homework.domain.evaluation_rules import (
    evaluate_coding_submission_passed,
    evaluate_game_submission_passed,
)
from app.homework.domain.homework import Homework
from app.homework.domain.ports import (
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.submission import HomeworkSubmission
from app.homework.domain.submission_type import SubmissionType
from app.homework.domain.value_objects import (
    CodingSubmissionDetails,
    GameSubmissionDetails,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class RecordHomeworkSubmissionCommandHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._homework_repo = homework_repo
        self._submission_repo = submission_repo
        self._uow = uow

    async def execute(
        self,
        payload: HomeworkSubmissionWebhookIn,
        homework_id: int | None = None,
    ) -> HomeworkWebhookResponse:
        if payload.user_id >= 1_000_000:
            logger.info(
                f"[Webhook] Bỏ qua submission của user_id={payload.user_id} (External user)"
            )
            return HomeworkWebhookResponse(
                status="ignored", reason="External user (id >= 1,000,000)"
            )

        async with self._uow:
            homework = await self._resolve_homework(payload, homework_id)
            if homework is None or homework.id is None:
                return HomeworkWebhookResponse(
                    status="ignored",
                    reason=f"Homework not found for slug '{payload.lesson_slug}'",
                )

            submitted_at = payload.submitted_at
            if not submitted_at:
                return HomeworkWebhookResponse(
                    status="ignored",
                    reason="Missing or invalid submitted_at timestamp",
                )

            (
                raw_details,
                ext_id,
                exercise_id,
                exercise_title,
                score,
                attempt_number,
                computed_is_passed,
            ) = self._normalize_and_evaluate(payload)
            typed_details = self._typed_details(raw_details, payload.type)

            existing = await self._submission_repo.find_submission_match(
                homework.id,
                payload.user_id,
                payload.type,
                exercise_id=exercise_id,
                external_submission_id=ext_id,
                submitted_at=submitted_at,
            )
            if existing:
                saved = await self._submission_repo.update_submission(
                    existing,
                    submitted_at=submitted_at,
                    is_passed=computed_is_passed,
                    exercise_id=exercise_id,
                    external_submission_id=ext_id,
                    exercise_title=exercise_title,
                    score=score,
                    attempt_number=attempt_number,
                    details=typed_details,
                )
                status = "updated"
            else:
                submission = self._build_new_submission(
                    homework.id,
                    payload,
                    raw_details,
                    ext_id,
                    exercise_id,
                    exercise_title,
                    score,
                    attempt_number,
                    computed_is_passed,
                )
                saved = await self._submission_repo.add_submission(submission)
                status = "recorded"

            if score is not None:
                homework.grade_submission(
                    payload.user_id, score, feedback=None
                )
                self._uow.track(homework, aggregate_type="homework")
            await self._uow.commit()

        return HomeworkWebhookResponse(
            status=status,
            submission_id=saved.id,
            homework_id=homework.id,
            user_id=payload.user_id,
            exercise_id=exercise_id,
        )

    async def _resolve_homework(
        self,
        payload: HomeworkSubmissionWebhookIn,
        homework_id: int | None,
    ) -> Homework | None:
        if homework_id is not None:
            homework = await self._homework_repo.get_by_id(homework_id)
        else:
            homework = await self._homework_repo.get_by_slug(payload.lesson_slug)
        if not homework or not homework.id:
            logger.warning(
                f"[Webhook] Không tìm thấy bài tập với slug='{payload.lesson_slug}'"
            )
            return None
        return homework

    @staticmethod
    def _normalize_and_evaluate(
        payload: HomeworkSubmissionWebhookIn,
    ) -> tuple[
        dict[str, Any],
        str | None,
        str | None,
        str | None,
        float | None,
        int,
        bool,
    ]:
        raw_details = (
            payload.details.model_dump(exclude_none=True)
            if payload.details is not None
            else {}
        )
        if payload.type == SubmissionType.GAME:
            raw_ext_id = raw_details.get("session_id") or payload.submission_id
            if raw_ext_id:
                raw_details["session_id"] = str(raw_ext_id).strip()
        else:
            raw_ext_id = payload.submission_id or raw_details.get("submission_id")
            if raw_ext_id:
                raw_details["submission_id"] = str(raw_ext_id).strip()
        ext_id = (
            str(raw_ext_id).strip()
            if raw_ext_id and str(raw_ext_id).strip()
            else None
        )
        if payload.original_filename:
            raw_details["original_filename"] = payload.original_filename
        if payload.grading_status:
            raw_details["grading_status"] = payload.grading_status
            raw_details.setdefault("status", payload.grading_status)
        if payload.score_details is not None:
            raw_details["score_details"] = payload.score_details

        exercise_id = payload.exercise_id or raw_details.get("exercise_id")
        exercise_title = payload.exercise_title or raw_details.get(
            "exercise_title"
        )
        score_raw = (
            payload.score
            if payload.score is not None
            else raw_details.get("score") or raw_details.get("final_score")
        )
        score = float(score_raw) if score_raw is not None else None
        attempt_number = (
            payload.attempt_number
            or raw_details.get("attempt_number")
            or raw_details.get("attempt_count", 1)
        )
        raw_details.setdefault("source", "webhook")

        if payload.type == SubmissionType.GAME:
            raw_lives = raw_details.get("remaining_lives")
            computed_is_passed = evaluate_game_submission_passed(
                is_completed=bool(raw_details.get("is_completed", False)),
                answered_count=int(raw_details.get("answered_count") or 0),
                total_questions=int(raw_details.get("total_questions") or 0),
                is_game_over=bool(raw_details.get("is_game_over", False)),
                remaining_lives=int(raw_lives) if raw_lives is not None else None,
            )
        else:
            grading_status = (
                payload.grading_status
                or raw_details.get("grading_status")
                or raw_details.get("status")
            )
            computed_is_passed = evaluate_coding_submission_passed(
                str(grading_status) if grading_status is not None else None,
                score,
            )

        return (
            raw_details,
            ext_id,
            str(exercise_id) if exercise_id else None,
            str(exercise_title) if exercise_title else None,
            score,
            int(attempt_number) if attempt_number else 1,
            computed_is_passed,
        )

    @staticmethod
    def _typed_details(
        raw_details: dict[str, Any], submission_type: SubmissionType
    ) -> CodingSubmissionDetails | GameSubmissionDetails:
        if submission_type == SubmissionType.GAME:
            return GameSubmissionDetails(**raw_details)
        return CodingSubmissionDetails(**raw_details)

    @staticmethod
    def _build_new_submission(
        homework_id: int,
        payload: HomeworkSubmissionWebhookIn,
        raw_details: dict[str, Any],
        ext_id: str | None,
        exercise_id: str | None,
        exercise_title: str | None,
        score: float | None,
        attempt_number: int,
        computed_is_passed: bool,
    ) -> HomeworkSubmission:
        if payload.type == SubmissionType.GAME:
            details = GameSubmissionDetails(**raw_details)
            return HomeworkSubmission.create_game(
                homework_id=homework_id,
                user_id=payload.user_id,
                external_submission_id=ext_id,
                submitted_at=payload.submitted_at,
                score=score,
                attempt_number=attempt_number,
                is_passed=computed_is_passed,
                details=details,
            )
        details = CodingSubmissionDetails(**raw_details)
        final_exercise_id = exercise_id or (
            f"legacy-{homework_id}-{ext_id or payload.user_id}"
        )
        return HomeworkSubmission.create_coding(
            homework_id=homework_id,
            user_id=payload.user_id,
            exercise_id=final_exercise_id,
            external_submission_id=ext_id,
            submitted_at=payload.submitted_at,
            exercise_title=exercise_title,
            score=score,
            attempt_number=attempt_number,
            is_passed=computed_is_passed,
            details=details,
        )


__all__ = ["RecordHomeworkSubmissionCommandHandler"]
