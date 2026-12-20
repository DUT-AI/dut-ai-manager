"""Frozen report DTOs for the homework application layer."""

from __future__ import annotations

from app.homework.application.dtos.common import _FrozenModel
from app.shared.domain.value_objects import UserRef


class HomeworkReportResponse(_FrozenModel):
    user_id: int
    owner: UserRef | None = None
    assigned_count: int = 0
    unsubmitted_count: int = 0


__all__ = ["HomeworkReportResponse"]
