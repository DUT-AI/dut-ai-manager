"""add_homework_submissions_table

Revision ID: 235acc57f519
Revises: 6a13dfe16856
Create Date: 2026-10-05 00:30:31.591303

This revision owns the *current* ``homework_submissions`` shape
(``user_id``/``submission_type``/``submitted_at``/``details``). Databases created
from the earlier ``2d05fabe0ea9`` revision still carried the legacy SQLModel shape
(``link``/``status``/``is_late``/``owner_id``), which the original
unconditional ``create_table`` could never get past. The legacy table is now
replaced explicitly so the chain is reproducible from an empty database.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by alembic.
revision: str = "235acc57f519"
down_revision: str | Sequence[str] | None = "6a13dfe16856"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _live_table_names() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    """Upgrade schema."""
    inspector = sa.inspect(op.get_bind())
    if "homework_submissions" in inspector.get_table_names():
        live_columns = {
            column["name"] for column in inspector.get_columns("homework_submissions")
        }
        if "user_id" not in live_columns:
            # Legacy SQLModel-era shape: replace it with the shape this revision
            # owns. Databases that already applied this revision never take this
            # branch (their table already has ``user_id``).
            op.drop_table("homework_submissions")

    if "homework_submissions" not in _live_table_names():
        op.create_table(
            "homework_submissions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("homework_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("submission_type", sa.String(length=20), nullable=False),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("is_passed", sa.Boolean(), server_default="true", nullable=False),
            sa.Column("details", sa.JSON(), server_default="{}", nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(
                ["homework_id"], ["homeworks.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    existing_indexes = {
        index["name"]
        for index in sa.inspect(op.get_bind()).get_indexes("homework_submissions")
    }
    wanted_indexes: tuple[tuple[str, list[str]], ...] = (
        (
            "idx_hw_submissions_lookup",
            ["homework_id", "user_id", "submission_type", "submitted_at"],
        ),
        (op.f("ix_homework_submissions_homework_id"), ["homework_id"]),
        (op.f("ix_homework_submissions_user_id"), ["user_id"]),
    )
    for index_name, columns in wanted_indexes:
        if index_name not in existing_indexes:
            op.create_index(index_name, "homework_submissions", columns, unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    if "homework_submissions" in _live_table_names():
        existing_indexes = {
            index["name"]
            for index in sa.inspect(op.get_bind()).get_indexes("homework_submissions")
        }
        for index_name in (
            op.f("ix_homework_submissions_user_id"),
            op.f("ix_homework_submissions_homework_id"),
            "idx_hw_submissions_lookup",
        ):
            if index_name in existing_indexes:
                op.drop_index(index_name, table_name="homework_submissions")
        op.drop_table("homework_submissions")
