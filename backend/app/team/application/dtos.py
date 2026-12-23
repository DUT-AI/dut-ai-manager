"""Frozen Pydantic V2 DTOs for the ``team`` module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class TeamBase(_FrozenDto):
    team_name: str


class TeamCreate(TeamBase):
    member_ids: list[int] = Field(default_factory=list)


class TeamUpdate(_FrozenDto):
    team_name: str | None = None
    member_ids: list[int] | None = None


class TeamMemberResponse(_FrozenDto):
    user_id: int
    user_name: str
    email: str
    user_avatar_url: str | None = None


class TeamResponse(TeamBase):
    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None
    member_count: int = 0
    members: list[TeamMemberResponse] = Field(default_factory=list)


class TeamOptionDto(_FrozenDto):
    id: int
    name: str
