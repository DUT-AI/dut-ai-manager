"""Reconcile legacy attendance statuses after 048 migration.

Revision ID: 049_reconcile_legacy_attendance
Revises: 048_refactor_meeting_attendance
Create Date: 2026-12-10

"""

from collections.abc import Sequence

from alembic import op

revision: str = "049_reconcile_legacy_attendance"
down_revision: str | Sequence[str] | None = "048_refactor_meeting_attendance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Reconcile attendance_status, check_out_at, and punctuality_status on existing rows."""
    # 1. Recover rows that have check_in_at but remained NOT_CHECKED_IN after 048
    op.execute(
        """
        UPDATE meeting_participants mp
        SET
            attendance_status = CASE
                WHEN mp.check_out_at IS NOT NULL OR m.end_time < NOW() THEN 'CHECKED_OUT'
                ELSE 'CHECKED_IN'
            END,
            check_out_at = CASE
                WHEN mp.check_out_at IS NULL AND m.end_time < NOW()
                    THEN GREATEST(m.end_time, mp.check_in_at)
                ELSE mp.check_out_at
            END,
            check_in_method = COALESCE(
                mp.check_in_method,
                CASE
                    WHEN mp.link_image IS NOT NULL THEN 'FACE'
                    ELSE 'ADMIN'
                END
            )
        FROM meetings m
        WHERE mp.meeting_id = m.id
          AND mp.is_manual_override = FALSE
          AND mp.attendance_status = 'NOT_CHECKED_IN'
          AND mp.check_in_at IS NOT NULL;
        """
    )

    # 2. Finalize CHECKED_IN rows whose meetings have already ended -> CHECKED_OUT
    op.execute(
        """
        UPDATE meeting_participants mp
        SET
            attendance_status = 'CHECKED_OUT',
            check_out_at = COALESCE(
                mp.check_out_at,
                GREATEST(m.end_time, COALESCE(mp.check_in_at, m.end_time))
            )
        FROM meetings m
        WHERE mp.meeting_id = m.id
          AND mp.is_manual_override = FALSE
          AND mp.attendance_status = 'CHECKED_IN'
          AND m.end_time < NOW();
        """
    )

    # 3. Recompute punctuality_status under the unified 5-minute grace rule
    #    for non-manual checked-in/checked-out participants.
    op.execute(
        """
        UPDATE meeting_participants mp
        SET punctuality_status = CASE
            WHEN m.require_check_in = FALSE THEN 'ON_TIME'
            WHEN mp.check_in_at IS NOT NULL
                 AND mp.check_in_at <= m.start_time + INTERVAL '5 minutes'
                THEN 'ON_TIME'
            WHEN mp.punctuality_status IN ('PENDING', 'LATE_UNEXCUSED')
                 AND mp.check_in_at IS NOT NULL THEN
                CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM permission_requests pr
                        WHERE pr.is_deleted = FALSE
                          AND pr.category = 'LATE'
                          AND pr.created_by = mp.user_id
                          AND (pr.payload ->> 'meeting_id') ~ '^[0-9]+$'
                          AND (pr.payload ->> 'meeting_id')::int = mp.meeting_id
                          AND (pr.payload ->> 'start_time') ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ]'
                          AND mp.check_in_at <= (pr.payload ->> 'start_time')::timestamptz
                    ) THEN 'LATE_EXCUSED'
                    ELSE 'LATE_UNEXCUSED'
                END
            ELSE mp.punctuality_status
        END
        FROM meetings m
        WHERE mp.meeting_id = m.id
          AND mp.is_manual_override = FALSE
          AND mp.attendance_status IN ('CHECKED_IN', 'CHECKED_OUT');
        """
    )


def downgrade() -> None:
    """Data reconciliation cannot be losslessly reverted."""
    pass
