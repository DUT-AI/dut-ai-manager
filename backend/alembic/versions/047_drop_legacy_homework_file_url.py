"""Drop legacy file_url column from homeworks table.

Revision ID: 047_drop_legacy_homework_file_url
Revises: 046_add_timezone_to_users
Create Date: 2026-12-05

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "047_drop_legacy_homework_file_url"
down_revision: str | Sequence[str] | None = "046_add_timezone_to_users"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Drop deprecated legacy MinIO file_url column from homeworks."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("homeworks")}
    if "file_url" in columns:
        op.drop_column("homeworks", "file_url")


def downgrade() -> None:
    """Restore nullable file_url column on homeworks."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("homeworks")}
    if "file_url" not in columns:
        op.add_column(
            "homeworks",
            sa.Column("file_url", sa.String(), nullable=True),
        )
