"""US2: RBAC roles, permissions, user-role assignment and API-key auth."""

from __future__ import annotations

from tests.integration.phase3.conftest import drain_outbox


def _create_user(client, email: str = "rbac.user@example.com") -> int:
    response = client.post(
        "/api/v1/users",
        json={
            "name": "RBAC User",
            "email": email,
            "phone_number": "0945678901",
        },
    )
    assert response.status_code == 200, response.text
    return int(response.json()["data"]["id"])


def test_role_permission_and_api_key_lifecycle(
    client, admin_tokens, sync_session_factory
) -> None:
    admin_headers = {
        "Authorization": f"Bearer {admin_tokens['access_token']}"
    }

    role_resp = client.post(
        "/api/v1/rbac/roles",
        json={"name": "reader", "description": "Read-only role"},
        headers=admin_headers,
    )
    assert role_resp.status_code == 200, role_resp.text
    role = role_resp.json()["data"]
    role_id = role["id"]
    assert role["name"] == "reader"

    perm_resp = client.post(
        "/api/v1/rbac/permissions",
        json={
            "name": "role:read",
            "description": "Read roles",
            "resource": "role",
            "action": "read",
        },
        headers=admin_headers,
    )
    assert perm_resp.status_code == 200, perm_resp.text
    permission_id = perm_resp.json()["data"]["id"]

    assign_resp = client.post(
        f"/api/v1/rbac/roles/{role_id}/permissions/{permission_id}",
        headers=admin_headers,
    )
    assert assign_resp.status_code == 200, assign_resp.text
    assert assign_resp.json()["data"] is True

    duplicate_assign = client.post(
        f"/api/v1/rbac/roles/{role_id}/permissions/{permission_id}",
        headers=admin_headers,
    )
    assert duplicate_assign.status_code == 409

    role_detail = client.get(
        f"/api/v1/rbac/roles/{role_id}", headers=admin_headers
    )
    assert role_detail.status_code == 200, role_detail.text
    assert [p["name"] for p in role_detail.json()["data"]["permissions"]] == [
        "role:read"
    ]

    permissions = client.get("/api/v1/rbac/permissions", headers=admin_headers)
    assert permissions.status_code == 200
    assert any(
        p["id"] == permission_id for p in permissions.json()["data"]
    )

    key_resp = client.post(
        f"/api/v1/rbac/roles/{role_id}/api-keys",
        json={"name": "ci-reader"},
        headers=admin_headers,
    )
    assert key_resp.status_code == 200, key_resp.text
    key_data = key_resp.json()["data"]
    raw_key = key_data["secret_key"]
    key_id = key_data["id"]
    assert raw_key.startswith("sk-")
    assert key_data["prefix"] == raw_key[:6]
    assert key_data["role_id"] == role_id
    assert key_data["is_active"] is True

    # The secret is returned exactly once and never listed again.
    list_keys = client.get(
        f"/api/v1/rbac/roles/{role_id}/api-keys", headers=admin_headers
    )
    assert list_keys.status_code == 200, list_keys.text
    listed = list_keys.json()["data"]
    assert len(listed) == 1
    assert listed[0]["id"] == key_id
    serialized_list = list_keys.text
    assert raw_key not in serialized_list
    assert "key_hash" not in serialized_list
    assert "secret_key" not in listed[0]

    # X-API-Key header resolves the principal with exactly the granted permission.
    via_header = client.get(
        "/api/v1/rbac/roles", headers={"X-API-Key": raw_key}
    )
    assert via_header.status_code == 200, via_header.text
    assert {r["id"] for r in via_header.json()["data"]} >= {role_id}

    # Bearer sk-... is accepted as an API key as well.
    via_bearer = client.get(
        "/api/v1/rbac/roles", headers={"Authorization": f"Bearer {raw_key}"}
    )
    assert via_bearer.status_code == 200, via_bearer.text

    forbidden = client.post(
        "/api/v1/rbac/roles",
        json={"name": "should-not-exist"},
        headers={"X-API-Key": raw_key},
    )
    assert forbidden.status_code == 403, forbidden.text

    invalid_key = client.get(
        "/api/v1/rbac/roles", headers={"X-API-Key": "sk-invalid-key"}
    )
    assert invalid_key.status_code == 401, invalid_key.text

    revoke = client.delete(
        f"/api/v1/rbac/api-keys/{key_id}", headers=admin_headers
    )
    assert revoke.status_code == 200, revoke.text
    assert revoke.json()["data"] is True

    after_revoke = client.get(
        "/api/v1/rbac/roles", headers={"X-API-Key": raw_key}
    )
    assert after_revoke.status_code == 401, after_revoke.text
    assert raw_key not in after_revoke.text

    # Update and delete role/permission round-trip.
    updated_role = client.put(
        f"/api/v1/rbac/roles/{role_id}",
        json={"description": "Still read-only"},
        headers=admin_headers,
    )
    assert updated_role.status_code == 200, updated_role.text
    assert (
        updated_role.json()["data"]["description"] == "Still read-only"
    )

    updated_perm = client.put(
        f"/api/v1/rbac/permissions/{permission_id}",
        json={"description": "Updated permission"},
        headers=admin_headers,
    )
    assert updated_perm.status_code == 200, updated_perm.text
    assert (
        updated_perm.json()["data"]["description"] == "Updated permission"
    )

    remove_perm = client.delete(
        f"/api/v1/rbac/roles/{role_id}/permissions/{permission_id}",
        headers=admin_headers,
    )
    assert remove_perm.status_code == 200, remove_perm.text
    assert remove_perm.json()["data"] is True

    delete_perm = client.delete(
        f"/api/v1/rbac/permissions/{permission_id}", headers=admin_headers
    )
    assert delete_perm.status_code == 200, delete_perm.text

    delete_role = client.delete(
        f"/api/v1/rbac/roles/{role_id}", headers=admin_headers
    )
    assert delete_role.status_code == 200, delete_role.text


