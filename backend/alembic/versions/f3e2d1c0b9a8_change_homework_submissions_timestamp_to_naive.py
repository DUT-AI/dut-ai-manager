"""change_homework_submissions_timestamp_to_naive

Revision ID: f3e2d1c0b9a8
Revises: 235acc57f519
Create Date: 2026-10-05 15:30:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f3e2d1c0b9a8"
down_revision: str | Sequence[str] | None = "235acc57f519"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema to use naive timestamp without timezone, matching system convention.

    The ``homework_submissions`` replacement table created by ``235acc57f519`` has
    no ``created_at`` in every lineage, so each statement is resolved from the live
    schema instead of assuming the SQLModel-era columns exist.
    """
    for column in ("submitted_at", "created_at"):
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'homework_submissions'
                      AND column_name = '{column}'
                ) THEN
                    ALTER TABLE homework_submissions
                        ALTER COLUMN {column} TYPE timestamp without time zone
                        USING {column} AT TIME ZONE 'UTC';
                END IF;
            END $$;
            """
        )
    op.execute(
        """
        UPDATE homework_submissions
        SET created_at = submitted_at
        WHERE created_at IS NOT NULL
          AND created_at < submitted_at - interval '6 hours';
        """
    )


def downgrade() -> None:
    """Downgrade schema back to timestamp with timezone."""
    for column in ("submitted_at", "created_at"):
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'homework_submissions'
                      AND column_name = '{column}'
                ) THEN
                    ALTER TABLE homework_submissions
                        ALTER COLUMN {column} TYPE timestamp with time zone
                        USING {column} AT TIME ZONE 'UTC';
                END IF;
            END $$;
            """
        )
