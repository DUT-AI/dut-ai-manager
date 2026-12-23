"""Add RBAC role protection flags and preserve legacy permission scopes.

Revision ID: 054_rbac_role_flags
Revises: 053_violation_bonus_ledgers
Create Date: 2026-12-19

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "054_rbac_role_flags"
down_revision: str | Sequence[str] | None = "053_violation_bonus_ledgers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Old permission name -> new scope permission name.
PERMISSION_MAPPING: tuple[tuple[str, str, str, str, str], ...] = (
    ("permission:create", "role:create", "role", "create", "Quản lý vai trò"),
    ("permission:read", "role:read", "role", "read", "Đọc danh mục quyền và vai trò"),
    ("permission:update", "role:update", "role", "update", "Cập nhật vai trò"),
    ("permission:delete", "role:delete", "role", "delete", "Xóa vai trò"),
    (
        "meeting:create",
        "meeting:manage",
        "meeting",
        "manage",
        "Quản lý toàn bộ buổi họp và đánh giá",
    ),
    (
        "meeting:update",
        "meeting:manage",
        "meeting",
        "manage",
        "Quản lý toàn bộ buổi họp và đánh giá",
    ),
    (
        "meeting:delete",
        "meeting:manage",
        "meeting",
        "manage",
        "Quản lý toàn bộ buổi họp và đánh giá",
    ),
    (
        "homework:create",
        "homework:manage",
        "homework",
        "manage",
        "Quản lý và chấm/xem bài tập của tất cả thành viên",
    ),
    (
        "homework:update",
        "homework:manage",
        "homework",
        "manage",
        "Quản lý và chấm/xem bài tập của tất cả thành viên",
    ),
    (
        "homework:delete",
        "homework:manage",
        "homework",
        "manage",
        "Quản lý và chấm/xem bài tập của tất cả thành viên",
    ),
    (
        "duty:create",
        "duty:manage",
        "duty",
        "manage",
        "Quản lý toàn bộ lịch trực nhật và nộp hộ minh chứng",
    ),
    (
        "duty:update",
        "duty:manage",
        "duty",
        "manage",
        "Quản lý toàn bộ lịch trực nhật và nộp hộ minh chứng",
    ),
    (
        "duty:delete",
        "duty:manage",
        "duty",
        "manage",
        "Quản lý toàn bộ lịch trực nhật và nộp hộ minh chứng",
    ),
    (
        "permission_request:read",
        "permission_request:read_all",
        "permission_request",
        "read_all",
        "Xem đơn xin phép của tất cả thành viên",
    ),
    (
        "permission_request:update",
        "permission_request:manage",
        "permission_request",
        "manage",
        "Duyệt, từ chối và hủy đơn xin phép của tất cả thành viên",
    ),
    (
        "permission_request:delete",
        "permission_request:manage",
        "permission_request",
        "manage",
        "Duyệt, từ chối và hủy đơn xin phép của tất cả thành viên",
    ),
    (
        "violation:read",
        "violation:read_all",
        "violation",
        "read_all",
        "Xem sổ cái vi phạm của tất cả thành viên",
    ),
    (
        "bonus_point:read",
        "bonus_point:read_all",
        "bonus_point",
        "read_all",
        "Xem sổ cái điểm thưởng của tất cả thành viên",
    ),
    (
        "billing:read",
        "billing:read_all",
        "billing",
        "read_all",
        "Xem hóa đơn của tất cả thành viên",
    ),
    (
        "expense:read",
        "expense:read_all",
        "expense",
        "read_all",
        "Xem chi tiêu của toàn CLB",
    ),
)

NEW_SCOPE_PERMISSION_NAMES: tuple[str, ...] = (
    "meeting:manage",
    "homework:manage",
    "duty:manage",
    "permission_request:read_all",
    "permission_request:manage",
    "violation:read_all",
    "bonus_point:read_all",
    "billing:read_all",
    "expense:read_all",
)


def _upsert_permission(
    name: str,
    resource: str,
    action: str,
    description: str,
) -> None:
    op.execute(
        sa.text(
            """
            INSERT INTO permissions
                (name, description, resource, action, created_at, updated_at)
            VALUES
                (:name, :description, :resource, :action, NOW(), NOW())
            ON CONFLICT (name) DO UPDATE
            SET description = EXCLUDED.description,
                resource = EXCLUDED.resource,
                action = EXCLUDED.action,
                updated_at = NOW()
            """
        ).bindparams(
            sa.bindparam("name", name, sa.String),
            sa.bindparam("description", description, sa.String),
            sa.bindparam("resource", resource, sa.String),
            sa.bindparam("action", action, sa.String),
        )
    )


def _map_role_permissions() -> None:
    for old_name, target_name, resource, action, description in PERMISSION_MAPPING:
        _upsert_permission(target_name, resource, action, description)
        op.execute(
            sa.text(
                """
                INSERT INTO role_permissions
                    (role_id, permission_id, created_at, updated_at, is_deleted)
                SELECT DISTINCT
                    rp.role_id,
                    target.id,
                    NOW(),
                    NOW(),
                    FALSE
                FROM role_permissions rp
                JOIN permissions old_permission
                    ON old_permission.id = rp.permission_id
                JOIN permissions target
                    ON target.name = :target_name
                WHERE old_permission.name = :old_name
                  AND rp.is_deleted = FALSE
                  AND NOT EXISTS (
                      SELECT 1
                      FROM role_permissions existing
                      WHERE existing.role_id = rp.role_id
                        AND existing.permission_id = target.id
                        AND existing.is_deleted = FALSE
                  )
                """
            ).bindparams(
                sa.bindparam("target_name", target_name, sa.String),
                sa.bindparam("old_name", old_name, sa.String),
            )
        )


def upgrade() -> None:
    op.add_column(
        "roles",
        sa.Column(
            "is_system",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "roles",
        sa.Column(
            "is_superuser",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    # Backfill protection flags for legacy foundation roles.
    op.execute(
        """
        UPDATE roles
        SET is_system = TRUE,
            is_superuser = TRUE
        WHERE LOWER(name) IN ('admin', 'superadmin')
        """
    )
    op.execute(
        """
        UPDATE roles
        SET is_system = TRUE,
            is_superuser = FALSE
        WHERE LOWER(name) IN ('teammate', 'member')
        """
    )

    # Preserve legacy permission grants by mapping them to new scope permissions
    # before the catalog sync later prunes obsolete permission rows.
    _map_role_permissions()


def downgrade() -> None:
    # Remove links and new scope permission rows introduced by this migration.
    op.execute(
        """
        DELETE FROM role_permissions
        WHERE permission_id IN (
            SELECT id FROM permissions
            WHERE name IN (
                'meeting:manage',
                'homework:manage',
                'duty:manage',
                'permission_request:read_all',
                'permission_request:manage',
                'violation:read_all',
                'bonus_point:read_all',
                'billing:read_all',
                'expense:read_all'
            )
        )
        """
    )
    op.execute(
        """
        DELETE FROM permissions
        WHERE name IN (
            'meeting:manage',
            'homework:manage',
            'duty:manage',
            'permission_request:read_all',
            'permission_request:manage',
            'violation:read_all',
            'bonus_point:read_all',
            'billing:read_all',
            'expense:read_all'
        )
        """
    )
    op.drop_column("roles", "is_superuser")
    op.drop_column("roles", "is_system")
