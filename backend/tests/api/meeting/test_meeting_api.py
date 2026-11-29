"""
API Tests for Meeting Controller (/api/v1/meetings).
Covers CRUD endpoints, check-in with card, form check-in, check-out, capacity status,
and evaluation endpoints for both success and error branches (401, 403, 404, 422).
"""

import io
import uuid
from collections.abc import Callable, Generator
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

# ---------------------------------------------------------------------------
# FIXTURES
# ---------------------------------------------------------------------------


@pytest.fixture
def test_meeting(admin_client, mock_current_user):
    """Tạo một meeting tạm để phục vụ các bài test và tự động dọn dẹp sau khi xong."""
    now = datetime.now()
    payload = {
        "title": f"API Test Meeting {uuid.uuid4().hex[:6]}",
        "content": "Test meeting for API coverage",
        "start_time": (now + timedelta(hours=2)).isoformat(),
        "end_time": (now + timedelta(hours=3)).isoformat(),
        "require_check_in": True,
        "enable_evaluation": True,
        "trainer_ids": [mock_current_user.id],
        "trainee_ids": [],
    }
    res = admin_client.post("/api/v1/meetings", json=payload)
    assert res.status_code == 201
    meeting_data = res.json()["data"]
    meeting_id = meeting_data["id"]

    yield meeting_data

    # Cleanup
    admin_client.delete(f"/api/v1/meetings/{meeting_id}")


@pytest.fixture
def active_meeting_for_checkin(admin_client, mock_current_user, db_session):
    """Tạo meeting diễn ra ngay bây giờ (±30 phút) để kiểm thử luồng Check-in."""
    now = datetime.now()
    payload = {
        "title": f"Check-in Active Meeting {uuid.uuid4().hex[:6]}",
        "content": "Active meeting for check-in test",
        "start_time": (now - timedelta(minutes=10)).isoformat(),
        "end_time": (now + timedelta(minutes=50)).isoformat(),
        "require_check_in": True,
        "enable_evaluation": False,
        "trainer_ids": [mock_current_user.id],
        "trainee_ids": [],
    }
    res = admin_client.post("/api/v1/meetings", json=payload)
    assert res.status_code == 201
    meeting_data = res.json()["data"]
    meeting_id = meeting_data["id"]

    yield meeting_data

    admin_client.delete(f"/api/v1/meetings/{meeting_id}")


@pytest.fixture
def temp_user_factory(
    db_session: Session,
) -> Generator[Callable[[str, str, str | None], int], None, None]:
    """Create temporary users and delete them after the test finishes."""
    created_user_ids: list[int] = []

    def _create_user(
        name: str,
        email_prefix: str,
        check_in_card_code: str | None = None,
    ) -> int:
        result = db_session.execute(
            text(
                "INSERT INTO users "
                "(name, email, check_in_card_code, status, is_deleted, created_at, updated_at) "
                "VALUES (:name, :email, :card, 'ACTIVE', false, NOW(), NOW()) "
                "RETURNING id"
            ),
            {
                "name": name,
                "email": f"{email_prefix}_{uuid.uuid4().hex[:6]}@example.com",
                "card": check_in_card_code,
            },
        )
        db_session.commit()
        user_id = result.fetchone()[0]
        created_user_ids.append(user_id)
        return user_id

    try:
        yield _create_user
    finally:
        if created_user_ids:
            # Roll back any pending error state before cleaning up test users.
            db_session.rollback()
            db_session.execute(
                text("DELETE FROM users WHERE id = ANY(:ids)"),
                {"ids": created_user_ids},
            )
            db_session.commit()


# ---------------------------------------------------------------------------
# AVAILABLE SEATS & CAPACITY
# ---------------------------------------------------------------------------


def test_get_available_seats_unauthenticated(unauth_client):
    """Chưa đăng nhập truy cập available-seats trả về 401."""
    res = unauth_client.get("/api/v1/meetings/available-seats")
    assert res.status_code == 401


def test_get_available_seats_success(admin_client):
    """Admin lấy danh sách ghế khả dụng thành công."""
    res = admin_client.get("/api/v1/meetings/available-seats")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"], list)


def test_get_available_seats_as_member(member_client):
    """Member thông thường cũng có thể xem ghế khả dụng."""
    res = member_client.get("/api/v1/meetings/available-seats")
    assert res.status_code == 200
    assert res.json()["is_success"] is True


