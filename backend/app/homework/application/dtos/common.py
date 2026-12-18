"""Shared frozen Pydantic V2 DTOs for the homework application layer."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class _FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)


class HomeworkBase(_FrozenModel):
    title: str
    link: str | None = None
    slug: str | None = None
    requires_coding: bool = False
    requires_game: bool = False


class ExerciseSummaryDTO(_FrozenModel):
    """Thông tin tóm tắt của một bài tập coding con kèm số liệu hoàn thành."""

    exercise_id: str
    title: str
    order_index: int = 0
    completed_count: int = 0
    total_assigned: int = 0
    completion_rate: float = 0.0


__all__ = ["ExerciseSummaryDTO", "HomeworkBase", "_FrozenModel"]
