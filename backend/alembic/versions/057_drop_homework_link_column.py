"""Drop redundant link column from homeworks table (slug is SSOT).

Revision ID: 057_drop_homework_link_column
Revises: 056_violation_penalty_points
Create Date: 2026-12-23

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "057_drop_homework_link_column"
down_revision: str | Sequence[str] | None = "056_violation_penalty_points"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Safety backfill: preserve slug from legacy link before dropping column
    op.get_bind().exec_driver_sql(
        """
        UPDATE homeworks
        SET slug = substring(link FROM '/(?:lessons|homeworks|game)/([^/?#]+)')
        WHERE (slug IS NULL OR btrim(slug) = '')
          AND link IS NOT NULL
          AND btrim(link) != ''
        """
    )
    op.drop_column("homeworks", "link")


def downgrade() -> None:
    op.add_column(
        "homeworks",
        sa.Column("link", sa.String(length=500), nullable=True),
    )