def test_get_capacity_status_success(admin_client):
    """Lấy trạng thái capacity hiện tại."""
    res = admin_client.get("/api/v1/meetings/capacity/status")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert "current_count" in data["data"]


def test_get_capacity_forecast_success(admin_client):
    """Lấy dự báo capacity 30 phút tới."""
    res = admin_client.get("/api/v1/meetings/capacity/forecast")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert "current_count" in data["data"]


# ---------------------------------------------------------------------------
# CREATE MEETING
# ---------------------------------------------------------------------------


def test_create_meeting_unauthenticated(unauth_client):
    """Chưa đăng nhập không được phép tạo meeting (401)."""
    res = unauth_client.post("/api/v1/meetings", json={})
    assert res.status_code == 401


def test_create_meeting_as_member_returns_403(member_client):
    """Member không có quyền MeetingPermission.CREATE bị chặn 403 Forbidden."""
    now = datetime.now()
    payload = {
        "title": "Forbidden Meeting",
        "start_time": (now + timedelta(hours=1)).isoformat(),
        "end_time": (now + timedelta(hours=2)).isoformat(),
    }
    res = member_client.post("/api/v1/meetings", json=payload)
    assert res.status_code == 403


def test_create_meeting_missing_required_fields_returns_422(admin_client):
    """Tạo meeting thiếu các trường bắt buộc trả về 422."""
    res = admin_client.post("/api/v1/meetings", json={"title": "Missing Times"})
    assert res.status_code == 422


