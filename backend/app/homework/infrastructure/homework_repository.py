"""Async SQL repository for the ``homework`` aggregate."""

from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.domain.homework import Homework as HomeworkEntity
from app.homework.domain.ports import HomeworkRepositoryPort
from app.homework.infrastructure.model import (
    HomeworkAssigneeModel,
    HomeworkModel,
)


class HomeworkRepository(HomeworkRepositoryPort):
    """Async repository for ``homeworks`` table queries."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_all(
        self,
        deleted: bool = False,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[HomeworkEntity]:
        statement = select(HomeworkModel).order_by(
            desc(HomeworkModel.created_at), desc(HomeworkModel.id)
        )
        if offset is not None:
            statement = statement.offset(offset)
        if limit is not None:
            statement = statement.limit(limit)
        models = (await self.session.scalars(statement)).all()
        return [m.to_entity() for m in models]

    async def get_paged(
        self, page: int = 1, page_size: int = 10, deleted: bool = False
    ) -> tuple[list[HomeworkEntity], int]:
        total = int(
            await self.session.scalar(select(func.count(HomeworkModel.id))) or 0
        )
        if total == 0:
            return [], 0
        offset = max(0, (max(1, page) - 1) * max(1, page_size))
        statement = (
            select(HomeworkModel)
            .order_by(desc(HomeworkModel.created_at), desc(HomeworkModel.id))
            .offset(offset)
            .limit(page_size)
        )
        models = (await self.session.scalars(statement)).all()
        return [m.to_entity() for m in models], total

    async def get_all_assigned_to_user(
        self,
        user_id: int,
        deleted: bool = False,
        search: str | None = None,
    ) -> list[HomeworkEntity]:
        statement = (
            select(HomeworkModel)
            .join(
                HomeworkAssigneeModel,
                HomeworkModel.id == HomeworkAssigneeModel.homework_id,
            )
            .where(HomeworkAssigneeModel.user_id == user_id)
        )
        if search and search.strip():
            statement = statement.where(
                HomeworkModel.title.ilike(f"%{search.strip()}%")
            )
        statement = statement.order_by(desc(HomeworkModel.created_at))
        models = (await self.session.scalars(statement)).all()
        return [m.to_entity() for m in models]

    async def get_by_id(self, homework_id: int) -> HomeworkEntity | None:
        model = await self.session.get(HomeworkModel, homework_id)
        return model.to_entity() if model is not None else None

    async def get_by_slug(self, slug: str) -> HomeworkEntity | None:
        statement = select(HomeworkModel).where(HomeworkModel.slug == slug)
        model = (await self.session.scalars(statement)).first()
        return model.to_entity() if model is not None else None

    async def create(self, homework: HomeworkEntity) -> HomeworkEntity:
        model = HomeworkModel.from_entity(homework)
        self.session.add(model)
        await self.session.flush()
        homework.id = model.id
        homework.created_at = model.created_at
        homework.updated_at = model.updated_at
        return model.to_entity()

    async def update(self, homework: HomeworkEntity) -> HomeworkEntity | None:
        if homework.id is None:
            return None
        model = await self.session.get(HomeworkModel, homework.id)
        if model is None:
            return None
        model.title = homework.title
        model.link = homework.link
        model.slug = homework.slug
        model.deadline = homework.deadline
        model.selection_mode = homework.selection_mode
        model.requires_coding = homework.requires_coding
        model.requires_game = homework.requires_game
        model.last_synced_at = homework.last_synced_at
        await self.session.flush()
        return model.to_entity()

    async def save(self, homework: HomeworkEntity) -> HomeworkEntity:
        if homework.id is not None:
            updated = await self.update(homework)
            if updated is not None:
                return updated
        return await self.create(homework)

    async def delete(self, homework_id: int) -> bool:
        model = await self.session.get(HomeworkModel, homework_id)
        if model is None:
            return False
        await self.session.delete(model)
        await self.session.flush()
        return True

    async def delete_by_id(self, homework_id: int) -> bool:
        return await self.delete(homework_id)


__all__ = ["HomeworkRepository"]
