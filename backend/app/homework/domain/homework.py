"""``Homework`` aggregate root: assignment state and behaviour."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime

from pydantic import Field

from app.homework.contracts import (
    HomeworkAssignedEvent,
    HomeworkGradedEvent,
    HomeworkOverdueDetectedEvent,
)
from app.homework.domain.evaluation_rules import evaluate_completion
from app.homework.domain.exercise import HomeworkAssignee, HomeworkExercise
from app.homework.domain.submission import HomeworkSubmission
from app.homework.domain.submission_type import SubmissionType
from app.homework.domain.value_objects import (
    CodingSubmissionDetails,
    GameSubmissionDetails,
    SubmissionEvaluation,
)
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import ValidationDomainError

__all__ = ["Homework"]


class Homework(AggregateRoot[int]):
    """Domain model containing assignment details and SSOT completion rules."""

    title: str
    link: str | None = None
    slug: str | None = None
    deadline: datetime = Field(default_factory=lambda: datetime.now(UTC))
    selection_mode: str = "SELECTED"
    requires_coding: bool = True
    requires_game: bool = False
    last_synced_at: datetime | None = None
    created_by: int | None = None
    updated_by: int | None = None

    @staticmethod
    def extract_slug(link: str | None, slug: str | None) -> str | None:
        """Trích xuất slug từ thuộc tính slug hoặc parse từ URL link (SSOT nghiệp vụ domain)."""
        if slug and slug.strip():
            return slug.strip()
        if link and link.strip():
            link_clean = link.strip()
            match = re.search(r"/(?:homeworks|game|lessons)/([^/?#]+)", link_clean)
            if match:
                return match.group(1).strip()
            if link_clean.startswith("http://") or link_clean.startswith("https://"):
                candidate = (
                    link_clean.rstrip("/")
                    .split("/")[-1]
                    .split("?")[0]
                    .split("#")[0]
                    .strip()
                )
                if candidate and len(candidate) > 1 and " " not in candidate:
                    if candidate.lower() in ("game", "homeworks", "coding"):
                        parts = [p for p in link_clean.rstrip("/").split("/") if p]
                        if len(parts) >= 2:
                            return parts[-2].strip()
                    return candidate
        return None

    @property
    def effective_slug(self) -> str | None:
        """Slug hiệu lực của bài tập, trích xuất từ slug hoặc link."""
        return self.extract_slug(self.link, self.slug)

    @classmethod
    def create(
        cls,
        *,
        title: str,
        link: str | None = None,
        slug: str | None = None,
        deadline: datetime | None = None,
        selection_mode: str = "SELECTED",
        requires_coding: bool = True,
        requires_game: bool = False,
        last_synced_at: datetime | None = None,
    ) -> Homework:
        """Create a valid Homework aggregate with an effective Quiz slug."""
        cleaned_title = title.strip()
        if not cleaned_title:
            raise ValidationDomainError("Tiêu đề bài tập không được để trống")
        if not requires_coding and not requires_game:
            raise ValidationDomainError(
                "Vui lòng chọn ít nhất một yêu cầu cho bài tập: "
                "'Làm bài tập coding' hoặc 'Làm game'."
            )
        extracted_slug = cls.extract_slug(link, slug)
        if not extracted_slug:
            raise ValidationDomainError(
                "Bài tập bắt buộc phải có slug (hoặc đường dẫn Quiz URL hợp lệ "
                "chứa slug) để theo dõi nộp bài trên Quiz API."
            )
        normalized_mode = selection_mode.upper() if selection_mode else "SELECTED"
        if normalized_mode not in ("SELECTED", "ALL"):
            raise ValidationDomainError(
                "Chế độ chọn bài tập không hợp lệ (chỉ chấp nhận SELECTED hoặc ALL)."
            )
        return cls(
            title=cleaned_title,
            link=link,
            slug=extracted_slug,
            deadline=ensure_utc(deadline) if deadline is not None else datetime.now(UTC),
            selection_mode=normalized_mode,
            requires_coding=requires_coding,
            requires_game=requires_game,
            last_synced_at=last_synced_at,
        )

    @staticmethod
    def resolve_assignment_deadline(
        default_deadline: datetime | None,
        existing_deadlines: Iterable[datetime],
    ) -> datetime:
        """Resolve the deadline for newly assigned users (Max Deadline Rule helper)."""
        if default_deadline is not None:
            return ensure_utc(default_deadline)
        existing = [ensure_utc(dl) for dl in existing_deadlines]
        if existing:
            return min(existing)
        raise ValidationDomainError(
            "Không thể gán học viên vào bài tập khi thiếu deadline"
        )

    def assign_users(
        self,
        user_ids: Iterable[int],
        deadline: datetime | None = None,
        *,
        existing: Mapping[int, HomeworkAssignee] | None = None,
        force_override: bool = False,
        emit_event: bool = False,
    ) -> list[HomeworkAssignee]:
        """Assign users to this homework applying the Max Deadline Rule.

        Returns the resulting ``HomeworkAssignee`` list for the requested users
        (existing IDs are preserved). Optionally raises the
        ``HomeworkAssignedEvent`` integration event via the aggregate queue.
        """
        target_ids = sorted({int(uid) for uid in user_ids if int(uid) > 0})
        existing_map = dict(existing or {})
        existing_deadlines = [a.deadline for a in existing_map.values()]

        result: list[HomeworkAssignee] = []
        for uid in target_ids:
            current = existing_map.get(uid)
            if current is not None:
                if deadline is not None:
                    resolved = current.extend_deadline(
                        deadline, force_override=force_override
                    )
                else:
                    resolved = ensure_utc(current.deadline)
                result.append(
                    HomeworkAssignee(
                        id=current.id,
                        homework_id=self.id or current.homework_id,
                        user_id=uid,
                        deadline=resolved,
                        created_at=current.created_at,
                        updated_at=current.updated_at,
                    )
                )
            else:
                resolved = self.resolve_assignment_deadline(
                    deadline, existing_deadlines
                )
                result.append(
                    HomeworkAssignee(
                        homework_id=self.id or 0,
                        user_id=uid,
                        deadline=resolved,
                    )
                )

        if emit_event and result:
            if self.id is None:
                raise ValidationDomainError(
                    "Không thể phát sự kiện giao bài tập khi chưa có ID"
                )
            self.record_event(
                HomeworkAssignedEvent(
                    homework_id=self.id,
                    title=self.title,
                    assignee_deadlines={a.user_id: a.deadline for a in result},
                )
            )
        return result

    def extend_assignee_deadline(
        self,
        assignee: HomeworkAssignee,
        new_deadline: datetime,
        *,
        force_override: bool = False,
    ) -> datetime:
        """Extend one assignee's deadline under the Max Deadline Rule."""
        return assignee.extend_deadline(new_deadline, force_override=force_override)

    def restore_assignee_deadline(
        self, assignee: HomeworkAssignee, restored_deadline: datetime
    ) -> None:
        """Restore one assignee's deadline to an exact value."""
        assignee.restore_deadline(restored_deadline)

    def record_overdue_detected(self, user_id: int, deadline_at: datetime) -> None:
        """Raise the overdue integration event for one assigned user."""
        if self.id is None:
            raise ValidationDomainError(
                "Không thể phát sự kiện quá hạn khi bài tập chưa có ID"
            )
        self.record_event(
            HomeworkOverdueDetectedEvent(
                homework_id=self.id,
                title=self.title,
                user_id=user_id,
                deadline_at=ensure_utc(deadline_at),
            )
        )

    def grade_submission(
        self, user_id: int, score: float, feedback: str | None = None
    ) -> None:
        """Grade a submission and raise the grading integration event."""
        if self.id is None:
            raise ValidationDomainError(
                "Không thể phát sự kiện chấm điểm khi bài tập chưa có ID"
            )
        self.record_event(
            HomeworkGradedEvent(
                homework_id=self.id,
                user_id=user_id,
                score=float(score),
                feedback=feedback,
            )
        )

    def record_submission(
        self,
        *,
        user_id: int,
        submission_type: SubmissionType,
        submitted_at: datetime,
        exercise_id: str | None = None,
        exercise_title: str | None = None,
        score: float | None = None,
        attempt_number: int = 1,
        is_passed: bool = False,
        details: CodingSubmissionDetails | GameSubmissionDetails | None = None,
        external_submission_id: str | None = None,
    ) -> HomeworkSubmission:
        """Create a typed submission audit record for this homework."""
        if self.id is None:
            raise ValidationDomainError(
                "Không thể ghi nhận bài nộp khi bài tập chưa có ID"
            )
        submitted = ensure_utc(submitted_at)
        if submission_type == SubmissionType.GAME:
            game_details = (
                details if isinstance(details, GameSubmissionDetails) else None
            )
            return HomeworkSubmission.create_game(
                homework_id=self.id,
                user_id=user_id,
                submitted_at=submitted,
                score=score,
                attempt_number=attempt_number,
                is_passed=is_passed,
                details=game_details,
                external_submission_id=external_submission_id,
            )
        coding_details = (
            details if isinstance(details, CodingSubmissionDetails) else None
        )
        final_exercise_id = (
            str(exercise_id)
            if exercise_id
            else f"legacy-{self.id}-{external_submission_id or user_id}"
        )
        return HomeworkSubmission.create_coding(
            homework_id=self.id,
            user_id=user_id,
            exercise_id=final_exercise_id,
            submitted_at=submitted,
            exercise_title=exercise_title,
            score=score,
            attempt_number=attempt_number,
            is_passed=is_passed,
            details=coding_details,
            external_submission_id=external_submission_id,
        )

    def evaluate_submissions(
        self,
        submissions: list[HomeworkSubmission],
        required_exercises: list[HomeworkExercise] | None = None,
        deadline: datetime | None = None,
        reference_time: datetime | None = None,
    ) -> SubmissionEvaluation:
        """
        Aggregate Root SSOT: Đánh giá 2 chiều độc lập (CompletionStatus x TimelinessStatus).
        - KHÔNG loại bỏ bài nộp sau hạn khỏi trạng thái hoàn thành.
        - Chỉ tính các bài tập con có is_active=True trong danh mục chính thức.
        - Mốc xét đúng hạn là thời điểm sớm nhất trong các lượt nộp đạt (is_passed=True).
        """
        return evaluate_completion(
            has_coding=self.requires_coding,
            has_game=self.requires_game,
            submissions=submissions,
            required_exercises=required_exercises,
            deadline=deadline,
            reference_time=reference_time,
        )
