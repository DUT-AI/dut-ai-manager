"""US1: user lifecycle, bulk import, transactional outbox and worker chain."""

from __future__ import annotations

from sqlalchemy import select

from app.auth.infrastructure.model import AccountModel
from app.rbac.infrastructure.model import RoleModel, UserRoleModel
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.user.domain.entity import UserStatus
from app.user.infrastructure.model import UserModel
from app.utils.password import verify_password
from tests.integration.phase3.conftest import drain_outbox


def _outbox_records(session, event_type: str) -> list[OutboxEventModel]:
    return list(
        session.scalars(
            select(OutboxEventModel)
            .where(OutboxEventModel.event_type == event_type)
            .order_by(OutboxEventModel.created_at.asc())
        ).all()
    )


def test_user_crud_writes_registered_timezone_and_deactivated_events(
    client, admin_tokens, sync_session_factory
) -> None:
    response = client.post(
        "/api/v1/users",
        json={
            "name": "Alice Phase3",
            "email": "alice.phase3@example.com",
            "phone_number": "0912345678",
            "timezone": "Asia/Ho_Chi_Minh",
        },
    )
    assert response.status_code == 200, response.text
    created = response.json()["data"]
    user_id = created["id"]
    assert created["email"] == "alice.phase3@example.com"

    with sync_session_factory() as session:
        registered = _outbox_records(session, "user.user_registered.v1")
        matching = [
            row
            for row in registered
            if row.aggregate_id == str(user_id)
            and row.payload["user_id"] == user_id
            and row.payload["email"] == "alice.phase3@example.com"
        ]
        assert len(matching) == 1

    detail = client.get(f"/api/v1/users/{user_id}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["name"] == "Alice Phase3"

    updated = client.put(
        f"/api/v1/users/{user_id}",
        json={"name": "Alice Updated", "timezone": "Asia/Tokyo"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["timezone"] == "Asia/Tokyo"

    with sync_session_factory() as session:
        timezone_events = _outbox_records(
            session, "user.user_timezone_updated.v1"
        )
        assert any(
            row.aggregate_id == str(user_id)
            and row.payload["user_id"] == user_id
            and row.payload["timezone"] == "Asia/Tokyo"
            for row in timezone_events
        )

    me = client.put("/api/v1/users/me", json={"timezone": "Asia/Singapore"})
    assert me.status_code == 200, me.text
    assert me.json()["data"]["timezone"] == "Asia/Singapore"

    deactivated = client.delete(f"/api/v1/users/{user_id}")
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["data"] is True

    with sync_session_factory() as session:
        events = _outbox_records(session, "user.user_deactivated.v1")
        assert any(
            row.aggregate_id == str(user_id)
            and row.payload["user_id"] == user_id
            for row in events
        )
        user_model = session.get(UserModel, user_id)
        assert user_model is not None
        assert user_model.status == UserStatus.INACTIVE

    options = client.get("/api/v1/users/options")
    assert options.status_code == 200
    option_ids = {item["id"] for item in options.json()["data"]}
    assert user_id not in option_ids


def test_user_import_creates_users_and_outbox_events(
    client, admin_tokens, sync_session_factory
) -> None:
    csv_payload = (
        b"name,email,phone_number\n"
        b"Bulk One,bulk1.phase3@example.com,0923456789\n"
        b"Bulk Two,bulk2.phase3@example.com,\n"
        b"Bad Email,not-an-email,\n"
    )

    response = client.post(
        "/api/v1/users/import",
        files={"file": ("users.csv", csv_payload, "text/csv")},
    )
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    assert result["total"] == 3
    assert result["success_count"] == 2
    assert result["error_count"] == 1

    with sync_session_factory() as session:
        emails = set(
            session.scalars(
                select(UserModel.email).where(
                    UserModel.email.in_(
                        [
                            "bulk1.phase3@example.com",
                            "bulk2.phase3@example.com",
                        ]
                    )
                )
            ).all()
        )
        assert emails == {
            "bulk1.phase3@example.com",
            "bulk2.phase3@example.com",
        }
        events = _outbox_records(session, "user.user_registered.v1")
        event_emails = {
            row.payload["email"]
            for row in events
            if row.payload.get("email")
            in {
                "bulk1.phase3@example.com",
                "bulk2.phase3@example.com",
            }
        }
        assert event_emails == {
            "bulk1.phase3@example.com",
            "bulk2.phase3@example.com",
        }


def test_worker_provisions_default_role_and_auth_account(
    client, admin_tokens, sync_session_factory
) -> None:
    response = client.post(
        "/api/v1/users",
        json={
            "name": "Worker Target",
            "email": "worker.target@example.com",
            "phone_number": "0934567890",
        },
    )
    assert response.status_code == 200, response.text
    user_id = response.json()["data"]["id"]

    processed = drain_outbox()
    assert processed >= 2

    with sync_session_factory() as session:
        account = session.scalars(
            select(AccountModel).where(AccountModel.user_id == user_id)
        ).first()
        assert account is not None

        account_events = [
            row
            for row in _outbox_records(session, "auth.account_created.v1")
            if row.payload["user_id"] == user_id
        ]
        assert len(account_events) == 1
        temporary_password = account_events[0].payload["temporary_password"]
        assert temporary_password
        assert verify_password(temporary_password, account.hash_password)

        role_names = set(
            session.scalars(
                select(RoleModel.name)
                .join(UserRoleModel, UserRoleModel.role_id == RoleModel.id)
                .where(UserRoleModel.user_id == user_id)
            ).all()
        )
        assert "teammate" in role_names

        registered = [
            row
            for row in _outbox_records(session, "user.user_registered.v1")
            if row.payload["user_id"] == user_id
        ]
        assert registered and registered[0].status == "COMPLETED"
        assert account_events[0].status == "COMPLETED"

    # No accidental duplicate provisioning on a second worker pass.
    assert drain_outbox() == 0
    with sync_session_factory() as session:
        accounts = session.scalars(
            select(AccountModel).where(AccountModel.user_id == user_id)
        ).all()
        assert len(accounts) == 1
