"""
User Repository — infrastructure layer.
"""

from typing import cast

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.rbac.infrastructure.model import RoleModel, RolePermissionModel
from app.shared.infrastructure.base_repository import BaseRepository
from app.user.domain.entity import UserEntity, UserStatus
from app.user.infrastructure.model import UserModel


class UserRepository(BaseRepository[UserModel, UserEntity]):
    def __init__(self, session: Session):
        super().__init__(session, UserModel)

    def add(self, entity: UserEntity) -> UserEntity:
        """Add user with eager loading of roles/permissions to avoid N+1."""
        model = UserModel.from_entity(entity)
        if entity.role_ids:
            roles = self.session.scalars(
                select(RoleModel).where(RoleModel.id.in_(entity.role_ids))
            ).all()
            model.roles = list(roles)
        self.session.add(model)
        self.session.flush()

        # Refresh with full details to avoid N+1 when calling to_entity()
        statement = self._get_base_query().where(UserModel.id == model.id)
        refreshed_model = self.session.scalars(statement).unique().first()

        if not refreshed_model:
            raise Exception("Failed to find user after adding")

        return refreshed_model.to_entity()

    def update(self, entity: UserEntity) -> UserEntity:
        """Update user with eager loading of roles/permissions to avoid N+1."""
        model = self.session.get(UserModel, entity.id)
        if not model:
            raise Exception("User not found")

        model.name = entity.name
        model.email = entity.email
        model.phone_number = entity.phone_number
        model.status = entity.status
        model.avatar_url = entity.avatar_url
        model.discord_id = entity.discord_id
        model.check_in_card_code = entity.check_in_card_code
        model.zalo_id = entity.zalo_id
        model.zalo_bot_id = entity.zalo_bot_id
        model.zalo_bind_code = entity.zalo_bind_code

        if entity.role_ids:
            roles = self.session.scalars(
                select(RoleModel).where(RoleModel.id.in_(entity.role_ids))
            ).all()
            model.roles = list(roles)
        else:
            model.roles = []

        self.session.flush()

        # Refresh with full details to avoid N+1 when calling to_entity()
        statement = self._get_base_query().where(UserModel.id == model.id)
        refreshed_model = cast(
            UserModel, self.session.scalars(statement).unique().first()
        )

        return refreshed_model.to_entity()

    def _get_base_query(self):
        """Query với roles và toàn bộ permission (tránh N+1 khi to_entity)."""
        return select(UserModel).options(
            selectinload(UserModel.roles)
            .selectinload(RoleModel.role_permissions)
            .selectinload(RolePermissionModel.permission)
        )

    def get_by_id(self, id: int) -> UserEntity | None:
        # Implementation in BaseRepository is too simple (no eager loading)
        statement = self._get_base_query().where(UserModel.id == id)
        model = self.session.scalars(statement).unique().first()
        return model.to_entity() if model else None

    def get_by_ids(self, ids: list[int]) -> list[UserEntity]:
        if not ids:
            return []
        statement = self._get_base_query().where(UserModel.id.in_(ids))
        models = self.session.scalars(statement).unique().all()
        return [m.to_entity() for m in models]

    def search_user(self, keyword: str) -> list[UserEntity]:
        statement = self._get_base_query().where(
            or_(
                UserModel.name.ilike(f"%{keyword}%"),
                UserModel.email.ilike(f"%{keyword}%"),
            )
        )
        models = self.session.scalars(statement).unique().all()
        return [m.to_entity() for m in models]

    def get_by_zalo_bind_code(self, bind_code: str) -> UserEntity | None:
        statement = self._get_base_query().where(UserModel.zalo_bind_code == bind_code)
        model = self.session.scalars(statement).unique().first()
        return model.to_entity() if model else None

    def get_by_check_in_card_code(self, code: str) -> UserEntity | None:
        statement = self._get_base_query().where(UserModel.check_in_card_code == code)
        model = self.session.scalars(statement).unique().first()
        return model.to_entity() if model else None

    def get_summary_by_card_code(self, code: str) -> UserEntity | None:
        """Lấy thông tin User tối giản theo mã thẻ (chỉ id, name, code) để tránh N+1 Role/Permission query."""
        stmt = (
            select(
                UserModel.id,
                UserModel.name,
                UserModel.check_in_card_code,
                UserModel.email,
                UserModel.timezone,
                UserModel.status,
            )
            .where(
                UserModel.check_in_card_code == code, UserModel.is_deleted.is_(False)
            )
            .limit(1)
        )
        row = self.session.execute(stmt).first()
        if not row:
            return None
        return UserEntity(
            id=row.id,
            name=row.name,
            email=row.email,
            timezone=row.timezone,
            check_in_card_code=row.check_in_card_code,
            status=row.status,
        )

    def get_active_users(self) -> list[UserEntity]:
        statement = self._get_base_query().where(
            UserModel.is_deleted.is_(False),
        )
        models = self.session.scalars(statement).unique().all()
        return [m.to_entity() for m in models]

    def get_paged_users(
        self,
        page: int = 1,
        page_size: int = 20,
        keyword: str | None = None,
        role: str | None = None,
        status: UserStatus | None = None,
    ) -> tuple[list[UserEntity], int]:
        """Get paginated users with eager loaded roles/permissions and total count."""

        count_stmt = select(func.count(UserModel.id)).where(
            UserModel.is_deleted.is_(False)
        )
        if keyword:
            count_stmt = count_stmt.where(
                or_(
                    UserModel.name.ilike(f"%{keyword}%"),
                    UserModel.email.ilike(f"%{keyword}%"),
                )
            )
        if status:
            count_stmt = count_stmt.where(UserModel.status == status)
        if role:
            count_stmt = count_stmt.where(UserModel.roles.any(RoleModel.name == role))

        total = self.session.scalar(count_stmt) or 0

        statement = self._get_base_query().where(UserModel.is_deleted.is_(False))
        if keyword:
            statement = statement.where(
                or_(
                    UserModel.name.ilike(f"%{keyword}%"),
                    UserModel.email.ilike(f"%{keyword}%"),
                )
            )
        if status:
            statement = statement.where(UserModel.status == status)
        if role:
            statement = statement.where(UserModel.roles.any(RoleModel.name == role))

        offset = (page - 1) * page_size
        statement = (
            statement.order_by(UserModel.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        models = self.session.scalars(statement).unique().all()
        return [m.to_entity() for m in models], total
