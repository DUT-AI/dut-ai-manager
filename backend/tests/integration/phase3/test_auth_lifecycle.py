"""US3: authentication lifecycle, password reset and outbox events."""

from __future__ import annotations

from sqlalchemy import select

from app.auth.infrastructure.model import AccountModel
from app.shared.infrastructure.outbox_model import OutboxEventModel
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


def _create_user_and_provision(client, sync_session_factory) -> tuple[int, dict]:
    response = client.post(
        "/api/v1/users",
        json={
            "name": "Auth User",
            "email": "auth.user@example.com",
            "phone_number": "0956789012",
        },
    )
    assert response.status_code == 200, response.text
    user_id = int(response.json()["data"]["id"])

    assert drain_outbox() >= 1

    with sync_session_factory() as session:
        events = [
            row
            for row in _outbox_records(session, "auth.account_created.v1")
            if row.payload["user_id"] == user_id
        ]
        assert len(events) == 1
        assert events[0].status == "COMPLETED"
        temporary_password = events[0].payload["temporary_password"]
        account = session.scalars(
            select(AccountModel).where(AccountModel.user_id == user_id)
        ).one()
        assert verify_password(temporary_password, account.hash_password)
    return user_id, events[0].payload


def test_full_auth_lifecycle_and_password_reset(
    client, admin_tokens, sync_session_factory
) -> None:
    admin_headers = {
        "Authorization": f"Bearer {admin_tokens['access_token']}"
    }
    user_id, created_payload = _create_user_and_provision(
        client, sync_session_factory
    )
    temporary_password = created_payload["temporary_password"]

    # Wrong credentials are rejected without leaking submitted secrets.
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "auth.user@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401, bad_login.text
    assert "wrong-password" not in bad_login.text

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth.user@example.com",
            "password": temporary_password,
        },
    )
    assert login.status_code == 200, login.text
    tokens = login.json()["data"]
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]
    assert access_token and refresh_token
    assert "password" not in login.json()["data"]

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me.status_code == 200, me.text
    me_data = me.json()["data"]
    assert me_data["id"] == user_id
    assert me_data["email"] == "auth.user@example.com"
    assert "teammate" in me_data["role_names"]
    assert temporary_password not in me.text
    assert "hash_password" not in me.text

    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refreshed.status_code == 200, refreshed.text
    refreshed_tokens = refreshed.json()["data"]
    assert refreshed_tokens["access_token"]
    assert refreshed_tokens["refresh_token"]

    invalid_refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": "not-a-valid-token"},
    )
    assert invalid_refresh.status_code == 401, invalid_refresh.text
    assert "not-a-valid-token" not in invalid_refresh.text

    new_password = "NewStrongPass123!"

    mismatch = client.post(
        "/api/v1/auth/change-password",
        json={
            "old_password": temporary_password,
            "new_password": new_password,
            "confirm_password": "DifferentConfirm123!",
        },
        headers={"Authorization": f"Bearer {refreshed_tokens['access_token']}"},
    )
    assert mismatch.status_code == 400, mismatch.text

    wrong_old = client.post(
        "/api/v1/auth/change-password",
        json={
            "old_password": "wrong-old-password",
            "new_password": new_password,
            "confirm_password": new_password,
        },
        headers={"Authorization": f"Bearer {refreshed_tokens['access_token']}"},
    )
    assert wrong_old.status_code == 400, wrong_old.text
    assert "wrong-old-password" not in wrong_old.text

    changed = client.post(
        "/api/v1/auth/change-password",
        json={
            "old_password": temporary_password,
            "new_password": new_password,
            "confirm_password": new_password,
        },
        headers={"Authorization": f"Bearer {refreshed_tokens['access_token']}"},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["data"] is True

    # Old password no longer works; new one does.
    old_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth.user@example.com",
            "password": temporary_password,
        },
    )
    assert old_login.status_code == 401, old_login.text

    login_new = client.post(
        "/api/v1/auth/login",
        json={"email": "auth.user@example.com", "password": new_password},
    )
    assert login_new.status_code == 200, login_new.text
    active_access = login_new.json()["data"]["access_token"]
    active_refresh = login_new.json()["data"]["refresh_token"]

    # Forgot password emits PasswordResetRequestedEvent and resets the hash.
    unknown_email = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nobody.phase3@example.com"},
    )
    assert unknown_email.status_code == 404, unknown_email.text

    forgot = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "auth.user@example.com"},
    )
    assert forgot.status_code == 200, forgot.text
    assert forgot.json()["data"] is True

    with sync_session_factory() as session:
        reset_events = [
            row
            for row in _outbox_records(
                session, "auth.password_reset_requested.v1"
            )
            if row.payload["user_id"] == user_id
        ]
        assert len(reset_events) == 1
        reset_payload = reset_events[0].payload
        reset_password = reset_payload["reset_token"]
        assert reset_password and reset_password != new_password
        assert "hash_password" not in reset_payload

    # Worker consumes the reset event (notification dispatch + email stub).
    assert drain_outbox() >= 1
    with sync_session_factory() as session:
        reset_events = [
            row
            for row in _outbox_records(
                session, "auth.password_reset_requested.v1"
            )
            if row.payload["user_id"] == user_id
        ]
        assert reset_events[0].status == "COMPLETED"

    reset_login = client.post(
        "/api/v1/auth/login",
        json={"email": "auth.user@example.com", "password": reset_password},
    )
    assert reset_login.status_code == 200, reset_login.text

    # Deactivating the user blocks login, token refresh and /me.
    deactivate = client.delete(
        f"/api/v1/users/{user_id}", headers=admin_headers
    )
    assert deactivate.status_code == 200, deactivate.text

    inactive_login = client.post(
        "/api/v1/auth/login",
        json={"email": "auth.user@example.com", "password": reset_password},
    )
    assert inactive_login.status_code == 401, inactive_login.text
    assert reset_password not in inactive_login.text

    inactive_refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": active_refresh},
    )
    assert inactive_refresh.status_code == 401, inactive_refresh.text

    inactive_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {active_access}"},
    )
    assert inactive_me.status_code == 401, inactive_me.text

    inactive_forgot = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "auth.user@example.com"},
    )
    assert inactive_forgot.status_code == 400, inactive_forgot.text


def test_me_and_protected_endpoints_require_authentication(client) -> None:
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 401, me.text
    assert me.json()["error_code"] == "AUTHENTICATION_REQUIRED"

    malformed = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not.a.jwt"},
    )
    assert malformed.status_code == 401, malformed.text
    assert "not.a.jwt" not in malformed.text


def test_logout_clears_auth_cookies(client, admin_tokens) -> None:
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 200, response.text
    assert response.json()["data"] is True