def test_create_meeting_as_admin_success(admin_client, mock_current_user):
    """Admin tạo meeting thành công (201 Created)."""
    now = datetime.now()
    payload = {
        "title": "Comprehensive Meeting Test",
        "content": "Detailed agenda",
        "start_time": (now + timedelta(hours=5)).isoformat(),
        "end_time": (now + timedelta(hours=6)).isoformat(),
        "require_check_in": True,
        "enable_evaluation": False,
        "trainer_ids": [mock_current_user.id],
        "trainee_ids": [],
    }
    res = admin_client.post("/api/v1/meetings", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["is_success"] is True
    assert data["data"]["title"] == "Comprehensive Meeting Test"
    created_id = data["data"]["id"]

    # Dọn dẹp
    admin_client.delete(f"/api/v1/meetings/{created_id}")


# ---------------------------------------------------------------------------
# LIST & GET MEETING
# ---------------------------------------------------------------------------


def test_list_meetings_unauthenticated(unauth_client):
    """Chưa đăng nhập không được lấy danh sách meetings (401)."""
    res = unauth_client.get("/api/v1/meetings")
    assert res.status_code == 401


def test_list_meetings_as_member_returns_403(member_client):
    """Member không có MeetingPermission.READ bị chặn 403."""
    res = member_client.get("/api/v1/meetings")
    assert res.status_code == 403


def test_list_meetings_as_admin_success(admin_client, test_meeting):
    """Admin lấy danh sách meetings thành công kèm pagination/date filters."""
    res = admin_client.get("/api/v1/meetings?skip=0&limit=10")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"], list)
    assert any(m["id"] == test_meeting["id"] for m in data["data"])


def test_get_meeting_detail_not_found(admin_client):
    """Truy vấn meeting không tồn tại trả về lỗi (400 hoặc 404)."""
    res = admin_client.get("/api/v1/meetings/99999999")
    assert res.status_code in (400, 404)


def test_get_meeting_detail_success(admin_client, test_meeting):
    """Admin lấy chi tiết meeting kèm danh sách trainers và trainees."""
    res = admin_client.get(f"/api/v1/meetings/{test_meeting['id']}")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert data["data"]["id"] == test_meeting["id"]
    assert "trainers" in data["data"]
    assert "trainees" in data["data"]


# ---------------------------------------------------------------------------
# UPDATE MEETING & PARTICIPANT STATUS
# ---------------------------------------------------------------------------


def test_update_meeting_as_member_returns_403(member_client, test_meeting):
    """Member không có quyền sửa meeting (403 Forbidden)."""
    payload = {"title": "Attempted update"}
    res = member_client.put(f"/api/v1/meetings/{test_meeting['id']}", json=payload)
    assert res.status_code == 403


def test_update_meeting_not_found(admin_client):
    """Cập nhật meeting không tồn tại trả về lỗi."""
    payload = {"title": "Ghost update"}
    res = admin_client.put("/api/v1/meetings/99999999", json=payload)
    assert res.status_code in (400, 404)


def test_update_meeting_success(admin_client, test_meeting):
    """Admin cập nhật thông tin meeting thành công."""
    payload = {"title": "Updated Title Meeting", "content": "Updated content"}
    res = admin_client.put(f"/api/v1/meetings/{test_meeting['id']}", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert data["data"]["title"] == "Updated Title Meeting"


def test_update_participant_status_success(
    admin_client, test_meeting, mock_current_user
):
    """Admin cập nhật thủ công trạng thái của một người tham gia meeting."""
    payload = {
        "status": "JOINED",
        "check_in_at": datetime.now().isoformat(),
    }
    res = admin_client.put(
        f"/api/v1/meetings/{test_meeting['id']}/participants/{mock_current_user.id}/status",
        json=payload,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert data["data"]["user_id"] == mock_current_user.id
    assert data["data"]["status"] == "JOINED"


def test_update_participant_status_not_found(admin_client, test_meeting):
    """Cập nhật participant không tồn tại trả về lỗi."""
    payload = {"status": "JOINED"}
    res = admin_client.put(
        f"/api/v1/meetings/{test_meeting['id']}/participants/99999999/status",
        json=payload,
    )
    assert res.status_code in (400, 404)


# ---------------------------------------------------------------------------
# CHECK-IN WITH CARD (RFID/CARD CODE)
# ---------------------------------------------------------------------------


def test_check_in_with_card_unauthenticated(unauth_client):
    """Endpoint quẹt thẻ yêu cầu quyền MeetingPermission.CHECK_IN (401 khi chưa login)."""
    res = unauth_client.post(
        "/api/v1/meetings/check-in-with-card", json={"card_code": "CARD_123"}
    )
    assert res.status_code == 401


def test_check_in_with_card_unregistered(admin_client):
    """Quẹt mã thẻ chưa đăng ký trong hệ thống."""
    res = admin_client.post(
        "/api/v1/meetings/check-in-with-card",
        json={"card_code": "NON_EXISTENT_CARD_999999"},
    )
    assert res.status_code == 200
    assert "X-Message" in res.headers
    assert res.headers["X-Message"] == "NON_EXISTENT_CARD_999999"


def test_check_in_with_card_no_meeting(admin_client, temp_user_factory):
    """User có thẻ nhưng không có cuộc họp nào trong vòng 30 phút."""
    card_code = f"CARD_NOMEET_{uuid.uuid4().hex[:6]}"
    temp_user_factory("User No Meeting", "no_meeting", card_code)

    res = admin_client.post(
        "/api/v1/meetings/check-in-with-card",
        json={"card_code": card_code},
    )
    assert res.status_code == 200
    assert "X-Message" in res.headers
    assert "khong co buoi hop nao" in res.headers["X-Message"]


def test_check_in_with_card_success_flow(
    admin_client, db_engine, mock_current_user, active_meeting_for_checkin
):
    """Quẹt thẻ thành công và quẹt lại lần 2 báo đã điểm danh."""
    card_code = f"CARD_FLOW_{uuid.uuid4().hex[:6]}"
    with db_engine.connect() as conn:
        conn.execute(
            text("UPDATE users SET check_in_card_code = :card WHERE id = :uid"),
            {"card": card_code, "uid": mock_current_user.id},
        )
        conn.commit()

    # Quẹt lần 1: Thành công
    res1 = admin_client.post(
        "/api/v1/meetings/check-in-with-card",
        json={"card_code": card_code},
    )
    assert res1.status_code == 200
    assert "X-Message" in res1.headers
    assert "diem danh thanh cong" in res1.headers["X-Message"]

    # Quẹt lần 2: Đã điểm danh rồi
    res2 = admin_client.post(
        "/api/v1/meetings/check-in-with-card",
        json={"card_code": card_code},
    )
    assert res2.status_code == 200
    assert "X-Message" in res2.headers
    assert "da diem danh cho buoi hop" in res2.headers["X-Message"]


# ---------------------------------------------------------------------------
# CHECK-IN (FORM & FILE) AND CHECK-OUT
# ---------------------------------------------------------------------------


@patch(
    "app.shared.infrastructure.minio_service.MinioService.upload_file",
    new_callable=AsyncMock,
)
def test_check_in_form_success(
    mock_upload, admin_client, mock_current_user, active_meeting_for_checkin
):
    """Điểm danh gửi form user_ids kèm upload ảnh (MinIO được mock)."""
    mock_upload.return_value = "https://minio.test/checkin_image.jpg"
    fake_image = io.BytesIO(b"fake-image-bytes")

    data = {
        "user_ids": [mock_current_user.id],
    }
    files = {
        "image": ("checkin.jpg", fake_image, "image/jpeg"),
    }
    res = admin_client.post("/api/v1/meetings/check-in", data=data, files=files)
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["is_success"] is True
    assert isinstance(res_data["data"], list)


def test_check_out_not_checked_in_returns_400(admin_client, temp_user_factory):
    """Chưa check-in mà thực hiện check-out trả về lỗi 400 Bad Request."""
    target_uid = temp_user_factory("User No Checkin", "no_checkin", None)

    payload = {
        "user_id": target_uid,
        "client_time": datetime.now().isoformat(),
    }
    res = admin_client.post("/api/v1/meetings/check-out", json=payload)
    assert res.status_code == 400
    err_text = res.json().get("message") or res.json().get("detail") or ""
    assert "Không tìm thấy buổi họp nào đang tham gia" in err_text


def test_check_out_success(admin_client, mock_current_user, active_meeting_for_checkin):
    """Check-out khỏi buổi họp thành công sau khi đã điểm danh."""
    # Bước 1: Set trạng thái sang JOINED có check_in_at
    admin_client.put(
        f"/api/v1/meetings/{active_meeting_for_checkin['id']}/participants/{mock_current_user.id}/status",
        json={"status": "JOINED", "check_in_at": datetime.now().isoformat()},
    )

    # Bước 2: Thực hiện check-out
    payload = {
        "user_id": mock_current_user.id,
        "client_time": datetime.now().isoformat(),
    }
    res = admin_client.post("/api/v1/meetings/check-out", json=payload)
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["is_success"] is True


# ---------------------------------------------------------------------------
# EVALUATIONS & DELETE
# ---------------------------------------------------------------------------


def test_get_meeting_evaluation_summary(admin_client, test_meeting):
    """Lấy báo cáo tổng hợp kết quả đánh giá của buổi học."""
    res = admin_client.get(f"/api/v1/meetings/{test_meeting['id']}/evaluations/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert "total_evaluations" in data["data"]


def test_get_my_evaluation_result_locked_without_review(admin_client, test_meeting):
    """Khi chưa hoàn thành đánh giá Trainer, Trainee bị khóa xem kết quả (403 Forbidden)."""
    res = admin_client.get(
        f"/api/v1/meetings/{test_meeting['id']}/evaluations/my-result"
    )
    assert res.status_code == 403
    err_text = res.json().get("message") or res.json().get("detail") or ""
    assert "Bạn cần hoàn thành đánh giá Trainer" in err_text


def test_get_my_evaluation_result_disabled_evaluation(admin_client, mock_current_user):
    """Meeting không kích hoạt đánh giá trả về null (200 OK)."""
    now = datetime.now()
    payload = {
        "title": "Meeting No Eval",
        "start_time": (now + timedelta(hours=3)).isoformat(),
        "end_time": (now + timedelta(hours=4)).isoformat(),
        "enable_evaluation": False,
        "trainer_ids": [mock_current_user.id],
        "trainee_ids": [],
    }
    create_res = admin_client.post("/api/v1/meetings", json=payload)
    meeting_id = create_res.json()["data"]["id"]

    try:
        res = admin_client.get(f"/api/v1/meetings/{meeting_id}/evaluations/my-result")
        assert res.status_code == 200
        assert res.json()["data"] is None
    finally:
        admin_client.delete(f"/api/v1/meetings/{meeting_id}")


def test_submit_trainer_evaluation_deprecated(
    admin_client, test_meeting, mock_current_user
):
    """Tính năng Trainer đánh giá từng cá nhân đã bị loại bỏ (400 Bad Request)."""
    payload = {
        "target_user_id": mock_current_user.id,
        "scores": [{"criteria_code": "ATTENDANCE_CONDUCT", "score": 5}],
    }
    res = admin_client.post(
        f"/api/v1/meetings/{test_meeting['id']}/evaluations/trainer",
        json=payload,
    )
    assert res.status_code == 400
    err_text = res.json().get("message") or res.json().get("detail") or ""
    assert "loại bỏ" in err_text or "tổng thể" in err_text


def get_or_create_secondary_user(db_session, primary_id: int) -> int:
    result = db_session.execute(
        text("SELECT id FROM users WHERE id != :pid AND is_deleted = false LIMIT 1"),
        {"pid": primary_id},
    ).fetchone()
    if result:
        return result[0]
    insert_res = db_session.execute(
        text(
            "INSERT INTO users (name, email, status, is_deleted, created_at, updated_at) "
            "VALUES ('Secondary User', :email, 'ACTIVE', false, NOW(), NOW()) "
            "RETURNING id"
        ),
        {"email": f"sec_user_{uuid.uuid4().hex[:6]}@example.com"},
    )
    db_session.commit()
    return insert_res.fetchone()[0]


def test_submit_trainee_evaluation_success(admin_client, mock_current_user, db_session):
    """Trainee gửi đánh giá buổi học và Trainer thành công sau khi bắt đầu."""
    trainer_uid = get_or_create_secondary_user(db_session, mock_current_user.id)
    now = datetime.now()
    payload_m = {
        "title": f"Started Meeting {uuid.uuid4().hex[:6]}",
        "start_time": (now - timedelta(hours=1)).isoformat(),
        "end_time": (now + timedelta(hours=1)).isoformat(),
        "enable_evaluation": True,
        "trainer_ids": [trainer_uid],
        "trainee_ids": [mock_current_user.id],
    }
    create_res = admin_client.post("/api/v1/meetings", json=payload_m)
    meeting_id = create_res.json()["data"]["id"]

    try:
        # Bước 1: Trainee cập nhật trạng thái đã tham gia (JOINED)
        admin_client.put(
            f"/api/v1/meetings/{meeting_id}/participants/{mock_current_user.id}/status",
            json={"status": "JOINED"},
        )

        # Bước 2: Gửi đánh giá Trainer
        payload = {
            "target_user_id": trainer_uid,
            "is_anonymous": True,
            "scores": [
                {"criteria_code": "CONTENT_QUALITY", "score": 5},
                {"criteria_code": "TEACHING_METHOD", "score": 5},
            ],
            "feedback_text": "Nội dung bài học rất hay và dễ hiểu",
        }
        res = admin_client.post(
            f"/api/v1/meetings/{meeting_id}/evaluations/trainee",
            json=payload,
        )
        assert res.status_code == 201
        data = res.json()
        assert data["is_success"] is True
        assert data["data"]["is_anonymous"] is True

        # Bước 3: Xác minh tự đánh giá bản thân bị chặn 400
        self_eval_payload = {
            "target_user_id": mock_current_user.id,
            "scores": [{"criteria_code": "CONTENT_QUALITY", "score": 5}],
        }
        self_res = admin_client.post(
            f"/api/v1/meetings/{meeting_id}/evaluations/trainee",
            json=self_eval_payload,
        )
        assert self_res.status_code == 400
        assert "Không thể tự đánh giá chính mình" in (
            self_res.json().get("message") or ""
        )
    finally:
        admin_client.delete(f"/api/v1/meetings/{meeting_id}")


def test_delete_meeting_as_member_returns_403(member_client, test_meeting):
    """Member không có quyền xoá meeting (403 Forbidden)."""
    res = member_client.delete(f"/api/v1/meetings/{test_meeting['id']}")
    assert res.status_code == 403


def test_delete_meeting_not_found(admin_client):
    """Xóa meeting không tồn tại trả về lỗi."""
    res = admin_client.delete("/api/v1/meetings/99999999")
    assert res.status_code in (400, 404)


def test_delete_meeting_success(admin_client, mock_current_user, db_session):
    """Admin xóa meeting: Hard delete toàn bộ meeting và participants liên quan."""
    secondary_uid = get_or_create_secondary_user(db_session, mock_current_user.id)
    now = datetime.now()
    payload = {
        "title": "Meeting to Delete",
        "start_time": (now + timedelta(hours=10)).isoformat(),
        "end_time": (now + timedelta(hours=11)).isoformat(),
        "trainer_ids": [mock_current_user.id],
        "trainee_ids": [secondary_uid],
    }
    res = admin_client.post("/api/v1/meetings", json=payload)
    assert res.status_code == 201
    meeting_id = res.json()["data"]["id"]

    # Verify records exist before delete
    p_before = db_session.execute(
        text("SELECT id FROM meeting_participants WHERE meeting_id = :mid"),
        {"mid": meeting_id},
    ).fetchall()
    assert len(p_before) == 2

    # Perform hard delete
    del_res = admin_client.delete(f"/api/v1/meetings/{meeting_id}")
    assert del_res.status_code == 200
    assert del_res.json()["is_success"] is True

    # Verify hard delete from database: meeting and participants must be completely gone
    m_after = db_session.execute(
        text("SELECT id FROM meetings WHERE id = :mid"),
        {"mid": meeting_id},
    ).fetchone()
    assert m_after is None

    p_after = db_session.execute(
        text("SELECT id FROM meeting_participants WHERE meeting_id = :mid"),
        {"mid": meeting_id},
    ).fetchall()
    assert len(p_after) == 0


def test_member_submit_overall_evaluation_returns_403(
    admin_client, member_client, member_user, db_session
):
    """Member không phải người tạo/trainer/admin bị chặn 403 khi đánh giá buổi học."""
    other_uid = get_or_create_secondary_user(db_session, member_user.id)
    now = datetime.now()
    payload = {
        "title": "Meeting of Another Creator",
        "start_time": (now - timedelta(hours=1)).isoformat(),
        "end_time": (now + timedelta(hours=1)).isoformat(),
        "enable_evaluation": True,
        "trainer_ids": [other_uid],
        "trainee_ids": [member_user.id],
    }
    create_res = admin_client.post("/api/v1/meetings", json=payload)
    assert create_res.status_code == 201
    meeting_id = create_res.json()["data"]["id"]

    # Đổi created_by sang other_uid để member_user không phải creator
    db_session.execute(
        text("UPDATE meetings SET created_by = :uid WHERE id = :mid"),
        {"uid": other_uid, "mid": meeting_id},
    )
    db_session.commit()

    try:
        eval_payload = {
            "scores": [
                {"criteria_code": "ORGANIZATION", "score": 5},
                {"criteria_code": "TRAINEE_ENGAGEMENT", "score": 5},
            ],
            "general_feedback": "Đánh giá trái phép",
        }
        res = member_client.post(
            f"/api/v1/meetings/{meeting_id}/evaluations/overall",
            json=eval_payload,
        )
        assert res.status_code == 403
        err_text = res.json().get("message") or res.json().get("detail") or ""
        assert "Bạn không có quyền đánh giá buổi học này" in err_text
    finally:
        admin_client.delete(f"/api/v1/meetings/{meeting_id}")


def test_assigned_trainer_has_full_management_and_evaluation_permission(
    admin_client, member_client, member_user, db_session
):
    """Trainer được phân công (dù không phải creator) có toàn quyền điểm danh và nộp đánh giá tổng thể."""
    other_uid = get_or_create_secondary_user(db_session, member_user.id)
    now = datetime.now()
    # Admin tạo meeting nhưng gán member làm Trainer
    payload_m = {
        "title": f"Trainer Owned Meeting {uuid.uuid4().hex[:6]}",
        "start_time": (now - timedelta(hours=1)).isoformat(),
        "end_time": (now + timedelta(hours=1)).isoformat(),
        "enable_evaluation": True,
        "trainer_ids": [member_user.id],
        "trainee_ids": [],
    }
    create_res = admin_client.post("/api/v1/meetings", json=payload_m)
    assert create_res.status_code == 201
    meeting_id = create_res.json()["data"]["id"]

    # Đổi created_by thành other_uid (chứng minh member_user không phải creator)
    db_session.execute(
        text("UPDATE meetings SET created_by = :uid WHERE id = :mid"),
        {"uid": other_uid, "mid": meeting_id},
    )
    db_session.commit()

    try:
        # Member (Trainer của meeting) gửi đánh giá tổng thể buổi học -> Thành công (201)
        eval_payload = {
            "scores": [
                {"criteria_code": "ORGANIZATION", "score": 5},
                {"criteria_code": "TRAINEE_ENGAGEMENT", "score": 4},
                {"criteria_code": "CONTENT_QUALITY", "score": 5},
                {"criteria_code": "FACILITIES_SUPPORT", "score": 4},
            ],
            "general_feedback": "Buổi học diễn ra tốt đẹp",
        }
        eval_res = member_client.post(
            f"/api/v1/meetings/{meeting_id}/evaluations/overall",
            json=eval_payload,
        )
        assert eval_res.status_code == 201
        assert eval_res.json()["is_success"] is True

        # Member (Trainer của meeting) cập nhật trạng thái participant -> Thành công
        status_res = member_client.put(
            f"/api/v1/meetings/{meeting_id}/participants/{member_user.id}/status",
            json={"status": "JOINED"},
        )
        assert status_res.status_code == 200
        assert status_res.json()["is_success"] is True
    finally:
        admin_client.delete(f"/api/v1/meetings/{meeting_id}")
