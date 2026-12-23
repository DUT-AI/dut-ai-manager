"""
API Tests for Report Controller (/api/v1/reports).
Covers success responses, 401 Unauthorized, and 422 Unprocessable Entity.
"""

from datetime import date


def test_get_daily_summary_success(api_client):
    """Lấy báo cáo tổng hợp hoạt động hàng ngày."""
    today = date.today().isoformat()
    res = api_client.get(f"/api/v1/reports/daily-summary?date={today}")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert "date" in data["data"]


def test_get_daily_summary_missing_date_returns_422(api_client):
    """Thiếu tham số bắt buộc 'date' phải trả về lỗi 422."""
    res = api_client.get("/api/v1/reports/daily-summary")
    assert res.status_code == 422


def test_get_daily_summary_unauthenticated_returns_401(unauth_client):
    """Chưa đăng nhập khi gọi daily summary phải nhận về 401."""
    today = date.today().isoformat()
    res = unauth_client.get(f"/api/v1/reports/daily-summary?date={today}")
    assert res.status_code == 401


def test_get_monthly_stats_success(api_client):
    """Lấy thống kê hoạt động tháng: MonthlyStatsDto {month, year, activity_dates}."""
    res = api_client.get("/api/v1/reports/monthly-stats?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert data["data"]["month"] == 10
    assert data["data"]["year"] == 2026
    assert isinstance(data["data"]["activity_dates"], list)


def test_get_dashboard_overview_success(api_client):
    """Lấy dữ liệu tổng quan Dashboard cho người dùng."""
    res = api_client.get("/api/v1/reports/dashboard-overview?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True


def test_get_bonus_points_report_success(api_client):
    """Lấy báo cáo xếp hạng điểm cộng."""
    res = api_client.get("/api/v1/reports/bonus-points?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True


def test_get_violations_report_success(api_client):
    """Lấy báo cáo xếp hạng vi phạm."""
    res = api_client.get("/api/v1/reports/violations?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True


def test_get_permission_requests_report_success(api_client):
    """Lấy báo cáo xếp hạng đơn xin phép theo người dùng."""
    res = api_client.get("/api/v1/reports/permission-requests?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"]["items"], list)


def test_get_permission_requests_report_items_have_status_breakdown(api_client):
    """Không lọc tham số: mỗi item xếp hạng phải có total_requests và
    status_breakdown đầy đủ 4 trạng thái."""
    res = api_client.get("/api/v1/reports/permission-requests")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    items = data["data"]["items"]
    assert isinstance(items, list)
    for index, item in enumerate(items):
        assert item["rank"] == index + 1
        assert item["total_requests"] > 0
        assert item["details_count"] == item["total_requests"]
        assert set(item["status_breakdown"]) == {
            "SUBMITTED",
            "APPROVED",
            "REJECTED",
            "CANCELLED",
        }


def test_get_permission_requests_report_as_member_returns_403(member_client):
    """Thành viên không có quyền report:read_all phải nhận về 403."""
    res = member_client.get("/api/v1/reports/permission-requests")
    assert res.status_code == 403


def test_get_titles_report_success(api_client):
    """Lấy báo cáo danh hiệu các tháng."""
    res = api_client.get("/api/v1/reports/titles?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"], list)


def test_get_current_title_success(api_client, mock_current_user):
    """Lấy danh hiệu hiện tại của user."""
    res = api_client.get(f"/api/v1/reports/users/{mock_current_user.id}/current-title")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True


def test_get_participation_analysis_success(api_client, mock_current_user):
    """Phân tích tỉ lệ tham gia: GET /reports/participation?user_id=... (list)."""
    res = api_client.get(
        "/api/v1/reports/participation"
        f"?month=10&year=2026&user_id={mock_current_user.id}"
    )
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"], list)


def test_get_participation_leaderboard_success(api_client):
    """Bảng xếp hạng tham gia: GET /reports/leaderboard?month&year (list)."""
    res = api_client.get("/api/v1/reports/leaderboard?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"], list)


def test_get_activity_trend_success(api_client):
    """Lấy dữ liệu xu hướng hoạt động theo tuần/tháng."""
    res = api_client.get("/api/v1/reports/activity-trend?month=10&year=2026")
    assert res.status_code == 200
    data = res.json()
    assert data["is_success"] is True
    assert isinstance(data["data"], list)
