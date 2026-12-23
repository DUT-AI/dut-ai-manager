"""
API Tests for User Controller (/api/v1/users).
Covers success responses, 401 Unauthorized, 403 Forbidden, and 404 Not Found.
"""

import uuid

from sqlalchemy import text


def test_list_users_as_admin_success(admin_client):
    """Admin có thể xem danh sách toàn bộ users."""
    res = admin_client.get("/api/v1/users")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"], list)
    assert len(data["data"]) > 0


def test_list_users_with_search_keyword(admin_client):
    """Tìm kiếm users theo keyword."""
    res = admin_client.get("/api/v1/users?keyword=Admin")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"], list)


def test_list_users_as_unauthenticated_returns_401(unauth_client):
    """Chưa đăng nhập khi gọi API /users phải trả về 401 Unauthorized."""
    res = unauth_client.get("/api/v1/users")
    assert res.status_code == 401


def test_list_users_as_member_returns_403(member_client):
    """User không có quyền UserPermission.READ phải nhận về 403 Forbidden."""
    res = member_client.get("/api/v1/users")
    assert res.status_code == 403


def test_download_user_import_template_success(admin_client):
    """Tải template Excel import user trả về file binary hợp lệ."""
    res = admin_client.get("/api/v1/users/template")
    assert res.status_code == 200
    assert (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        in res.headers["content-type"]
    )


def test_get_user_by_id_success(admin_client, mock_current_user):
    """Lấy thông tin chi tiết user theo ID."""
    res = admin_client.get(f"/api/v1/users/{mock_current_user.id}")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert data["data"]["id"] == mock_current_user.id


def test_get_user_by_id_not_found(admin_client):
    """Tìm user với ID không tồn tại phải trả về 404 Not Found."""
    res = admin_client.get("/api/v1/users/99999999")
    assert res.status_code == 404


