# API & Notification Contracts: 088-monthly-title-calculation

## 1. HTTP API Contracts (`/api/v1/reports`)

### 1.1 `POST /api/v1/reports/recalculate-monthly-stats`

Tính lại thống kê hoạt động tháng và gán danh hiệu cho toàn bộ thành viên `ACTIVE`.

- **Authorization**: Yêu cầu quyền `report:read_all` (`403 Forbidden` nếu không đủ quyền, `401 Unauthorized` nếu chưa đăng nhập).
- **Query Parameters**:
  - `month` (`int`, required, `1 <= month <= 12`)
  - `year` (`int`, required, `2000 <= year <= 2100`)
- **Response `200 OK`**:
```json
{
  "is_success": true,
  "status_code": 200,
  "message": "Đã thống kê và tính lại danh hiệu tháng 12/2026",
  "data": {
    "month": 12,
    "year": 2026,
    "processed_users": 42,
    "title_counts": {
      "Tích cực": 12,
      "Bình thường": 20,
      "Hoạt động kém": 4,
      "Chưa hoạt động": 6
    }
  }
}
```

### 1.2 `GET /api/v1/reports/participation?month=&year=&user_id=`

- **Response item (`ParticipationReportDto`)**:
  - Giữ toàn bộ trường hiện có và bổ sung `violation_penalty_points: int`.
  - `total_bonus_points`: Tổng điểm cộng ròng từ `bonus_points`.
  - `violation_count`: Tổng vi phạm hiệu lực (`GREATEST(0, SUM(weight_delta))`).
  - `violation_penalty_points`: Tổng điểm phạt của mọi `CHARGE` chưa gỡ `WAIVER` theo bảng trọng số SSOT.
  - `total_points`: `total_bonus_points - violation_penalty_points`.
  - `weekly_frequency`: `len(active_weeks_vn) / total_iso_weeks_in_month`.
  - `on_time_rate`: `max(0.0, 1.0 - late_count / total_sessions)` (nếu `total_sessions > 0`, ngược lại `1.0`).

### 1.3 `GET /api/v1/reports/titles?month=&year=`

- **Response item (`TitleReportItemDto`)**:
  - `total_points`: `total_bonus_points - violation_penalty_points` (có thể âm, `0`, hoặc dương).
  - Sắp xếp cố định: `Tích cực` → `Bình thường` → `Hoạt động kém` → `Chưa hoạt động`, sau đó theo `total_points DESC`, sau đó `user.name ASC`.

---

## 2. Worker Cron & Notification Contracts

### 2.1 Cron Job Schedule (`worker/worker_app/settings.py`)
- **Function**: `cron_monthly_title_finalize`
- **Schedule**: `hour=17, minute=5, second=0` (UTC) = `00:05` giờ Việt Nam (`Asia/Ho_Chi_Minh`).
- **Execution Guard**:
  1. Kiểm tra `now_vn.day == 1`; nếu khác ngày 1 thì bỏ qua.
  2. Redis lock key: `dut_ai:worker:cron:monthly_title_finalize:{prev_year}-{prev_month:02d}` (`nx=True`, `ex=172800`).

### 2.2 Per-User Notification Payload
- **Target**: Từng thành viên `ACTIVE` đã được chốt danh hiệu tháng liền trước.
- **Title**: `Kết quả danh hiệu tháng {MM}/{YYYY}: {assigned_title}`
- **Fields**:
  - `Danh hiệu`: `{assigned_title}`
  - `Giờ sinh hoạt`: `{hours}h`
  - `Điểm tổng`: `{+score hoặc score}` (Điểm cộng `+{bonus}` / Phạt `-{penalty}`)
  - `Vi phạm hiệu lực`: `{violation_count}`
- **Action URL**: `/dashboard/activity-reports`

### 2.3 Discord Club Summary Notification (`DISCORD_TITLE_ROOM_ID`)
- **Target**: Kênh Discord cấu hình tại `settings.DISCORD_TITLE_ROOM_ID` (bỏ qua nếu rỗng).
- **Title**: `Tổng kết danh hiệu hoạt động tháng {MM}/{YYYY}`
- **Fields**:
  - `Tổng thành viên`: `{processed_users}`
  - `Tích cực`: `{count}`
  - `Bình thường`: `{count}`
  - `Hoạt động kém`: `{count}`
  - `Chưa hoạt động`: `{count}`
  - `Thành viên Tích cực tiêu biểu` (tối đa 5 người điểm tổng cao nhất, nếu có).
