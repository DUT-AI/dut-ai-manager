"""Add violation_penalty_points column to monthly_user_stats.

Revision ID: 056_add_violation_penalty_points_to_monthly_stats
Revises: 055_hw_redesign_deadlines_mode
Create Date: 2026-12-21

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "056_add_violation_penalty_points_to_monthly_stats"
down_revision: str | Sequence[str] | None = "055_hw_redesign_deadlines_mode"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "monthly_user_stats",
        sa.Column(
            "violation_penalty_points",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.execute(
        """
        UPDATE monthly_user_stats
        SET violation_penalty_points = (2 * late_count) + (5 * absent_count)
        WHERE violation_penalty_points = 0
          AND (late_count > 0 OR absent_count > 0)
        """
    )


def downgrade() -> None:
    op.drop_column("monthly_user_stats", "violation_penalty_points")
