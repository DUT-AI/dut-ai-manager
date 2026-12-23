"""Refactor meeting_participants attendance model to 2D status + check_in_method.

Revision ID: 048_refactor_meeting_attendance
Revises: 047_drop_legacy_hw_file_url
Create Date: 2026-12-10

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "048_refactor_meeting_attendance"
down_revision: str | Sequence[str] | None = "047_drop_legacy_hw_file_url"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Migrate meeting_participants from single legacy status to 2D attendance model."""
    # 1. Deduplicate (meeting_id, user_id) rows before adding unique constraint:
    #    prioritize rows with check_in_at IS NOT NULL, then highest id.
    op.execute(
        """
        DELETE FROM meeting_participants
        WHERE id IN (
            SELECT id
            FROM (
                SELECT
                    id,
                    ROW_NUMBER() OVER (
                        PARTITION BY meeting_id, user_id
                        ORDER BY
                            (CASE WHEN check_in_at IS NOT NULL THEN 0 ELSE 1 END) ASC,
                            id DESC
                    ) AS rn
                FROM meeting_participants
            ) ranked
            WHERE ranked.rn > 1
        );
        """
    )

    op.create_unique_constraint(
        "uq_meeting_participants_meeting_user",
        "meeting_participants",
        ["meeting_id", "user_id"],
    )

    # 2. Add new columns
    op.add_column(
        "meeting_participants",
        sa.Column(
            "attendance_status",
            sa.String(length=30),
            nullable=False,
            server_default="NOT_CHECKED_IN",
        ),
    )
    op.add_column(
        "meeting_participants",
        sa.Column(
            "punctuality_status",
            sa.String(length=30),
            nullable=False,
            server_default="PENDING",
        ),
    )
    op.add_column(
        "meeting_participants",
        sa.Column("check_in_method", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "meeting_participants",
        sa.Column(
            "is_manual_override",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "meeting_participants",
        sa.Column("check_out_event_id", sa.String(length=255), nullable=True),
    )

    op.create_index(
        "ix_meeting_participants_attendance_status",
        "meeting_participants",
        ["attendance_status"],
    )
    op.create_index(
        "ix_meeting_participants_punctuality_status",
        "meeting_participants",
        ["punctuality_status"],
    )
    op.create_index(
        "ix_meeting_participants_check_out_event_id",
        "meeting_participants",
        ["check_out_event_id"],
    )

    # 3. Rename client_event_id -> check_in_event_id and its index
    op.alter_column(
        "meeting_participants",
        "client_event_id",
        new_column_name="check_in_event_id",
        existing_type=sa.String(length=255),
        existing_nullable=True,
    )
    op.execute(
        """
        ALTER INDEX IF EXISTS ix_meeting_participants_client_event_id
        RENAME TO ix_meeting_participants_check_in_event_id;
        CREATE INDEX IF NOT EXISTS ix_meeting_participants_check_in_event_id
        ON meeting_participants (check_in_event_id);
        """
    )

    # 4. Backfill check_in_at when legacy status='JOINED' has NULL check_in_at
    op.execute(
        """
        UPDATE meeting_participants mp
        SET check_in_at = m.start_time
        FROM meetings m
        WHERE mp.meeting_id = m.id
          AND mp.status::text = 'JOINED'
          AND mp.check_in_at IS NULL;
        """
    )

    # 5. Backfill attendance_status, punctuality_status, check_in_method, and timestamps
    #    Legacy statuses are compared through ``::text`` because older databases
    #    created the ``participantstatus`` enum with a different label set; a label
    #    that never existed in the type simply never matches.
    op.execute(
        """
        UPDATE meeting_participants mp
        SET
            attendance_status = CASE
                WHEN mp.status::text = 'NOT_JOINED' THEN 'NOT_CHECKED_IN'
                WHEN mp.status::text = 'JOINED' THEN 'CHECKED_IN'
                WHEN mp.status::text = 'COMPLETED' THEN 'CHECKED_OUT'
                WHEN mp.status::text = 'LATE_EXCUSED' AND mp.check_in_at IS NOT NULL THEN
                    CASE
                        WHEN mp.check_out_at IS NOT NULL THEN 'CHECKED_OUT'
                        ELSE 'CHECKED_IN'
                    END
                WHEN mp.status::text = 'LATE_EXCUSED' AND mp.check_in_at IS NULL THEN
                    CASE
                        WHEN m.end_time < NOW() THEN 'ABSENT'
                        ELSE 'NOT_CHECKED_IN'
                    END
                WHEN mp.status::text = 'LATE_UNEXCUSED' THEN
                    CASE
                        WHEN mp.check_out_at IS NOT NULL THEN 'CHECKED_OUT'
                        ELSE 'CHECKED_IN'
                    END
                WHEN mp.status::text = 'ABSENT_EXCUSED' THEN
                    CASE
                        WHEN m.end_time < NOW() THEN 'ABSENT'
                        ELSE 'NOT_CHECKED_IN'
                    END
                WHEN mp.status::text = 'ABSENT_UNEXCUSED' THEN 'ABSENT'
                ELSE 'NOT_CHECKED_IN'
            END,
            punctuality_status = CASE
                WHEN mp.status::text = 'NOT_JOINED' THEN 'PENDING'
                WHEN mp.status::text = 'JOINED' THEN 'ON_TIME'
                WHEN mp.status::text = 'COMPLETED' THEN
                    CASE
                        WHEN mp.check_in_at IS NOT NULL
                             AND m.require_check_in = TRUE
                             AND mp.check_in_at > m.start_time + INTERVAL '5 minutes'
                        THEN 'LATE_UNEXCUSED'
                        ELSE 'ON_TIME'
                    END
                WHEN mp.status::text = 'LATE_EXCUSED' AND mp.check_in_at IS NOT NULL THEN 'LATE_EXCUSED'
                WHEN mp.status::text = 'LATE_EXCUSED' AND mp.check_in_at IS NULL THEN
                    CASE
                        WHEN m.end_time < NOW() THEN 'ABSENT_UNEXCUSED'
                        ELSE 'PENDING'
                    END
                WHEN mp.status::text = 'LATE_UNEXCUSED' THEN 'LATE_UNEXCUSED'
                WHEN mp.status::text = 'ABSENT_EXCUSED' THEN 'ABSENT_EXCUSED'
                WHEN mp.status::text = 'ABSENT_UNEXCUSED' THEN 'ABSENT_UNEXCUSED'
                ELSE 'PENDING'
            END,
            check_in_at = CASE
                WHEN mp.status::text IN ('ABSENT_EXCUSED', 'ABSENT_UNEXCUSED') THEN NULL
                ELSE mp.check_in_at
            END,
            check_out_at = CASE
                WHEN mp.status::text IN ('ABSENT_EXCUSED', 'ABSENT_UNEXCUSED') THEN NULL
                ELSE mp.check_out_at
            END,
            check_in_method = CASE
                WHEN mp.status::text IN ('ABSENT_EXCUSED', 'ABSENT_UNEXCUSED') THEN NULL
                WHEN mp.check_in_at IS NOT NULL AND mp.link_image IS NOT NULL THEN 'FACE'
                WHEN mp.check_in_at IS NOT NULL AND mp.link_image IS NULL THEN 'ADMIN'
                ELSE NULL
            END
        FROM meetings m
        WHERE mp.meeting_id = m.id;
        """
    )

    # 6. Drop legacy status column
    op.execute("DROP INDEX IF EXISTS ix_meeting_participants_status;")
    op.drop_column("meeting_participants", "status")


def downgrade() -> None:
    """Restore legacy single status column and client_event_id."""
    op.add_column(
        "meeting_participants",
        sa.Column(
            "status",
            sa.String(length=50),
            nullable=False,
            server_default="NOT_JOINED",
        ),
    )

    op.execute(
        """
        UPDATE meeting_participants
        SET status = CASE
            WHEN attendance_status = 'CHECKED_OUT' AND punctuality_status = 'ON_TIME' THEN 'COMPLETED'
            WHEN attendance_status = 'CHECKED_OUT' AND punctuality_status = 'LATE_EXCUSED' THEN 'LATE_EXCUSED'
            WHEN attendance_status = 'CHECKED_OUT' AND punctuality_status = 'LATE_UNEXCUSED' THEN 'LATE_UNEXCUSED'
            WHEN attendance_status = 'CHECKED_IN' AND punctuality_status = 'ON_TIME' THEN 'JOINED'
            WHEN attendance_status = 'CHECKED_IN' AND punctuality_status = 'LATE_EXCUSED' THEN 'LATE_EXCUSED'
            WHEN attendance_status = 'CHECKED_IN' AND punctuality_status = 'LATE_UNEXCUSED' THEN 'LATE_UNEXCUSED'
            WHEN punctuality_status = 'ABSENT_EXCUSED' THEN 'ABSENT_EXCUSED'
            WHEN punctuality_status = 'ABSENT_UNEXCUSED' THEN 'ABSENT_UNEXCUSED'
            ELSE 'NOT_JOINED'
        END;
        """
    )

    op.execute(
        """
        ALTER INDEX IF EXISTS ix_meeting_participants_check_in_event_id
        RENAME TO ix_meeting_participants_client_event_id;
        """
    )
    op.alter_column(
        "meeting_participants",
        "check_in_event_id",
        new_column_name="client_event_id",
        existing_type=sa.String(length=255),
        existing_nullable=True,
    )

    op.drop_index(
        "ix_meeting_participants_check_out_event_id",
        table_name="meeting_participants",
    )
    op.drop_index(
        "ix_meeting_participants_punctuality_status",
        table_name="meeting_participants",
    )
    op.drop_index(
        "ix_meeting_participants_attendance_status",
        table_name="meeting_participants",
    )

    op.drop_column("meeting_participants", "check_out_event_id")
    op.drop_column("meeting_participants", "is_manual_override")
    op.drop_column("meeting_participants", "check_in_method")
    op.drop_column("meeting_participants", "punctuality_status")
    op.drop_column("meeting_participants", "attendance_status")

    op.drop_constraint(
        "uq_meeting_participants_meeting_user",
        "meeting_participants",
        type_="unique",
    )
