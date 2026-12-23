from abc import ABC, abstractmethod

from app.homework.domain.homework import Homework as HomeworkEntity


class HomeworkRepositoryPort(ABC):
    """Cổng giao tiếp trừu tượng lưu trữ và truy xuất thông tin bài tập (Homework)."""

    @abstractmethod
    async def get_all(
        self,
        deleted: bool = False,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[HomeworkEntity]:
        """Lấy toàn bộ danh sách bài tập (có hỗ trợ limit/offset tùy chọn)."""
        ...

    @abstractmethod
    async def get_paged(
        self, page: int = 1, page_size: int = 10, deleted: bool = False
    ) -> tuple[list[HomeworkEntity], int]:
        """Lấy danh sách bài tập phân trang kèm tổng số lượng."""
        ...

    @abstractmethod
    async def get_all_assigned_to_user(
        self,
        user_id: int,
        deleted: bool = False,
        search: str | None = None,
    ) -> list[HomeworkEntity]:
        """Lấy toàn bộ danh sách bài tập được giao cho một học viên."""
        ...

    @abstractmethod
    async def get_by_id(self, homework_id: int) -> HomeworkEntity | None:
        """Tìm bài tập theo ID."""
        ...

    @abstractmethod
    async def get_by_slug(self, slug: str) -> HomeworkEntity | None:
        """Tìm bài tập theo slug."""
        ...

    @abstractmethod
    async def create(self, homework: HomeworkEntity) -> HomeworkEntity:
        """Tạo mới một bài tập."""
        ...

    @abstractmethod
    async def update(self, homework: HomeworkEntity) -> HomeworkEntity | None:
        """Cập nhật thông tin bài tập."""
        ...

    @abstractmethod
    async def save(self, homework: HomeworkEntity) -> HomeworkEntity:
        """Lưu hoặc cập nhật bài tập (Upsert)."""
        ...

    @abstractmethod
    async def delete(self, homework_id: int) -> bool:
        """Xóa vĩnh viễn bài tập."""
        ...

    @abstractmethod
    async def delete_by_id(self, homework_id: int) -> bool:
        """Xóa vĩnh viễn bài tập khỏi cơ sở dữ liệu."""
        ...


__all__ = ["HomeworkRepositoryPort"]
