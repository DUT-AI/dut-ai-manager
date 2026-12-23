"""Isolated Team ORM models — no cross-module relationships/imports."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
)
from app.team.domain.entity import Team as TeamEntity


class TeamMemberModel(SQLAlchemyAuditTimestampMixin, Base):
    """Junction row ``team_members`` with zero cross-module relationships."""

    __tablename__ = "team_members"

    team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)

    team: Mapped[TeamModel] = relationship(back_populates="team_members")


class TeamModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``teams``."""

    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    team_name: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    team_members: Mapped[list[TeamMemberModel]] = relationship(
        back_populates="team",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_entity(self) -> TeamEntity:
        return TeamEntity(
            id=self.id,
            team_name=self.team_name,
            member_ids={member.user_id for member in self.team_members},
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: TeamEntity) -> TeamModel:
        return cls(
            id=entity.id,
            team_name=entity.team_name,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


__all__ = ["TeamMemberModel", "TeamModel"]
