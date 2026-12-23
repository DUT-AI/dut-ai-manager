"""Permission request state machine (SUBMITTED/APPROVED/REJECTED/CANCELLED).

Revision ID: 052_permission_state_machine
Revises: 051_meeting_self_roster_v2
Create Date: 2026-12-16

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "052_permission_state_machine"
down_revision: str | Sequence[str] | None = "051_meeting_self_roster_v2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "permission_requests",
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'SUBMITTED'"),
        ),
    )
    op.add_column(
        "permission_requests", sa.Column("decided_by", sa.Integer(), nullable=True)
    )
    op.add_column(
        "permission_requests",
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "permission_requests",
        sa.Column("decision_note", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "permission_requests", sa.Column("cancelled_by", sa.Integer(), nullable=True)
    )
    op.add_column(
        "permission_requests",
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "permission_requests",
        sa.Column("cancel_reason", sa.String(length=500), nullable=True),
    )
    op.create_foreign_key(
        "fk_permission_requests_decided_by_users",
        "permission_requests",
        "users",
        ["decided_by"],
        ["id"],
    )
    op.create_foreign_key(
        "fk_permission_requests_cancelled_by_users",
        "permission_requests",
        "users",
        ["cancelled_by"],
        ["id"],
    )
    op.create_index(
        "ix_permission_requests_status_category",
        "permission_requests",
        ["status", "category", sa.text("created_at DESC")],
    )

    # Zero-loss backfill of legacy soft-deleted rows into explicit states.
    op.execute(
        """
        UPDATE permission_requests
        SET status = 'APPROVED',
            decided_at = created_at,
            decision_note = 'Auto-migrated active permission request'
        WHERE is_deleted = FALSE
        """
    )
    op.execute(
        """
        UPDATE permission_requests
        SET status = 'CANCELLED',
            cancelled_at = COALESCE(updated_at, created_at),
            cancelled_by = updated_by,
            cancel_reason = 'Migrated from legacy soft-deleted state'
        WHERE is_deleted = TRUE
        """
    )

    op.drop_column("permission_requests", "is_deleted")


def downgrade() -> None:
    op.add_column(
        "permission_requests",
        sa.Column(
            "is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    op.execute(
        """
        UPDATE permission_requests
        SET is_deleted = (status = 'CANCELLED')
        """
    )
    op.alter_column(
        "permission_requests", "is_deleted", server_default=None, existing_type=sa.Boolean()
    )
    op.drop_index(
        "ix_permission_requests_status_category",
        table_name="permission_requests",
    )
    op.drop_constraint(
        "fk_permission_requests_cancelled_by_users",
        "permission_requests",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_permission_requests_decided_by_users",
        "permission_requests",
        type_="foreignkey",
    )
    op.drop_column("permission_requests", "cancel_reason")
    op.drop_column("permission_requests", "cancelled_at")
    op.drop_column("permission_requests", "cancelled_by")
    op.drop_column("permission_requests", "decision_note")
    op.drop_column("permission_requests", "decided_at")
    op.drop_column("permission_requests", "decided_by")
    op.drop_column("permission_requests", "status")