def test_user_roles_assignment_flow(client, admin_tokens) -> None:
    admin_headers = {
        "Authorization": f"Bearer {admin_tokens['access_token']}"
    }
    user_id = _create_user(client)
    assert drain_outbox() >= 1

    initial = client.get(
        f"/api/v1/rbac/users/{user_id}/roles", headers=admin_headers
    )
    assert initial.status_code == 200, initial.text
    initial_data = initial.json()["data"]
    assert "teammate" in initial_data["role_names"]

    role_resp = client.post(
        "/api/v1/rbac/roles",
        json={"name": "editor", "description": "Editor role"},
        headers=admin_headers,
    )
    assert role_resp.status_code == 200, role_resp.text
    editor_role_id = role_resp.json()["data"]["id"]

    perm_resp = client.post(
        "/api/v1/rbac/permissions",
        json={
            "name": "role:read",
            "description": "Read roles",
            "resource": "role",
            "action": "read",
        },
        headers=admin_headers,
    )
    assert perm_resp.status_code == 200, perm_resp.text
    permission_id = perm_resp.json()["data"]["id"]

    assign_resp = client.post(
        f"/api/v1/rbac/roles/{editor_role_id}/permissions/{permission_id}",
        headers=admin_headers,
    )
    assert assign_resp.status_code == 200, assign_resp.text

    set_resp = client.put(
        f"/api/v1/rbac/users/{user_id}/roles",
        json={"role_ids": [editor_role_id]},
        headers=admin_headers,
    )
    assert set_resp.status_code == 200, set_resp.text
    assert set_resp.json()["data"] is True

    after = client.get(
        f"/api/v1/rbac/users/{user_id}/roles", headers=admin_headers
    )
    assert after.status_code == 200, after.text
    after_data = after.json()["data"]
    assert after_data["role_ids"] == [editor_role_id]
    assert after_data["role_names"] == ["editor"]
    assert after_data["permissions"] == ["role:read"]

    # Unknown role ID is rejected with a domain validation error.
    bad_set = client.put(
        f"/api/v1/rbac/users/{user_id}/roles",
        json={"role_ids": [999999]},
        headers=admin_headers,
    )
    assert bad_set.status_code == 400, bad_set.text


def test_rbac_requires_authentication(client) -> None:
    response = client.get("/api/v1/rbac/roles")
    assert response.status_code == 401, response.text
