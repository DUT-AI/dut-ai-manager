"""Redesign homework dual deadlines, selection mode, and fail-closed is_passed default.

Revision ID: 055_hw_redesign_deadlines_mode
Revises: 054_rbac_role_flags
Create Date: 2026-12-20

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "055_hw_redesign_deadlines_mode"
down_revision: str | Sequence[str] | None = "054_rbac_role_flags"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    homework_columns = {col["name"] for col in inspector.get_columns("homeworks")}

    if "deadline" not in homework_columns:
        op.add_column(
            "homeworks",
            sa.Column(
                "deadline",
                sa.DateTime(timezone=True),
                nullable=True,
            ),
        )

    if "homework_assignees" in existing_tables:
        op.execute(
            """
            UPDATE homeworks
            SET deadline = COALESCE(
                (
                    SELECT MIN(ha.deadline)
                    FROM homework_assignees ha
                    WHERE ha.homework_id = homeworks.id
                ),
                homeworks.created_at,
                NOW()
            )
            WHERE deadline IS NULL
            """
        )
    else:
        op.execute(
            """
            UPDATE homeworks
            SET deadline = COALESCE(homeworks.created_at, NOW())
            WHERE deadline IS NULL
            """
        )

    op.alter_column(
        "homeworks",
        "deadline",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )

    if "selection_mode" not in homework_columns:
        op.add_column(
            "homeworks",
            sa.Column(
                "selection_mode",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'ALL'"),
            ),
        )

    op.alter_column(
        "homework_submissions",
        "is_passed",
        existing_type=sa.Boolean(),
        nullable=False,
        server_default=sa.text("false"),
    )


def downgrade() -> None:
    op.alter_column(
        "homework_submissions",
        "is_passed",
        existing_type=sa.Boolean(),
        nullable=False,
        server_default=sa.text("true"),
    )
    op.drop_column("homeworks", "selection_mode")
    op.drop_column("homeworks", "deadline")
