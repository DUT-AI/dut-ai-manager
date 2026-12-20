"""Isolated Homework ORM models — no cross-module relationships/imports."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.homework.domain.entity import (
    CodingHomeworkSubmission,
    GameHomeworkSubmission,
    SubmissionType,
)
from app.homework.domain.entity import Homework as HomeworkEntity
from app.homework.domain.entity import HomeworkAssignee as HomeworkAssigneeEntity
from app.homework.domain.entity import HomeworkExercise as HomeworkExerciseEntity
from app.homework.domain.entity import HomeworkSubmission as HomeworkSubmissionEntity
from app.homework.domain.value_objects import (
    CodingSubmissionDetails,
    GameSubmissionDetails,
)
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
    SQLAlchemyTimestampOnlyMixin,
)


class SubmissionDetailsJSON(TypeDecorator):
    """
    SQLAlchemy TypeDecorator storing CodingSubmissionDetails or GameSubmissionDetails as JSON.
    Automatically handles Pydantic BaseModel serialization and deserialization.
    """

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value: object, dialect: object) -> object:
        if value is None:
            return {}
        if isinstance(value, BaseModel):
            return value.model_dump()
        if isinstance(value, dict):
            return value
        return {}

    def process_result_value(self, value: object, dialect: object) -> object:
        if not isinstance(value, dict):
            return None
        if (
            "total_questions" in value
            or "correct_count" in value
            or "session_id" in value
            or "is_game_over" in value
            or "answered_count" in value
            or "is_completed" in value
        ):
            return GameSubmissionDetails.model_validate(value)
        return CodingSubmissionDetails.model_validate(value)


class HomeworkModel(SQLAlchemyAuditTimestampMixin, Base):
    """Homework model containing assignment details and common initial deadline."""

    __tablename__ = "homeworks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), index=True)
    link: Mapped[str | None] = mapped_column(String(500), default=None, nullable=True)
    slug: Mapped[str | None] = mapped_column(String(255), default=None, nullable=True)
    deadline: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    selection_mode: Mapped[str] = mapped_column(
        String(20), default="SELECTED", server_default="ALL", nullable=False
    )
    requires_coding: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    requires_game: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, nullable=True
    )

    exercises: Mapped[list[HomeworkExerciseModel]] = relationship(
        back_populates="homework", cascade="all, delete-orphan", lazy="selectin"
    )
    assignees: Mapped[list[HomeworkAssigneeModel]] = relationship(
        back_populates="homework", cascade="all, delete-orphan", lazy="select"
    )
    submissions: Mapped[list[HomeworkSubmissionModel]] = relationship(
        back_populates="homework", cascade="all, delete-orphan", lazy="select"
    )

    def to_entity(self) -> HomeworkEntity:
        return HomeworkEntity(
            id=self.id,
            title=self.title,
            link=self.link,
            slug=self.slug,
            deadline=self.deadline,
            selection_mode=self.selection_mode,
            requires_coding=self.requires_coding,
            requires_game=self.requires_game,
            last_synced_at=self.last_synced_at,
            created_at=self.created_at,
            updated_at=self.updated_at,
            created_by=self.created_by,
            updated_by=self.updated_by,
        )

    @classmethod
    def from_entity(cls, entity: HomeworkEntity) -> HomeworkModel:
        return cls(
            id=entity.id,
            title=entity.title,
            link=entity.link,
            slug=entity.slug,
            deadline=entity.deadline,
            selection_mode=entity.selection_mode,
            requires_coding=entity.requires_coding,
            requires_game=entity.requires_game,
            last_synced_at=entity.last_synced_at,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )


class HomeworkExerciseModel(SQLAlchemyTimestampOnlyMixin, Base):
    """Official required coding exercises catalog owned by each Homework."""

    __tablename__ = "homework_exercises"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    homework_id: Mapped[int] = mapped_column(
        ForeignKey("homeworks.id", ondelete="CASCADE"), nullable=False
    )
    exercise_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    order_index: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    homework: Mapped[HomeworkModel] = relationship(back_populates="exercises")

    __table_args__ = (
        UniqueConstraint("homework_id", "exercise_id", name="uq_hw_exercises_hw_ex"),
        Index("ix_hw_exercises_hw_active", "homework_id", "is_active"),
    )

    def to_entity(self) -> HomeworkExerciseEntity:
        return HomeworkExerciseEntity(
            id=self.id,
            homework_id=self.homework_id,
            exercise_id=self.exercise_id,
            title=self.title,
            order_index=self.order_index,
            is_active=self.is_active,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: HomeworkExerciseEntity) -> HomeworkExerciseModel:
        return cls(
            id=entity.id,
            homework_id=entity.homework_id,
            exercise_id=entity.exercise_id,
            title=entity.title,
            order_index=entity.order_index,
            is_active=entity.is_active,
        )


class HomeworkAssigneeModel(SQLAlchemyAuditTimestampMixin, Base):
    """Mapping between Homework and direct User assignees with individual deadline."""

    __tablename__ = "homework_assignees"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    homework_id: Mapped[int] = mapped_column(
        ForeignKey("homeworks.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    deadline: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    homework: Mapped[HomeworkModel] = relationship(back_populates="assignees")

    def to_entity(self) -> HomeworkAssigneeEntity:
        return HomeworkAssigneeEntity(
            id=self.id,
            homework_id=self.homework_id,
            user_id=self.user_id,
            deadline=self.deadline,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: HomeworkAssigneeEntity) -> HomeworkAssigneeModel:
        return cls(
            id=entity.id,
            homework_id=entity.homework_id,
            user_id=entity.user_id,
            deadline=entity.deadline,
        )


class HomeworkSubmissionModel(Base):
    """Append-only audit log of homework submission events."""

    __tablename__ = "homework_submissions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    homework_id: Mapped[int] = mapped_column(
        ForeignKey("homeworks.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    submission_type: Mapped[str] = mapped_column(String(20), nullable=False)
    exercise_id: Mapped[str | None] = mapped_column(
        String(64), index=True, nullable=True
    )
    external_submission_id: Mapped[str | None] = mapped_column(
        String(128), index=True, nullable=True
    )
    exercise_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    attempt_number: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1", nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    is_passed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    details: Mapped[CodingSubmissionDetails | GameSubmissionDetails | None] = (
        mapped_column(
            SubmissionDetailsJSON, default=None, server_default="{}", nullable=True
        )
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    homework: Mapped[HomeworkModel] = relationship(back_populates="submissions")

    __table_args__ = (
        Index(
            "ix_hw_submissions_lookup",
            "homework_id",
            "user_id",
            "exercise_id",
        ),
        Index(
            "idx_hw_submissions_lookup",
            "homework_id",
            "user_id",
            "submission_type",
            "submitted_at",
        ),
    )

    def to_entity(self) -> HomeworkSubmissionEntity:
        sub_type = (
            SubmissionType(self.submission_type.upper())
            if self.submission_type
            else SubmissionType.CODING
        )
        if sub_type == SubmissionType.GAME:
            return GameHomeworkSubmission(
                id=self.id,
                homework_id=self.homework_id,
                user_id=self.user_id,
                submission_type=SubmissionType.GAME,
                external_submission_id=self.external_submission_id,
                score=self.score,
                attempt_number=self.attempt_number or 1,
                submitted_at=self.submitted_at,
                is_passed=self.is_passed,
                details=self.details,
                created_at=self.created_at,
            )

        return CodingHomeworkSubmission(
            id=self.id,
            homework_id=self.homework_id,
            user_id=self.user_id,
            submission_type=SubmissionType.CODING,
            exercise_id=self.exercise_id or f"legacy-{self.homework_id}-{self.id}",
            external_submission_id=self.external_submission_id,
            exercise_title=self.exercise_title,
            score=self.score,
            attempt_number=self.attempt_number or 1,
            submitted_at=self.submitted_at,
            is_passed=self.is_passed,
            details=self.details,
            created_at=self.created_at,
        )

    @classmethod
    def from_entity(cls, entity: HomeworkSubmissionEntity) -> HomeworkSubmissionModel:
        return cls(
            id=entity.id,
            homework_id=entity.homework_id,
            user_id=entity.user_id,
            submission_type=entity.submission_type.value,
            exercise_id=entity.exercise_id,
            external_submission_id=entity.external_submission_id,
            exercise_title=entity.exercise_title,
            score=entity.score,
            attempt_number=entity.attempt_number,
            submitted_at=entity.submitted_at,
            is_passed=entity.is_passed,
            details=entity.details,
        )


__all__ = [
    "HomeworkAssigneeModel",
    "HomeworkExerciseModel",
    "HomeworkModel",
    "HomeworkSubmissionModel",
    "SubmissionDetailsJSON",
]
