"""Convert violations and bonus_points into immutable append-only ledgers.

Revision ID: 053_violation_bonus_ledgers
Revises: 052_permission_state_machine
Create Date: 2026-12-16

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "053_violation_bonus_ledgers"
down_revision: str | Sequence[str] | None = "052_permission_state_machine"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _upgrade_violations() -> None:
    # Option B cleanup: drop soft-deleted rows that no invoice references.
    op.execute(
        """
        DELETE FROM violations v
        WHERE v.is_deleted = TRUE
          AND NOT EXISTS (
              SELECT 1
              FROM invoice_items ii
              WHERE ii.reference_id = v.id
          )
        """
    )

    op.add_column(
        "violations",
        sa.Column(
            "entry_type",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'CHARGE'"),
        ),
    )
    op.add_column(
        "violations",
        sa.Column(
            "weight_delta", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
    )
    op.add_column(
        "violations",
        sa.Column("reference_entry_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_violations_reference_entry_id",
        "violations",
        "violations",
        ["reference_entry_id"],
        ["id"],
    )
    op.add_column(
        "violations",
        sa.Column(
            "source_type",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'MANUAL'"),
        ),
    )
    op.add_column(
        "violations", sa.Column("source_id", sa.String(length=64), nullable=True)
    )

    op.execute(
        """
        UPDATE violations
        SET entry_type = 'CHARGE',
            weight_delta = 1,
            source_type = 'LEGACY_IMPORT'
        """
    )

    # Soft-deleted rows still referenced by invoices are preserved as CHARGE entries
    # and balanced with an explicit WAIVER entry, keeping SUM(weight_delta) identical
    # to the legacy "effective violation" count.
    op.execute(
        """
        INSERT INTO violations (
            user_id,
            reason,
            date,
            entry_type,
            weight_delta,
            reference_entry_id,
            source_type,
            source_id,
            created_by,
            updated_by,
            created_at,
            updated_at,
            is_deleted
        )
        SELECT
            v.user_id,
            'Auto-waived legacy soft-deleted violation referenced by invoice',
            COALESCE(v.updated_at, v.date),
            'WAIVER',
            -1,
            v.id,
            'LEGACY_WAIVER',
            NULL,
            v.updated_by,
            v.updated_by,
            COALESCE(v.updated_at, NOW()),
            COALESCE(v.updated_at, NOW()),
            FALSE
        FROM violations v
        WHERE v.is_deleted = TRUE
        """
    )

    op.create_check_constraint(
        "ck_violations_entry_type_weight_delta",
        "violations",
        "(entry_type = 'CHARGE' AND weight_delta = 1 AND reference_entry_id IS NULL) "
        "OR (entry_type = 'WAIVER' AND weight_delta = -1 "
        "AND reference_entry_id IS NOT NULL)",
    )
    op.create_index(
        "uq_violations_waiver_per_charge",
        "violations",
        ["reference_entry_id"],
        unique=True,
        postgresql_where=sa.text("entry_type = 'WAIVER'"),
    )

    op.drop_column("violations", "is_deleted")


def _downgrade_violations() -> None:
    op.add_column(
        "violations",
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute(
        """
        UPDATE violations
        SET is_deleted = TRUE
        WHERE id IN (
            SELECT reference_entry_id
            FROM violations
            WHERE entry_type = 'WAIVER'
              AND source_type = 'LEGACY_WAIVER'
              AND reference_entry_id IS NOT NULL
        )
        """
    )
    op.execute(
        """
        DELETE FROM violations
        WHERE entry_type = 'WAIVER'
          AND source_type = 'LEGACY_WAIVER'
        """
    )
    op.alter_column(
        "violations", "is_deleted", server_default=None, existing_type=sa.Boolean()
    )
    op.drop_index("uq_violations_waiver_per_charge", table_name="violations")
    op.drop_constraint(
        "ck_violations_entry_type_weight_delta", "violations", type_="check"
    )
    op.drop_constraint(
        "fk_violations_reference_entry_id", "violations", type_="foreignkey"
    )
    op.drop_column("violations", "source_id")
    op.drop_column("violations", "source_type")
    op.drop_column("violations", "reference_entry_id")
    op.drop_column("violations", "weight_delta")
    op.drop_column("violations", "entry_type")


def _upgrade_bonus_points() -> None:
    op.execute("DELETE FROM bonus_points WHERE is_deleted = TRUE")

    op.alter_column(
        "bonus_points",
        "date",
        type_=sa.DateTime(timezone=True),
        existing_type=sa.DateTime(),
        existing_nullable=False,
        postgresql_using="date AT TIME ZONE 'UTC'",
    )
    op.execute("UPDATE bonus_points SET type = 'OTHER' WHERE type IS NULL")
    op.alter_column(
        "bonus_points",
        "type",
        existing_type=sa.String(length=50),
        nullable=False,
        server_default=sa.text("'OTHER'"),
    )

    op.add_column(
        "bonus_points",
        sa.Column(
            "entry_type",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'AWARD'"),
        ),
    )
    op.add_column(
        "bonus_points",
        sa.Column("reference_entry_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_bonus_points_reference_entry_id",
        "bonus_points",
        "bonus_points",
        ["reference_entry_id"],
        ["id"],
    )
    op.add_column(
        "bonus_points",
        sa.Column(
            "source_type",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'MANUAL'"),
        ),
    )
    op.add_column(
        "bonus_points", sa.Column("source_id", sa.String(length=64), nullable=True)
    )

    op.execute(
        """
        UPDATE bonus_points
        SET entry_type = 'AWARD',
            source_type = 'LEGACY_IMPORT'
        """
    )
    op.create_index(
        "uq_bonus_points_reversal_per_award",
        "bonus_points",
        ["reference_entry_id"],
        unique=True,
        postgresql_where=sa.text("entry_type = 'REVERSAL'"),
    )

    op.drop_column("bonus_points", "is_deleted")


def _downgrade_bonus_points() -> None:
    op.add_column(
        "bonus_points",
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.alter_column(
        "bonus_points", "is_deleted", server_default=None, existing_type=sa.Boolean()
    )
    op.drop_index("uq_bonus_points_reversal_per_award", table_name="bonus_points")
    op.drop_constraint(
        "fk_bonus_points_reference_entry_id", "bonus_points", type_="foreignkey"
    )
    op.drop_column("bonus_points", "source_id")
    op.drop_column("bonus_points", "source_type")
    op.drop_column("bonus_points", "reference_entry_id")
    op.drop_column("bonus_points", "entry_type")
    op.alter_column(
        "bonus_points",
        "type",
        existing_type=sa.String(length=50),
        nullable=True,
        server_default=None,
    )
    op.alter_column(
        "bonus_points",
        "date",
        type_=sa.DateTime(),
        existing_type=sa.DateTime(timezone=True),
        existing_nullable=False,
        postgresql_using="date AT TIME ZONE 'UTC'",
    )


def upgrade() -> None:
    _upgrade_violations()
    _upgrade_bonus_points()


def downgrade() -> None:
    _downgrade_bonus_points()
    _downgrade_violations()
