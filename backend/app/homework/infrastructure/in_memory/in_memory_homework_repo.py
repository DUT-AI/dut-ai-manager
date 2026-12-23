"""In-memory implementation of ``HomeworkRepositoryPort`` for tests."""

from __future__ import annotations

from app.homework.domain.homework import Homework as HomeworkEntity
from app.homework.domain.ports import HomeworkRepositoryPort


class InMemoryHomeworkRepository(HomeworkRepositoryPort):
    def __init__(self, initial_items: list[HomeworkEntity] | None = None) -> None:
        self._storage: dict[int, HomeworkEntity] = {}
        self._next_id: int = 1
        if initial_items:
            for item in initial_items:
                self._save_sync(item)

    async def add(self, homework: HomeworkEntity) -> HomeworkEntity:
        return await self.save(homework)

    async def get_all(
        self,
        deleted: bool = False,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[HomeworkEntity]:
        items = list(self._storage.values())
        start = offset or 0
        if limit is not None:
            return items[start : start + limit]
        return items[start:]

    async def get_paged(
        self, page: int = 1, page_size: int = 10, deleted: bool = False
    ) -> tuple[list[HomeworkEntity], int]:
        all_items = await self.get_all(deleted=deleted)
        total = len(all_items)
        start = (page - 1) * page_size
        end = start + page_size
        return all_items[start:end], total

    async def get_all_assigned_to_user(
        self,
        user_id: int,
        deleted: bool = False,
        search: str | None = None,
    ) -> list[HomeworkEntity]:
        items = await self.get_all(deleted=deleted)
        if search and search.strip():
            term = search.strip().lower()
            items = [h for h in items if term in h.title.lower()]
        return items

    async def get_by_id(self, homework_id: int) -> HomeworkEntity | None:
        return self._storage.get(homework_id)

    async def get_by_slug(self, slug: str) -> HomeworkEntity | None:
        target = slug.strip().lower()
        for hw in self._storage.values():
            if hw.slug and hw.slug.strip().lower() == target:
                return hw
            if hw.effective_slug and hw.effective_slug.strip().lower() == target:
                return hw
        return None

    async def create(self, homework: HomeworkEntity) -> HomeworkEntity:
        if homework.id is None:
            homework = homework.model_copy(update={"id": self._next_id})
            self._next_id += 1
        assert homework.id is not None
        self._storage[homework.id] = homework
        return homework

    async def update(self, homework: HomeworkEntity) -> HomeworkEntity | None:
        if homework.id is None or homework.id not in self._storage:
            return None
        self._storage[homework.id] = homework
        return homework

    async def save(self, homework: HomeworkEntity) -> HomeworkEntity:
        if homework.id is None or homework.id not in self._storage:
            return await self.create(homework)
        self._storage[homework.id] = homework
        return homework

    async def delete(self, homework_id: int) -> bool:
        return await self.delete_by_id(homework_id)

    async def delete_by_id(self, homework_id: int) -> bool:
        return self._storage.pop(homework_id, None) is not None

    def _save_sync(self, homework: HomeworkEntity) -> HomeworkEntity:
        if homework.id is None:
            homework = homework.model_copy(update={"id": self._next_id})
            self._next_id += 1
        assert homework.id is not None
        self._storage[homework.id] = homework
        return homework


__all__ = ["InMemoryHomeworkRepository"]
