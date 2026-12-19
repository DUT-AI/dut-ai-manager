"""add_homework_submissions_table

Revision ID: 235acc57f519
Revises: 6a13dfe16856
Create Date: 2026-10-05 00:30:31.591303

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "235acc57f519"
down_revision: str | Sequence[str] | None = "6a13dfe16856"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema.

    ``homework_submissions`` can already exist on databases that were created
    from the ORM metadata before this revision was authored, so table and index
    creation are made conditional on the live schema.
    """
    inspector = sa.inspect(op.get_bind())
    if "homework_submissions" in inspector.get_table_names():
        live_columns = {
            column["name"]
            for column in inspector.get_columns("homework_submissions")
        }
        if "user_id" not in live_columns:
            # Legacy SQLModel-era submissions table (``link``/``status``/``owner_id``
            # shape). This revision owns the replacement shape, so the old table is
            # parked under an explicit name instead of being dropped. Databases that
            # already migrated past this revision never take this branch.
            for legacy_index in inspector.get_indexes("homework_submissions"):
                index_name = legacy_index["name"]
                if index_name and not index_name.endswith("_pkey"):
                    op.drop_index(index_name, table_name="homework_submissions")
            op.rename_table(
                "homework_submissions", "homework_submissions_legacy_pre_235acc57f519"
            )
    if "homework_submissions" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "homework_submissions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("homework_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("submission_type", sa.String(length=20), nullable=False),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("is_passed", sa.Boolean(), server_default="true", nullable=False),
            sa.Column("details", sa.JSON(), server_default="{}", nullable=True),
            sa.ForeignKeyConstraint(
                ["homework_id"], ["homeworks.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    live_columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("homework_submissions")
    }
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
        if index_name in existing_indexes:
            continue
        if not set(columns) <= live_columns:
            # The legacy submissions table has a different shape; later revisions
            # add the columns and their indexes.
            continue
        op.create_index(index_name, "homework_submissions", columns, unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    inspector = sa.inspect(op.get_bind())
    if "homework_submissions" in inspector.get_table_names():
        existing_indexes = {
            index["name"]
            for index in sa.inspect(op.get_bind()).get_indexes(
                "homework_submissions"
            )
        }
        for index_name in (
            op.f("ix_homework_submissions_user_id"),
            op.f("ix_homework_submissions_homework_id"),
            "idx_hw_submissions_lookup",
        ):
            if index_name in existing_indexes:
                op.drop_index(index_name, table_name="homework_submissions")
        op.drop_table("homework_submissions")
