"""Async base scanner contract and candidate task model."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from app.reminder.domain.entity import ReminderStage, TaskType


@dataclass(frozen=True, slots=True)
class ScannedCandidateTask:
    task_type: TaskType
    task_id: int
    task_title: str
    user_id: int
    deadline: datetime
    action_url: str
    stages: list[ReminderStage]


class BaseTaskScanner(ABC):
    @abstractmethod
    async def scan_pending_tasks(
        self, now: datetime
    ) -> list[ScannedCandidateTask]:
        """Return candidate tasks approaching their deadline."""
        ...


def calculate_matching_stages(
    deadline: datetime, now: datetime
) -> list[ReminderStage]:
    return ReminderStage.calculate_matching_stages(deadline=deadline, now=now)


__all__ = ["BaseTaskScanner", "ScannedCandidateTask", "calculate_matching_stages"]
