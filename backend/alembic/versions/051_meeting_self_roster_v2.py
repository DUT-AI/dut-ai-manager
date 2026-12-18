"""Meeting self-roster v2: optimistic version + excused absence/late flags.

Revision ID: 051_meeting_self_roster_v2
Revises: 050_create_outbox_events
Create Date: 2026-12-16

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "051_meeting_self_roster_v2"
down_revision: str | Sequence[str] | None = "050_create_outbox_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "meetings",
        sa.Column(
            "version", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
    )
    op.add_column(
        "meeting_participants",
        sa.Column(
            "has_excused_absence",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "meeting_participants",
        sa.Column("excused_late_until", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_meeting_participants_seat_calc",
        "meeting_participants",
        ["meeting_id", "has_excused_absence"],
    )

    # Zero-loss backfill: participants already marked ABSENT_EXCUSED or covered by an
    # active ABSENCE permission request release their seat.
    op.execute(
        """
        UPDATE meeting_participants mp
        SET has_excused_absence = TRUE
        WHERE mp.punctuality_status = 'ABSENT_EXCUSED'
           OR EXISTS (
                SELECT 1
                FROM permission_requests pr
                WHERE pr.is_deleted = FALSE
                  AND pr.category = 'ABSENCE'
                  AND pr.created_by = mp.user_id
                  AND NULLIF(pr.payload ->> 'meeting_id', '')::integer = mp.meeting_id
           )
        """
    )

    # Zero-loss backfill: latest active LATE request defines the excused arrival time.
    op.execute(
        """
        UPDATE meeting_participants mp
        SET excused_late_until = latest.start_time
        FROM (
            SELECT DISTINCT ON (
                       pr.created_by,
                       NULLIF(pr.payload ->> 'meeting_id', '')::integer
                   )
                   pr.created_by,
                   NULLIF(pr.payload ->> 'meeting_id', '')::integer AS meeting_id,
                   NULLIF(pr.payload ->> 'start_time', '')::timestamptz AS start_time
            FROM permission_requests pr
            WHERE pr.is_deleted = FALSE
              AND pr.category = 'LATE'
              AND NULLIF(pr.payload ->> 'meeting_id', '') IS NOT NULL
              AND NULLIF(pr.payload ->> 'start_time', '') IS NOT NULL
            ORDER BY
                pr.created_by,
                NULLIF(pr.payload ->> 'meeting_id', '')::integer,
                pr.created_at DESC,
                pr.id DESC
        ) AS latest
        WHERE latest.created_by = mp.user_id
          AND latest.meeting_id = mp.meeting_id
          AND latest.start_time IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_index(
        "ix_meeting_participants_seat_calc", table_name="meeting_participants"
    )
    op.drop_column("meeting_participants", "excused_late_until")
    op.drop_column("meeting_participants", "has_excused_absence")
    op.drop_column("meetings", "version")
