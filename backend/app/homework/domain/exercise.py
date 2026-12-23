"""Exercise catalogue and assignment sub-domain (exercises and assignees)."""

from __future__ import annotations

from datetime import datetime

from app.shared.domain.base_entity import BaseGenericEntity
from app.shared.domain.datetime_types import ensure_utc

__all__ = ["HomeworkAssignee", "HomeworkExercise"]


class HomeworkExercise(BaseGenericEntity[int]):
    """Official required coding exercise belonging to a Homework."""

    homework_id: int
    exercise_id: str
    title: str
    order_index: int = 0
    is_active: bool = True


class HomeworkAssignee(BaseGenericEntity[int]):
    """Domain model for a user assigned to a homework with their individual deadline."""

    homework_id: int
    user_id: int
    deadline: datetime

    def extend_deadline(
        self, new_deadline: datetime, *, force_override: bool = False
    ) -> datetime:
        """Apply the Max Deadline Rule and return the resulting deadline.

        Deadlines only move later (unless ``force_override`` is requested) so a
        personal postponement granted to a trainee is never silently shortened.
        """
        target = ensure_utc(new_deadline)
        current = ensure_utc(self.deadline)
        if force_override or target > current:
            self.deadline = target
        return ensure_utc(self.deadline)

    def restore_deadline(self, restored_deadline: datetime) -> None:
        """Restore an assignee deadline to an exact restored value."""
        self.deadline = ensure_utc(restored_deadline)
