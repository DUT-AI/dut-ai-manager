"""Add timezone column to users table.

Revision ID: 046_add_timezone_to_users
Revises: 045_merge_hw_fund_duty_heads
Create Date: 2026-12-03

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "046_add_timezone_to_users"
down_revision: str | Sequence[str] | None = "045_merge_hw_fund_duty_heads"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add non-nullable timezone column with Asia/Ho_Chi_Minh default."""
    op.add_column(
        "users",
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'Asia/Ho_Chi_Minh'"),
        ),
    )


def downgrade() -> None:
    """Remove timezone column from users table."""
    op.drop_column("users", "timezone")
