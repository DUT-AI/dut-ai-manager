"""GetHomeworksPagedQueryHandler — admin paginated list with min deadlines."""

from __future__ import annotations

from app.homework.application.dtos import HomeworkResponse
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkRepositoryPort,
)


class GetHomeworksPagedQueryHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
    ) -> None:
        self._homework_repo = homework_repo
        self._assignee_repo = assignee_repo

    async def execute(
        self, page: int = 1, page_size: int = 20, deleted: bool = False
    ) -> tuple[list[HomeworkResponse], int]:
        homeworks, total = await self._homework_repo.get_paged(
            page=page, page_size=page_size, deleted=deleted
        )
        hw_ids = [h.id for h in homeworks if h.id is not None]
        deadlines = await self._assignee_repo.get_min_deadlines_by_homework_ids(
            hw_ids
        )
        responses = [
            HomeworkResponse.from_domain(
                h,
                deadline=(
                    deadlines.get(h.id) if h.id is not None else None
                ),
            )
            for h in homeworks
        ]
        return responses, total


__all__ = ["GetHomeworksPagedQueryHandler"]
