"""Isolated Meeting ORM models — no cross-module imports or relationships."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.meeting.domain.entity import (
    EvaluationScoreItem,
)
from app.meeting.domain.entity import (
    Meeting as MeetingEntity,
)
from app.meeting.domain.entity import (
    MeetingEvaluation as MeetingEvaluationEntity,
)
from app.meeting.domain.entity import (
    MeetingOverallEvaluation as MeetingOverallEvaluationEntity,
)
from app.meeting.domain.entity import MeetingParticipant as MeetingParticipantEntity
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    EvaluationType,
    ParticipantRole,
    PunctualityStatus,
)
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
)


class MeetingModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``meetings`` (schema head 053)."""

    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255))
    content: Mapped[str | None] = mapped_column(String(1000), default=None)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    require_check_in: Mapped[bool] = mapped_column(Boolean, default=True)
    enable_evaluation: Mapped[bool] = mapped_column(Boolean, default=False)
    evaluation_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    participants: Mapped[list[MeetingParticipantModel]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="MeetingParticipantModel.id",
    )

    def to_entity(self) -> MeetingEntity:
        participants = [participant.to_entity() for participant in self.participants]
        return MeetingEntity(
            id=self.id,
            title=self.title,
            content=self.content,
            start_time=self.start_time,
            end_time=self.end_time,
            require_check_in=(
                self.require_check_in if self.require_check_in is not None else True
            ),
            enable_evaluation=(
                self.enable_evaluation if self.enable_evaluation is not None else False
            ),
            max_seats=settings.MAX_SEATS,
            version=self.version or 1,
            participants=participants,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at or datetime.now(UTC),
            updated_at=self.updated_at or datetime.now(UTC),
        )

    @classmethod
    def from_entity(cls, entity: MeetingEntity) -> MeetingModel:
        return cls(
            id=entity.id,
            title=entity.title,
            content=entity.content,
            start_time=entity.start_time,
            end_time=entity.end_time,
            require_check_in=entity.require_check_in,
            enable_evaluation=entity.enable_evaluation,
            evaluation_deadline=entity.evaluation_deadline,
            version=entity.version,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )


class MeetingParticipantModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``meeting_participants`` with zero user relationship."""

    __tablename__ = "meeting_participants"
    __table_args__ = (
        Index("ix_meeting_participants_meeting_role", "meeting_id", "role"),
        UniqueConstraint(
            "meeting_id",
            "user_id",
            name="uq_meeting_participants_meeting_user",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    meeting_id: Mapped[int] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    role: Mapped[str] = mapped_column(
        String(50), default=ParticipantRole.TRAINEE.value, nullable=False, index=True
    )
    attendance_status: Mapped[str] = mapped_column(
        String(30),
        default=AttendanceStatus.NOT_CHECKED_IN.value,
        nullable=False,
        index=True,
    )
    punctuality_status: Mapped[str] = mapped_column(
        String(30),
        default=PunctualityStatus.PENDING.value,
        nullable=False,
        index=True,
    )
    check_in_method: Mapped[str | None] = mapped_column(
        String(20), default=None, nullable=True
    )
    is_manual_override: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    check_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    check_out_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    link_image: Mapped[str | None] = mapped_column(String(500), default=None)
    check_in_event_id: Mapped[str | None] = mapped_column(
        String(255), default=None, index=True
    )
    check_out_event_id: Mapped[str | None] = mapped_column(
        String(255), default=None, index=True
    )
    has_excused_absence: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    excused_late_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )

    meeting: Mapped[MeetingModel] = relationship(back_populates="participants")

    def to_entity(self) -> MeetingParticipantEntity:
        return MeetingParticipantEntity(
            id=self.id,
            meeting_id=self.meeting_id,
            user_id=self.user_id,
            role=ParticipantRole(self.role),
            attendance_status=AttendanceStatus(self.attendance_status),
            punctuality_status=PunctualityStatus(self.punctuality_status),
            check_in_method=(
                CheckInMethod(self.check_in_method)
                if self.check_in_method is not None
                else None
            ),
            is_manual_override=bool(self.is_manual_override),
            check_in_at=self.check_in_at,
            check_out_at=self.check_out_at,
            link_image=self.link_image,
            check_in_event_id=self.check_in_event_id,
            check_out_event_id=self.check_out_event_id,
            has_excused_absence=bool(self.has_excused_absence),
            excused_late_until=self.excused_late_until,
            created_at=self.created_at or datetime.now(UTC),
            updated_at=self.updated_at or datetime.now(UTC),
            created_by=self.created_by,
            updated_by=self.updated_by,
        )

    @classmethod
    def from_entity(
        cls, entity: MeetingParticipantEntity
    ) -> MeetingParticipantModel:
        return cls(
            id=entity.id,
            meeting_id=entity.meeting_id,
            user_id=entity.user_id,
            role=entity.role.value,
            attendance_status=entity.attendance_status.value,
            punctuality_status=entity.punctuality_status.value,
            check_in_method=(
                entity.check_in_method.value
                if entity.check_in_method is not None
                else None
            ),
            is_manual_override=entity.is_manual_override,
            check_in_at=entity.check_in_at,
            check_out_at=entity.check_out_at,
            link_image=entity.link_image,
            check_in_event_id=entity.check_in_event_id,
            check_out_event_id=entity.check_out_event_id,
            has_excused_absence=entity.has_excused_absence,
            excused_late_until=entity.excused_late_until,
        )


class MeetingEvaluationModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``meeting_evaluations`` (no cross-module relationships)."""

    __tablename__ = "meeting_evaluations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    meeting_id: Mapped[int] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"), index=True
    )
    reviewer_id: Mapped[int] = mapped_column(Integer, index=True)
    target_user_id: Mapped[int] = mapped_column(Integer, index=True)
    evaluation_type: Mapped[str] = mapped_column(String(50))
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False)
    scores: Mapped[list[dict[str, object]]] = mapped_column(
        postgresql.JSONB(astext_type=String()), default=list
    )
    average_score: Mapped[float] = mapped_column(Float, default=0.0)
    feedback_text: Mapped[str | None] = mapped_column(String(2000), default=None)

    def to_entity(self) -> MeetingEvaluationEntity:
        return MeetingEvaluationEntity(
            id=self.id,
            meeting_id=self.meeting_id,
            reviewer_id=self.reviewer_id,
            target_user_id=self.target_user_id,
            evaluation_type=EvaluationType(self.evaluation_type),
            is_anonymous=bool(self.is_anonymous),
            scores=[EvaluationScoreItem.model_validate(item) for item in self.scores],
            average_score=self.average_score,
            feedback_text=self.feedback_text,
            created_at=self.created_at or datetime.now(UTC),
            updated_at=self.updated_at or datetime.now(UTC),
            created_by=self.created_by,
            updated_by=self.updated_by,
        )

    @classmethod
    def from_entity(cls, entity: MeetingEvaluationEntity) -> MeetingEvaluationModel:
        return cls(
            id=entity.id,
            meeting_id=entity.meeting_id,
            reviewer_id=entity.reviewer_id,
            target_user_id=entity.target_user_id,
            evaluation_type=entity.evaluation_type.value,
            is_anonymous=entity.is_anonymous,
            scores=[score.model_dump() for score in entity.scores],
            average_score=entity.average_score,
            feedback_text=entity.feedback_text,
        )


class MeetingOverallEvaluationModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``meeting_overall_evaluations``."""

    __tablename__ = "meeting_overall_evaluations"
    __table_args__ = (
        UniqueConstraint("meeting_id", name="uq_meeting_overall_evaluation"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    meeting_id: Mapped[int] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"), index=True
    )
    trainer_id: Mapped[int] = mapped_column(Integer, index=True)
    scores: Mapped[list[dict[str, object]]] = mapped_column(
        postgresql.JSONB(astext_type=String()), default=list
    )
    average_score: Mapped[float] = mapped_column(Float, default=0.0)
    general_feedback: Mapped[str | None] = mapped_column(String(2000), default=None)

    def to_entity(self) -> MeetingOverallEvaluationEntity:
        return MeetingOverallEvaluationEntity(
            id=self.id,
            meeting_id=self.meeting_id,
            trainer_id=self.trainer_id,
            scores=[EvaluationScoreItem.model_validate(item) for item in self.scores],
            average_score=self.average_score,
            general_feedback=self.general_feedback,
            created_at=self.created_at or datetime.now(UTC),
            updated_at=self.updated_at or datetime.now(UTC),
            created_by=self.created_by,
            updated_by=self.updated_by,
        )

    @classmethod
    def from_entity(
        cls, entity: MeetingOverallEvaluationEntity
    ) -> MeetingOverallEvaluationModel:
        return cls(
            id=entity.id,
            meeting_id=entity.meeting_id,
            trainer_id=entity.trainer_id,
            scores=[score.model_dump() for score in entity.scores],
            average_score=entity.average_score,
            general_feedback=entity.general_feedback,
        )


# Backward-compatible aliases used by legacy modules that still import the old names.
Meeting = MeetingModel
MeetingParticipant = MeetingParticipantModel
MeetingEvaluation = MeetingEvaluationModel
MeetingOverallEvaluation = MeetingOverallEvaluationModel

__all__ = [
    "Meeting",
    "MeetingEvaluation",
    "MeetingEvaluationModel",
    "MeetingModel",
    "MeetingOverallEvaluation",
    "MeetingOverallEvaluationModel",
    "MeetingParticipant",
    "MeetingParticipantModel",
]