def test_update_me_success(member_client, member_user, db_session):
    """PUT /users/me: user tự cập nhật thông tin cá nhân với mã thẻ duy nhất.

    Endpoint cũ ``PUT /users/me/settings`` đã được thay bằng ``PUT /users/me``
    (UpdateMeCommandHandler). Test restore giá trị cũ của user sau khi chạy.
    """
    unique_card = f"CARD_{uuid.uuid4().hex[:8]}"
    payload = {
        "discord_id": "test_discord_123",
        "check_in_card_code": unique_card,
    }
    before = db_session.execute(
        text("SELECT discord_id, check_in_card_code FROM users WHERE id = :uid"),
        {"uid": member_user.id},
    ).fetchone()

    try:
        res = member_client.put("/api/v1/users/me", json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["is_success"] is True
        assert data["data"]["discord_id"] == "test_discord_123"
        assert data["data"]["check_in_card_code_configured"] is True
    finally:
        db_session.execute(
            text(
                "UPDATE users SET discord_id = :d, check_in_card_code = :c "
                "WHERE id = :uid"
            ),
            {"d": before[0], "c": before[1], "uid": member_user.id},
        )
        db_session.commit()


def test_update_user_duplicate_card_returns_400(admin_client, db_session):
    """Trùng mã thẻ check-in với người khác phải trả về 400 Bad Request.

    Kiểm tra trùng thẻ hiện nằm trong UpdateUserCommandHandler, phơi bày qua
    ``PUT /users/{user_id}`` (endpoint /me/settings cũ đã bị xóa khỏi router).
    """
    suffix = uuid.uuid4().hex[:8]
    card = f"DUPCARD_{suffix}"
    created_a = admin_client.post(
        "/api/v1/users",
        json={"name": "Dup Card A", "email": f"dup_a_{suffix}@example.com"},
    )
    assert created_a.status_code == 200
    uid_a = created_a.json()["data"]["id"]
    created_b = admin_client.post(
        "/api/v1/users",
        json={"name": "Dup Card B", "email": f"dup_b_{suffix}@example.com"},
    )
    assert created_b.status_code == 200
    uid_b = created_b.json()["data"]["id"]

    try:
        set_res = admin_client.put(
            f"/api/v1/users/{uid_a}", json={"check_in_card_code": card}
        )
        assert set_res.status_code == 200

        res = admin_client.put(
            f"/api/v1/users/{uid_b}", json={"check_in_card_code": card}
        )
        assert res.status_code == 400
        assert "Mã thẻ check-in đã được người khác sử dụng" in res.json()["message"]
    finally:
        # Dọn dẹp: gỡ thẻ và xóa cứng 2 user tạm (chưa có quan hệ FK nào khác).
        db_session.execute(
            text("UPDATE users SET check_in_card_code = NULL WHERE id = ANY(:ids)"),
            {"ids": [uid_a, uid_b]},
        )
        db_session.execute(
            text("DELETE FROM users WHERE id = ANY(:ids)"),
            {"ids": [uid_a, uid_b]},
        )
        db_session.commit()


def test_update_user_forbidden_for_member(member_client):
    """Member không có quyền sửa thông tin user khác (403 Forbidden)."""
    payload = {"name": "Hacked Name"}
    res = member_client.put("/api/v1/users/1", json=payload)
    assert res.status_code == 403


def test_delete_user_forbidden_for_member(member_client):
    """Member không có quyền xoá user (403 Forbidden)."""
    res = member_client.delete("/api/v1/users/1")
    assert res.status_code == 403


def _create_test_role(admin_client, suffix: str, label: str) -> tuple[int, str]:
    name = f"{label}_{suffix}"
    res = admin_client.post(
        "/api/v1/rbac/roles",
        json={"name": name, "description": "temporary test role"},
    )
    assert res.status_code == 200, res.text
    return int(res.json()["data"]["id"]), name


def test_create_user_with_role_ids_assigns_exact_roles(admin_client, db_session):
    """Tạo user kèm role_ids phải gán đúng các role đó (không thêm teammate)."""
    suffix = uuid.uuid4().hex[:8]
    role_id, role_name = _create_test_role(admin_client, suffix, "create_role")
    user_id: int | None = None
    try:
        res = admin_client.post(
            "/api/v1/users",
            json={
                "name": "Role Create User",
                "email": f"role_create_{suffix}@example.com",
                "role_ids": [role_id],
            },
        )
        assert res.status_code == 200, res.text
        data = res.json()["data"]
        user_id = int(data["id"])
        assert data["role_ids"] == [role_id]
        assert data["role_names"] == [role_name]

        assigned = db_session.execute(
            text("SELECT role_id FROM user_roles WHERE user_id = :uid"),
            {"uid": user_id},
        ).scalars().all()
        assert sorted(int(row) for row in assigned) == [role_id]
    finally:
        if user_id is not None:
            db_session.execute(
                text("DELETE FROM users WHERE id = :uid"), {"uid": user_id}
            )
        db_session.execute(
            text("DELETE FROM roles WHERE id = :rid"), {"rid": role_id}
        )
        db_session.commit()


def test_update_user_role_ids_replaces_roles_and_reads_back(
    admin_client, db_session
):
    """PUT /users/{id} cập nhật role_ids, response + list/detail trả đúng role."""
    suffix = uuid.uuid4().hex[:8]
    role_a, _ = _create_test_role(admin_client, suffix, "role_a")
    role_b, name_b = _create_test_role(admin_client, suffix, "role_b")
    user_id: int | None = None
    try:
        email = f"role_edit_{suffix}@example.com"
        created = admin_client.post(
            "/api/v1/users",
            json={
                "name": "Role Edit User",
                "email": email,
                "role_ids": [role_a],
            },
        )
        assert created.status_code == 200, created.text
        user_id = int(created.json()["data"]["id"])

        updated = admin_client.put(
            f"/api/v1/users/{user_id}", json={"role_ids": [role_b]}
        )
        assert updated.status_code == 200, updated.text
        data = updated.json()["data"]
        assert data["role_ids"] == [role_b]
        assert data["role_names"] == [name_b]

        detail = admin_client.get(f"/api/v1/users/{user_id}")
        assert detail.status_code == 200, detail.text
        assert detail.json()["data"]["role_ids"] == [role_b]
        assert detail.json()["data"]["role_names"] == [name_b]

        listed = admin_client.get("/api/v1/users", params={"keyword": email})
        assert listed.status_code == 200, listed.text
        matches = [
            item
            for item in listed.json()["data"]
            if int(item["id"]) == user_id
        ]
        assert len(matches) == 1
        assert matches[0]["role_ids"] == [role_b]
        assert matches[0]["role_names"] == [name_b]
    finally:
        if user_id is not None:
            db_session.execute(
                text("DELETE FROM users WHERE id = :uid"), {"uid": user_id}
            )
        db_session.execute(
            text("DELETE FROM roles WHERE id = ANY(:rids)"),
            {"rids": [role_a, role_b]},
        )
        db_session.commit()


def test_update_user_invalid_role_rolls_back_profile_changes(
    admin_client, db_session
):
    """Role id không tồn tại trả 400 và rollback luôn các thay đổi profile cùng request."""
    suffix = uuid.uuid4().hex[:8]
    user_id: int | None = None
    try:
        created = admin_client.post(
            "/api/v1/users",
            json={
                "name": "Atomic Before",
                "email": f"role_atomic_{suffix}@example.com",
            },
        )
        assert created.status_code == 200, created.text
        user_id = int(created.json()["data"]["id"])

        res = admin_client.put(
            f"/api/v1/users/{user_id}",
            json={"name": "Changed Name", "role_ids": [999999999]},
        )
        assert res.status_code == 400, res.text
        assert "vai trò" in res.json()["message"]

        detail = admin_client.get(f"/api/v1/users/{user_id}")
        assert detail.status_code == 200, detail.text
        assert detail.json()["data"]["name"] == "Atomic Before"
    finally:
        if user_id is not None:
            db_session.execute(
                text("DELETE FROM users WHERE id = :uid"), {"uid": user_id}
            )
            db_session.commit()
