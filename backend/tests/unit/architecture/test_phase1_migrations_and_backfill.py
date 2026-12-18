"""Phase 1 Alembic chain (050 -> 053) upgrade / zero-loss backfill / downgrade.

The database test builds an isolated throw-away PostgreSQL database from the
current SQLAlchemy metadata (which still represents the pre-Phase-1 schema at
revision ``049``), seeds representative legacy rows, runs the real Alembic CLI to
``053`` and then downgrades back to ``049``.

It is skipped automatically when the configured PostgreSQL server is unreachable.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url

# Import every business ORM model so ``Base.metadata`` represents the revision
# ``049`` schema. ``app.main`` no longer imports business providers (Phase 2), so
# this test must register the models explicitly (same list as ``alembic/env.py``).
import app.auth.infrastructure.model  # noqa: F401
import app.billing.infrastructure.model  # noqa: F401
import app.bonus_point.infrastructure.model  # noqa: F401
import app.chatbot.infrastructure.models  # noqa: F401
import app.duty.infrastructure.model  # noqa: F401
import app.expense.infrastructure.model  # noqa: F401
import app.homework.infrastructure.model  # noqa: F401
import app.meeting.infrastructure.model  # noqa: F401
import app.permission_request.infrastructure.model  # noqa: F401
import app.rbac.infrastructure.model  # noqa: F401
import app.reminder.infrastructure.model  # noqa: F401
import app.team.infrastructure.model  # noqa: F401
import app.user.infrastructure.model  # noqa: F401
import app.user.infrastructure.monthly_stats_model  # noqa: F401
import app.violation.infrastructure.model  # noqa: F401
from app.core.config import settings
from app.shared.infrastructure.base_model import Base

BACKEND_ROOT = Path(__file__).resolve().parents[3]
ALEMBIC_VERSIONS_DIR = BACKEND_ROOT / "alembic" / "versions"

PHASE1_REVISIONS: tuple[str, ...] = (
    "050_create_outbox_events",
    "051_meeting_self_roster_v2",
    "052_permission_state_machine",
    "053_violation_bonus_ledgers",
)

EXPECTED_CHAIN: dict[str, str] = {
    "050_create_outbox_events": "049_reconcile_legacy_attendance",
    "051_meeting_self_roster_v2": "050_create_outbox_events",
    "052_permission_state_machine": "051_meeting_self_roster_v2",
    "053_violation_bonus_ledgers": "052_permission_state_machine",
}

ALEMBIC_MAX_VERSION_LENGTH = 32


def _read_revision_metadata(filename: str) -> tuple[str, str]:
    source = (ALEMBIC_VERSIONS_DIR / filename).read_text(encoding="utf-8")
    revision = re.search(r'^revision:\s*str\s*=\s*"([^"]+)"', source, re.MULTILINE)
    down_revision = re.search(
        r'^down_revision:[^=\n]*=\s*"([^"]+)"', source, re.MULTILINE
    )
    assert revision is not None, f"Missing revision in {filename}"
    assert down_revision is not None, f"Missing down_revision in {filename}"
    return revision.group(1), down_revision.group(1)


def test_revision_ids_fit_alembic_version_column() -> None:
    for filename in (f"{revision}.py" for revision in PHASE1_REVISIONS):
        revision, _ = _read_revision_metadata(filename)
        assert len(revision) <= ALEMBIC_MAX_VERSION_LENGTH, (
            f"Revision '{revision}' exceeds {ALEMBIC_MAX_VERSION_LENGTH} characters"
        )


def test_revision_chain_is_linear() -> None:
    chain: dict[str, str] = {}
    for revision in PHASE1_REVISIONS:
        actual_revision, down_revision = _read_revision_metadata(f"{revision}.py")
        assert actual_revision == revision
        chain[actual_revision] = down_revision

    assert chain == EXPECTED_CHAIN
    start = EXPECTED_CHAIN[PHASE1_REVISIONS[0]]
    assert start == "049_reconcile_legacy_attendance"


def _admin_engine(base_url: URL) -> Engine:
    return create_engine(
        base_url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 10},
    )


def _alembic_binary() -> Path:
    binary = Path(sys.executable).with_name("alembic")
    if not binary.is_file():
        pytest.skip(f"Alembic CLI not found at {binary}")
    return binary


def _run_alembic(env: dict[str, str], *args: str) -> None:
    result = subprocess.run(
        [str(_alembic_binary()), *args],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert result.returncode == 0, (
        f"Alembic {' '.join(args)} failed:\n{result.stdout[-2000:]}\n"
        f"{result.stderr[-4000:]}"
    )


class _MeetingParticipantSeed:
    def __init__(self, user_key: str, meeting_key: str, punctuality: str) -> None:
        self.user_key = user_key
        self.meeting_key = meeting_key
        self.punctuality = punctuality


def _seed_legacy_dataset(connection) -> dict[str, int]:
    """Insert representative legacy rows covering every migration branch."""

    ids: dict[str, int] = {}

    for user_key in ("u1", "u2", "u3", "u4"):
        ids[user_key] = connection.execute(
            text(
                "INSERT INTO users (name, email, status, is_deleted, created_at, updated_at) "
                "VALUES (:name, :email, 'ACTIVE', FALSE, NOW(), NOW()) RETURNING id"
            ),
            {"name": user_key, "email": f"{user_key}@example.com"},
        ).scalar_one()

    for meeting_key in ("m1", "m2"):
        ids[meeting_key] = connection.execute(
            text(
                """
                INSERT INTO meetings
                    (title, start_time, end_time, require_check_in,
                     enable_evaluation, created_at, updated_at, created_by)
                VALUES
                    (:title, :start_time, :end_time, TRUE, FALSE, NOW(), NOW(), :created_by)
                RETURNING id
                """
            ),
            {
                "title": meeting_key,
                "start_time": datetime(2026, 1, 1, 9, tzinfo=UTC),
                "end_time": datetime(2026, 1, 1, 11, tzinfo=UTC),
                "created_by": ids["u1"],
            },
        ).scalar_one()

    participant_seed = (
        _MeetingParticipantSeed("u1", "m1", "PENDING"),
        _MeetingParticipantSeed("u2", "m1", "PENDING"),
        _MeetingParticipantSeed("u3", "m1", "PENDING"),
        _MeetingParticipantSeed("u4", "m1", "ABSENT_EXCUSED"),
        _MeetingParticipantSeed("u1", "m2", "PENDING"),
    )
    for participant in participant_seed:
        connection.execute(
            text(
                """
                INSERT INTO meeting_participants
                    (meeting_id, user_id, role, attendance_status, punctuality_status,
                     is_manual_override, created_at, updated_at)
                VALUES
                    (:meeting_id, :user_id, 'TRAINEE', 'NOT_CHECKED_IN', :punctuality,
                     FALSE, NOW(), NOW())
                """
            ),
            {
                "meeting_id": ids[participant.meeting_key],
                "user_id": ids[participant.user_key],
                "punctuality": participant.punctuality,
            },
        )

    def insert_permission(
        category: str,
        user_key: str,
        meeting_key: str,
        *,
        is_deleted: bool,
        start_time: str | None = None,
    ) -> int:
        payload: dict[str, str | int] = {
            "category": category,
            "meeting_id": ids[meeting_key],
        }
        if start_time is not None:
            payload["start_time"] = start_time
        return connection.execute(
            text(
                """
                INSERT INTO permission_requests
                    (category, note, payload, created_by, updated_by,
                     is_deleted, created_at, updated_at)
                VALUES
                    (:category, 'legacy', CAST(:payload AS json), :created_by, :created_by,
                     :is_deleted, NOW(), NOW())
                RETURNING id
                """
            ),
            {
                "category": category,
                "payload": json.dumps(payload),
                "created_by": ids[user_key],
                "is_deleted": is_deleted,
            },
        ).scalar_one()

    ids["absence_m1"] = insert_permission(
        "ABSENCE", "u1", "m1", is_deleted=False
    )
    insert_permission(
        "LATE",
        "u2",
        "m1",
        is_deleted=False,
        start_time="2026-01-01T10:15:00+07:00",
    )
    insert_permission("ABSENCE", "u3", "m1", is_deleted=True)
    insert_permission(
        "LATE",
        "u1",
        "m2",
        is_deleted=True,
        start_time="2026-01-02T10:00:00+07:00",
    )
    insert_permission("ABSENCE", "u4", "m1", is_deleted=False)

    def insert_violation(
        user_key: str, reason: str, *, is_deleted: bool
    ) -> int:
        return connection.execute(
            text(
                """
                INSERT INTO violations
                    (reason, date, user_id, is_deleted, created_at, updated_at)
                VALUES
                    (:reason, NOW(), :user_id, :is_deleted, NOW(), NOW())
                RETURNING id
                """
            ),
            {
                "reason": reason,
                "user_id": ids[user_key],
                "is_deleted": is_deleted,
            },
        ).scalar_one()

    ids["violation_active_u1"] = insert_violation(
        "u1", "active-u1", is_deleted=False
    )
    ids["violation_deleted_clean"] = insert_violation(
        "u1", "deleted-clean", is_deleted=True
    )
    ids["violation_deleted_invoiced_u2"] = insert_violation(
        "u2", "deleted-invoiced-u2", is_deleted=True
    )
    ids["violation_active_u2"] = insert_violation(
        "u2", "active-u2", is_deleted=False
    )
    ids["violation_deleted_invoiced_u3"] = insert_violation(
        "u3", "deleted-invoiced-u3", is_deleted=True
    )

    invoice_id = connection.execute(
        text(
            """
            INSERT INTO invoices
                (user_id, amount, status, reference_code, payment_method,
                 billing_period, fund_code, is_deleted, created_at, updated_at)
            VALUES
                (:user_id, 100, 'PAID', 'RC-PHASE1', 'CASH', :billing_period,
                 'DUT_AI', FALSE, NOW(), NOW())
            RETURNING id
            """
        ),
        {"user_id": ids["u2"], "billing_period": date(2026, 1, 1)},
    ).scalar_one()

    for violation_key in (
        "violation_deleted_invoiced_u2",
        "violation_deleted_invoiced_u3",
    ):
        connection.execute(
            text(
                """
                INSERT INTO invoice_items
                    (invoice_id, item_type, reference_id, amount, created_at, updated_at)
                VALUES
                    (:invoice_id, 'VIOLATION', :reference_id, 10, NOW(), NOW())
                """
            ),
            {"invoice_id": invoice_id, "reference_id": ids[violation_key]},
        )

    bonus_seed = (
        ("u1", 10, None, False),
        ("u1", 5, "ACTIVITY", False),
        ("u2", 20, "ACTIVITY", True),
        ("u2", 7, "ACTIVITY", False),
    )
    for index, (user_key, points, bonus_type, is_deleted) in enumerate(bonus_seed):
        bonus_id = connection.execute(
            text(
                """
                INSERT INTO bonus_points
                    (points, reason, date, type, user_id, is_deleted, created_at, updated_at)
                VALUES
                    (:points, :reason, :date, :type, :user_id, :is_deleted, NOW(), NOW())
                RETURNING id
                """
            ),
            {
                "points": points,
                "reason": f"bonus-{index}",
                "date": datetime(2026, 1, 1),
                "type": bonus_type,
                "user_id": ids[user_key],
                "is_deleted": is_deleted,
            },
        ).scalar_one()
        if is_deleted:
            ids["bonus_deleted"] = bonus_id

    return ids


def _occupancy_before(connection) -> dict[int, int]:
    rows = connection.execute(
        text(
            """
            SELECT m.id, COUNT(mp.id)
            FROM meetings m
            LEFT JOIN meeting_participants mp
                   ON mp.meeting_id = m.id
                  AND mp.punctuality_status <> 'ABSENT_EXCUSED'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM permission_requests pr
                      WHERE pr.is_deleted = FALSE
                        AND pr.category = 'ABSENCE'
                        AND pr.created_by = mp.user_id
                        AND NULLIF(pr.payload ->> 'meeting_id', '')::integer = mp.meeting_id
                  )
            GROUP BY m.id
            ORDER BY m.id
            """
        )
    ).all()
    return {row[0]: row[1] for row in rows}


def _occupancy_after(connection) -> dict[int, int]:
    rows = connection.execute(
        text(
            """
            SELECT m.id, COUNT(mp.id)
            FROM meetings m
            LEFT JOIN meeting_participants mp
                   ON mp.meeting_id = m.id
                  AND mp.has_excused_absence = FALSE
            GROUP BY m.id
            ORDER BY m.id
            """
        )
    ).all()
    return {row[0]: row[1] for row in rows}


def _violation_balance_before(connection) -> dict[int, int]:
    rows = connection.execute(
        text(
            """
            SELECT u.id, COALESCE(counts.total, 0)
            FROM users u
            LEFT JOIN (
                SELECT user_id, COUNT(*) AS total
                FROM violations
                WHERE is_deleted = FALSE
                GROUP BY user_id
            ) AS counts ON counts.user_id = u.id
            ORDER BY u.id
            """
        )
    ).all()
    return {row[0]: row[1] for row in rows}


def _violation_balance_after(connection) -> dict[int, int]:
    rows = connection.execute(
        text(
            """
            SELECT u.id, COALESCE(counts.total, 0)
            FROM users u
            LEFT JOIN (
                SELECT user_id, SUM(weight_delta) AS total
                FROM violations
                GROUP BY user_id
            ) AS counts ON counts.user_id = u.id
            ORDER BY u.id
            """
        )
    ).all()
    return {row[0]: row[1] for row in rows}


def _bonus_balance_before(connection) -> dict[int, int]:
    rows = connection.execute(
        text(
            """
            SELECT u.id, COALESCE(counts.total, 0)
            FROM users u
            LEFT JOIN (
                SELECT user_id, SUM(points) AS total
                FROM bonus_points
                WHERE is_deleted = FALSE
                GROUP BY user_id
            ) AS counts ON counts.user_id = u.id
            ORDER BY u.id
            """
        )
    ).all()
    return {row[0]: row[1] for row in rows}


def _bonus_balance_after(connection) -> dict[int, int]:
    rows = connection.execute(
        text(
            """
            SELECT u.id, COALESCE(counts.total, 0)
            FROM users u
            LEFT JOIN (
                SELECT user_id, SUM(points) AS total
                FROM bonus_points
                GROUP BY user_id
            ) AS counts ON counts.user_id = u.id
            ORDER BY u.id
            """
        )
    ).all()
    return {row[0]: row[1] for row in rows}


def _invoice_references(connection) -> dict[int, int]:
    rows = connection.execute(
        text(
            """
            SELECT id, reference_id
            FROM invoice_items
            WHERE reference_id IS NOT NULL
            ORDER BY id
            """
        )
    ).all()
    return {row[0]: row[1] for row in rows}


@pytest.fixture
def isolated_database() -> Iterator[tuple[Engine, str]]:
    base_url = make_url(str(settings.SQLALCHEMY_DATABASE_URI))
    database_name = f"phase1_test_{uuid.uuid4().hex[:12]}"
    admin_engine = _admin_engine(base_url)

    try:
        with admin_engine.connect() as connection:
            connection.execute(
                text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
            )
            connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    except Exception as exc:  # pragma: no cover - environment dependent
        admin_engine.dispose()
        pytest.skip(f"PostgreSQL server unavailable: {exc}")

    engine = create_engine(base_url.set(database=database_name))
    try:
        yield engine, database_name
    finally:
        engine.dispose()
        with admin_engine.connect() as connection:
            connection.execute(
                text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
            )
        admin_engine.dispose()


def test_phase1_upgrade_backfill_and_downgrade(
    isolated_database: tuple[Engine, str],
) -> None:
    engine, database_name = isolated_database

    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        # Phase 4 ORM models mirror the schema head (053), while this fixture
        # seeds a revision-049 legacy database. Strip the columns introduced by
        # migration 051 so the real Alembic upgrade can add them back cleanly.
        connection.execute(text("ALTER TABLE meetings DROP COLUMN version"))
        connection.execute(
            text("ALTER TABLE meeting_participants DROP COLUMN has_excused_absence")
        )
        connection.execute(
            text("ALTER TABLE meeting_participants DROP COLUMN excused_late_until")
        )
        # Phase 5 models mirror schema head 052/053; strip those columns and
        # restore legacy soft-delete flags so the seeded rows match revision 049.
        connection.execute(
            text(
                "ALTER TABLE permission_requests "
                "ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT FALSE"
            )
        )
        for column in (
            "status",
            "decided_by",
            "decided_at",
            "decision_note",
            "cancelled_by",
            "cancelled_at",
            "cancel_reason",
        ):
            connection.execute(
                text(f"ALTER TABLE permission_requests DROP COLUMN {column}")
            )
        connection.execute(
            text(
                "ALTER TABLE violations "
                "ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT FALSE"
            )
        )
        for column in (
            "entry_type",
            "weight_delta",
            "reference_entry_id",
            "source_type",
            "source_id",
        ):
            connection.execute(
                text(f"ALTER TABLE violations DROP COLUMN {column}")
            )
        connection.execute(
            text(
                "ALTER TABLE bonus_points "
                "ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT FALSE"
            )
        )
        for column in (
            "entry_type",
            "reference_entry_id",
            "source_type",
            "source_id",
        ):
            connection.execute(
                text(f"ALTER TABLE bonus_points DROP COLUMN {column}")
            )
        connection.execute(
            text(
                "ALTER TABLE bonus_points ALTER COLUMN date "
                "TYPE TIMESTAMP WITHOUT TIME ZONE "
                "USING date AT TIME ZONE 'UTC'"
            )
        )
        connection.execute(
            text("ALTER TABLE bonus_points ALTER COLUMN type DROP NOT NULL")
        )
        connection.execute(
            text("ALTER TABLE bonus_points ALTER COLUMN type DROP DEFAULT")
        )
        # The outbox table is created by migration 050 itself (and its ORM model
        # is now registered in metadata by the Phase 2 shared providers).
        connection.execute(text("DROP TABLE IF EXISTS outbox_events CASCADE"))
        connection.execute(
            text(
                "CREATE TABLE alembic_version "
                "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO alembic_version (version_num) "
                "VALUES ('049_reconcile_legacy_attendance')"
            )
        )
        ids = _seed_legacy_dataset(connection)

    with engine.connect() as connection:
        occupancy_before = _occupancy_before(connection)
        violation_before = _violation_balance_before(connection)
        bonus_before = _bonus_balance_before(connection)
        active_permissions_before = connection.execute(
            text(
                "SELECT COUNT(*) FROM permission_requests WHERE is_deleted = FALSE"
            )
        ).scalar_one()
        references_before = _invoice_references(connection)

    env = {
        **os.environ,
        "ENVIRONMENT": "local",
        "POSTGRES_DEV_DB": database_name,
    }
    _run_alembic(env, "upgrade", PHASE1_REVISIONS[-1])

    with engine.connect() as connection:
        # 1. Meeting seat calculation is self-contained after the backfill.
        assert _occupancy_after(connection) == occupancy_before

        participants = connection.execute(
            text(
                """
                SELECT user_id, meeting_id, has_excused_absence, excused_late_until
                FROM meeting_participants
                ORDER BY id
                """
            )
        ).all()
        flags = {
            (row[0], row[1]): (row[2], row[3])
            for row in participants
        }
        assert flags[(ids["u1"], ids["m1"])][0] is True
        assert flags[(ids["u4"], ids["m1"])][0] is True
        assert flags[(ids["u2"], ids["m1"])][0] is False
        assert flags[(ids["u3"], ids["m1"])][0] is False
        assert flags[(ids["u2"], ids["m1"])][1] == datetime(
            2026, 1, 1, 3, 15, tzinfo=UTC
        )
        assert flags[(ids["u1"], ids["m2"])][1] is None

        # 2. Permission requests moved to the explicit state machine.
        statuses = connection.execute(
            text(
                "SELECT id, status, cancelled_at IS NOT NULL "
                "FROM permission_requests ORDER BY id"
            )
        ).all()
        approved_count = sum(1 for row in statuses if row[1] == "APPROVED")
        cancelled_count = sum(1 for row in statuses if row[1] == "CANCELLED")
        assert approved_count == active_permissions_before
        assert cancelled_count == len(statuses) - approved_count
        assert all(row[2] for row in statuses if row[1] == "CANCELLED")

        # 3. Violation ledger: clean soft-deleted rows are gone, invoiced rows are
        #    kept as CHARGE + balanced WAIVER, and per-user balances are identical.
        assert _violation_balance_after(connection) == violation_before
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM violations WHERE id = :id"),
                {"id": ids["violation_deleted_clean"]},
            ).scalar_one()
            == 0
        )
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM violations WHERE id = :id"),
                {"id": ids["violation_deleted_invoiced_u2"]},
            ).scalar_one()
            == 1
        )
        waiver_count = connection.execute(
            text(
                "SELECT COUNT(*) FROM violations "
                "WHERE entry_type = 'WAIVER' AND weight_delta = -1 "
                "AND source_type = 'LEGACY_WAIVER'"
            )
        ).scalar_one()
        assert waiver_count == 2
        references_after = _invoice_references(connection)
        assert references_after == references_before
        assert all(
            connection.execute(
                text("SELECT COUNT(*) FROM violations WHERE id = :id"),
                {"id": reference_id},
            ).scalar_one()
            == 1
            for reference_id in references_after.values()
        )

        # 4. Bonus ledger: soft-deleted rows are purged, totals stay identical.
        assert _bonus_balance_after(connection) == bonus_before
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM bonus_points WHERE id = :id"),
                {"id": ids["bonus_deleted"]},
            ).scalar_one()
            == 0
        )
        assert (
            connection.execute(
                text(
                    "SELECT COUNT(*) FROM bonus_points WHERE type IS NULL OR type = ''"
                )
            ).scalar_one()
            == 0
        )

        # 5. New schema objects exist and legacy soft-delete columns are gone.
        outbox_indexes = {
            row[0]
            for row in connection.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'outbox_events'")
            )
        }
        assert {
            "ix_outbox_events_poll",
            "ix_outbox_events_aggregate",
            "ix_outbox_events_dead_letter",
        } <= outbox_indexes
        remaining_soft_delete_columns = connection.execute(
            text(
                """
                SELECT COUNT(*)
                FROM information_schema.columns
                WHERE table_name IN
                    ('permission_requests', 'violations', 'bonus_points')
                  AND column_name = 'is_deleted'
                """
            )
        ).scalar_one()
        assert remaining_soft_delete_columns == 0

    _run_alembic(env, "downgrade", "049_reconcile_legacy_attendance")

    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "049_reconcile_legacy_attendance"
        )
        restored = connection.execute(
            text(
                """
                SELECT table_name, column_name
                FROM information_schema.columns
                WHERE table_name IN
                    ('permission_requests', 'violations', 'bonus_points',
                     'meetings', 'meeting_participants')
                  AND column_name IN
                    ('is_deleted', 'status', 'version', 'has_excused_absence',
                     'excused_late_until', 'entry_type', 'reference_entry_id')
                """
            )
        ).all()
        restored_columns = {(row[0], row[1]) for row in restored}
        for table in ("permission_requests", "violations", "bonus_points"):
            assert (table, "is_deleted") in restored_columns
        for removed in (
            ("permission_requests", "status"),
            ("meetings", "version"),
            ("meeting_participants", "has_excused_absence"),
            ("meeting_participants", "excused_late_until"),
            ("violations", "entry_type"),
            ("violations", "reference_entry_id"),
            ("bonus_points", "entry_type"),
            ("bonus_points", "reference_entry_id"),
        ):
            assert removed not in restored_columns
