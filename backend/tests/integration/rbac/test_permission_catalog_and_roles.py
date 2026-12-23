"""US1/US2/US3/US4: permission catalog sync and dynamic RBAC integration tests."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable

from sqlalchemy import func, select
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.infrastructure.model import AccountModel
from app.core.permissions import get_permission_catalog
from app.rbac.cli import main as rbac_cli_main
from app.rbac.infrastructure.model import (
    PermissionModel,
    RoleModel,
    RolePermissionModel,
    UserRoleModel,
)
from app.rbac.infrastructure.permission_sync import (
    PermissionCatalogSyncService,
    PermissionSyncResult,
)
from app.user.domain.entity import UserStatus
from app.user.infrastructure.model import UserModel
from app.utils.password import hash_password

TEST_PASSWORD = "RbacPass123!"


async def _run_sync(database_url: URL) -> PermissionSyncResult:
    engine = create_async_engine(database_url)
    try:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        service = PermissionCatalogSyncService(session_factory)
        return await service.execute()
    finally:
        await engine.dispose()


def _seed_user(sync_session_factory, email: str, name: str = "RBAC User") -> int:
    with sync_session_factory() as session:
        user = UserModel(
            name=name,
            email=email,
            phone_number="0900000000",
            timezone="Asia/Ho_Chi_Minh",
            status=UserStatus.ACTIVE,
            is_deleted=False,
        )
        session.add(user)
        session.flush()
        session.add(
            AccountModel(
                user_id=user.id,
                hash_password=hash_password(TEST_PASSWORD),
                is_deleted=False,
            )
        )
        session.commit()
        return int(user.id)


def _login(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200, response.text
    data: dict[str, str] = response.json()["data"]
    return data


def _permission_ids_by_name(
    session_factory, names: Iterable[str]
) -> list[int]:
    wanted = list(names)
    with session_factory() as session:
        rows = session.scalars(
            select(PermissionModel).where(PermissionModel.name.in_(wanted))
        ).all()
        mapping = {row.name: int(row.id) for row in rows}
    assert set(mapping) == set(wanted)
    return [mapping[name] for name in wanted]


def _create_role(client, headers: dict[str, str], name: str) -> dict:
    response = client.post(
        "/api/v1/rbac/roles",
        json={"name": name, "description": f"Vai trò {name}"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    data: dict = response.json()["data"]
    return data


def _set_role_permissions(
    client,
    headers: dict[str, str],
    role_id: int,
    permission_ids: list[int],
) -> dict:
    response = client.put(
        f"/api/v1/rbac/roles/{role_id}/permissions",
        json={"permission_ids": permission_ids},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    data: dict = response.json()["data"]
    return data


def test_permission_catalog_sync_is_idempotent_and_prunes_stale_rows(
    isolated_database, sync_session_factory
) -> None:
    catalog = get_permission_catalog()
    catalog_codes = {spec.code for spec in catalog}

    with sync_session_factory() as session:
        stale = PermissionModel(
            name="legacy:obsolete",
            description="Stale permission",
            resource="legacy",
            action="obsolete",
        )
        existing_read = PermissionModel(
            name="role:read",
            description="Old description",
            resource="role",
            action="read",
        )
        session.add_all([stale, existing_read])
        session.flush()

        custom_role = RoleModel(
            name="custom_branch",
            description="Vai trò tùy chỉnh",
            is_system=False,
            is_superuser=False,
        )
        session.add(custom_role)
        session.flush()
        session.add_all(
            [
                RolePermissionModel(
                    role_id=custom_role.id,
                    permission_id=existing_read.id,
                ),
                RolePermissionModel(
                    role_id=custom_role.id,
                    permission_id=stale.id,
                ),
            ]
        )
        session.commit()
        custom_role_id = int(custom_role.id)
        stale_id = int(stale.id)

    database_url = isolated_database["url"]
    first = asyncio.run(_run_sync(database_url))
    assert first.created == len(catalog) - 1
    assert first.updated >= 1
    assert first.deleted == 1
    assert first.system_roles_ensured == 2

    with sync_session_factory() as session:
        names = set(session.scalars(select(PermissionModel.name)).all())
        assert names == catalog_codes
        assert session.get(PermissionModel, stale_id) is None

        # Stale role link removed, valid catalog link preserved.
        links = {
            int(link.permission_id)
            for link in session.scalars(
                select(RolePermissionModel).where(
                    RolePermissionModel.role_id == custom_role_id
                )
            ).all()
        }
        role_read_id = session.scalar(
            select(PermissionModel.id).where(PermissionModel.name == "role:read")
        )
        assert int(role_read_id) in links
        assert stale_id not in links

        superadmin = session.scalar(
            select(RoleModel).where(RoleModel.name == "superadmin")
        )
        teammate = session.scalar(
            select(RoleModel).where(RoleModel.name == "teammate")
        )
        assert superadmin is not None
        assert bool(superadmin.is_system) is True
        assert bool(superadmin.is_superuser) is True
        assert teammate is not None
        assert bool(teammate.is_system) is True
        assert bool(teammate.is_superuser) is False

    second = asyncio.run(_run_sync(database_url))
    assert second.created == 0
    assert second.updated == 0
    assert second.deleted == 0
    assert second.system_roles_ensured == 2

    # The CLI entrypoint is idempotent and exits 0.
    assert rbac_cli_main(["sync-permissions"]) == 0

    with sync_session_factory() as session:
        assert session.scalar(select(func.count(PermissionModel.id))) == len(catalog)


def test_role_crud_protections_and_bulk_permission_update(
    client, admin_tokens, sync_session_factory, seeded_admin
) -> None:
    headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    roles_resp = client.get("/api/v1/rbac/roles", headers=headers)
    assert roles_resp.status_code == 200, roles_resp.text
    roles = {role["name"]: role for role in roles_resp.json()["data"]}
    admin_role = roles["admin"]
    assert admin_role["is_system"] is True
    assert admin_role["is_superuser"] is True
    assert admin_role["permissions"] == []

    # Read-only permission catalog is ordered by (resource, action).
    perms_resp = client.get("/api/v1/rbac/permissions", headers=headers)
    assert perms_resp.status_code == 200, perms_resp.text
    perms = perms_resp.json()["data"]
    names = [p["name"] for p in perms]
    assert set(names) == {spec.code for spec in get_permission_catalog()}
    keys = [(p["resource"], p["action"], p["name"]) for p in perms]
    assert keys == sorted(keys)

    # System role cannot be deleted or renamed, but description is editable.
    delete_system = client.delete(
        f"/api/v1/rbac/roles/{admin_role['id']}", headers=headers
    )
    assert delete_system.status_code == 422, delete_system.text

    rename_system = client.put(
        f"/api/v1/rbac/roles/{admin_role['id']}",
        json={"name": "admin-renamed"},
        headers=headers,
    )
    assert rename_system.status_code == 422, rename_system.text

    describe_system = client.put(
        f"/api/v1/rbac/roles/{admin_role['id']}",
        json={"description": "Updated admin description"},
        headers=headers,
    )
    assert describe_system.status_code == 200, describe_system.text
    assert (
        describe_system.json()["data"]["description"]
        == "Updated admin description"
    )

    # Serving endpoints for old permission writes are gone.
    legacy_post = client.post(
        "/api/v1/rbac/permissions",
        json={
            "name": "custom:write",
            "resource": "custom",
            "action": "write",
        },
        headers=headers,
    )
    assert legacy_post.status_code in (404, 405), legacy_post.text
    legacy_put = client.put(
        "/api/v1/rbac/permissions/1",
        json={"description": "nope"},
        headers=headers,
    )
    assert legacy_put.status_code in (404, 405), legacy_put.text
    legacy_delete = client.delete(
        "/api/v1/rbac/permissions/1", headers=headers
    )
    assert legacy_delete.status_code in (404, 405), legacy_delete.text

    # A new role is always created without system/superuser flags.
    custom = _create_role(client, headers, "ban_truc_nhat")
    assert custom["is_system"] is False
    assert custom["is_superuser"] is False

    forged = client.post(
        "/api/v1/rbac/roles",
        json={
            "name": "forged_role",
            "description": "Tries to escalate",
            "is_system": True,
            "is_superuser": True,
        },
        headers=headers,
    )
    assert forged.status_code == 200, forged.text
    assert forged.json()["data"]["is_system"] is False
    assert forged.json()["data"]["is_superuser"] is False
    client.delete(
        f"/api/v1/rbac/roles/{forged.json()['data']['id']}", headers=headers
    )

    # Bulk permission assignment validates every ID atomically.
    role_read_ids = _permission_ids_by_name(sync_session_factory, ["role:read"])
    role_update_ids = _permission_ids_by_name(
        sync_session_factory, ["role:update"]
    )
    bad_update = client.put(
        f"/api/v1/rbac/roles/{custom['id']}/permissions",
        json={"permission_ids": [role_read_ids[0], 999999]},
        headers=headers,
    )
    assert bad_update.status_code == 400, bad_update.text

    updated = _set_role_permissions(
        client,
        headers,
        custom["id"],
        [role_read_ids[0], role_update_ids[0]],
    )
    assert {p["name"] for p in updated["permissions"]} == {
        "role:read",
        "role:update",
    }

    cleared = _set_role_permissions(client, headers, custom["id"], [])
    assert cleared["permissions"] == []

    # Role attached to a user or API key cannot be deleted (409).
    in_use_role = _create_role(client, headers, "in_use_role")
    user_id = _seed_user(
        sync_session_factory, email="rbac.inuse@example.com"
    )
    assign_user = client.put(
        f"/api/v1/rbac/users/{user_id}/roles",
        json={"role_ids": [in_use_role["id"]]},
        headers=headers,
    )
    assert assign_user.status_code == 200, assign_user.text
    blocked_delete = client.delete(
        f"/api/v1/rbac/roles/{in_use_role['id']}", headers=headers
    )
    assert blocked_delete.status_code == 409, blocked_delete.text

    key_role = _create_role(client, headers, "key_role")
    key_resp = client.post(
        f"/api/v1/rbac/roles/{key_role['id']}/api-keys",
        json={"name": "ci-key"},
        headers=headers,
    )
    assert key_resp.status_code == 200, key_resp.text
    key_id = key_resp.json()["data"]["id"]
    blocked_by_key = client.delete(
        f"/api/v1/rbac/roles/{key_role['id']}", headers=headers
    )
    assert blocked_by_key.status_code == 409, blocked_by_key.text
    revoke = client.delete(f"/api/v1/rbac/api-keys/{key_id}", headers=headers)
    assert revoke.status_code == 200, revoke.text
    delete_after_revoke = client.delete(
        f"/api/v1/rbac/roles/{key_role['id']}", headers=headers
    )
    assert delete_after_revoke.status_code == 200, delete_after_revoke.text


def test_custom_role_permissions_enforced_and_role_name_ignored(
    client, admin_tokens, sync_session_factory, seeded_admin
) -> None:
    admin_headers = {
        "Authorization": f"Bearer {admin_tokens['access_token']}"
    }

    # Custom role with scoped permissions for duty + violations.
    custom_role = _create_role(client, admin_headers, "ban_truc_nhat")
    _set_role_permissions(
        client,
        admin_headers,
        custom_role["id"],
        _permission_ids_by_name(
            sync_session_factory,
            ["duty:manage", "violation:read", "violation:read_all"],
        ),
    )

    # Role literally named "hr" but without scope permissions.
    hr_role = _create_role(client, admin_headers, "hr")
    _set_role_permissions(
        client,
        admin_headers,
        hr_role["id"],
        _permission_ids_by_name(sync_session_factory, ["violation:read"]),
    )

    custom_user_id = _seed_user(
        sync_session_factory, email="custom.role.user@example.com"
    )
    hr_user_id = _seed_user(
        sync_session_factory, email="hr.role.user@example.com"
    )
    for user_id, role_id in (
        (custom_user_id, custom_role["id"]),
        (hr_user_id, hr_role["id"]),
    ):
        response = client.put(
            f"/api/v1/rbac/users/{user_id}/roles",
            json={"role_ids": [role_id]},
            headers=admin_headers,
        )
        assert response.status_code == 200, response.text

    admin_user_id = seeded_admin["user_id"]

    custom_token = _login(client, "custom.role.user@example.com")
    custom_headers = {
        "Authorization": f"Bearer {custom_token['access_token']}"
    }
    custom_duties = client.get(
        f"/api/v1/duties/my?user_id={admin_user_id}",
        headers=custom_headers,
    )
    assert custom_duties.status_code == 200, custom_duties.text
    custom_balance = client.get(
        f"/api/v1/violations/balance/{admin_user_id}",
        headers=custom_headers,
    )
    assert custom_balance.status_code == 200, custom_balance.text

    hr_token = _login(client, "hr.role.user@example.com")
    hr_headers = {"Authorization": f"Bearer {hr_token['access_token']}"}
    hr_duties = client.get(
        f"/api/v1/duties/my?user_id={admin_user_id}", headers=hr_headers
    )
    assert hr_duties.status_code == 403, hr_duties.text
    hr_balance = client.get(
        f"/api/v1/violations/balance/{admin_user_id}", headers=hr_headers
    )
    assert hr_balance.status_code == 403, hr_balance.text

    # Role assignment exists for the seeded custom user only.
    with sync_session_factory() as session:
        assigned = session.scalars(
            select(UserRoleModel.role_id).where(
                UserRoleModel.user_id == custom_user_id
            )
        ).all()
        assert [int(rid) for rid in assigned] == [custom_role["id"]]
