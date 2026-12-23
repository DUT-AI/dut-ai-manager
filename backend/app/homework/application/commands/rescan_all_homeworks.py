"""RescanAllHomeworksCommandHandler — rescans all past deadline dates."""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.homework.application.commands.check_overdue_homework import (
    CheckOverdueHomeworkCommandHandler,
)
from app.homework.domain.ports import HomeworkAssigneeRepositoryPort


class RescanAllHomeworksCommandHandler:
    def __init__(
        self,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        check_overdue: CheckOverdueHomeworkCommandHandler,
    ) -> None:
        self._assignee_repo = assignee_repo
        self._check_overdue = check_overdue

    async def execute(self) -> int:
        now_date = datetime.now(UTC).astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date()
        past_dates = await self._assignee_repo.get_distinct_past_deadline_dates(
            before_date=now_date
        )
        total = 0
        for target_date in past_dates:
            total += await self._check_overdue.execute(target_date=target_date)
        return total


__all__ = ["RescanAllHomeworksCommandHandler"]
