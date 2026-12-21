# Data Model: 088-monthly-title-calculation

**Date**: 2026-12-21 | **Spec**: [spec.md](./spec.md)

## 1. Database Schema Changes

### Table: `monthly_user_stats` (Altered via Alembic `056`)

| Column | Type | Nullable | Default | Description |
| --- | --- | --- | --- | --- |
| `id` | `INTEGER` (PK) | No | Auto | Khóa chính |
| `user_id` | `INTEGER` (FK `users.id`) | No | — | Thành viên |
| `month` | `INTEGER` | No | — | Tháng (`1..12`, theo `Asia/Ho_Chi_Minh`) |
| `year` | `INTEGER` | No | — | Năm (`2000..2100`, theo `Asia/Ho_Chi_Minh`) |
| `total_activity_hours` | `DOUBLE PRECISION` | No | `0.0` | Tổng giờ tham gia sinh hoạt hợp lệ (làm tròn 2 chữ số) |
| `total_bonus_points` | `INTEGER` | No | `0` | Tổng điểm thưởng ròng từ `bonus_points` |
| `late_count` | `INTEGER` | No | `0` | Số lượt `MEETING_LATE` chưa gỡ phạt |
| `absent_count` | `INTEGER` | No | `0` | Số lượt `MEETING_ABSENCE` chưa gỡ phạt |
| `violation_count` | `INTEGER` | No | `0` | Tổng số vi phạm đang hiệu lực (`GREATEST(0, SUM(weight_delta))`) |
| **`violation_penalty_points`** *(NEW)* | `INTEGER` | No | `0` | Tổng điểm phạt của mọi `CHARGE` chưa bị `WAIVER` theo bảng trọng số SSOT |
| `assigned_title` | `VARCHAR(50)` | Yes | `NULL` | Danh hiệu: `Tích cực` \| `Bình thường` \| `Hoạt động kém` \| `Chưa hoạt động` |
| `created_at` | `TIMESTAMPTZ` | No | `NOW()` | Thời điểm tạo (UTC) |
| `updated_at` | `TIMESTAMPTZ` | No | `NOW()` | Thời điểm cập nhật gần nhất (UTC) |

**Constraints**:
- `UNIQUE (user_id, month, year)` — đảm bảo UPSERT lũy đẳng.

**Migration Backfill (`056_add_violation_penalty_points_to_monthly_stats.py`)**:
- Thêm cột `violation_penalty_points INTEGER NOT NULL DEFAULT 0`.
- Cập nhật giá trị khởi tạo an toàn cho các bản ghi lịch sử: `UPDATE monthly_user_stats SET violation_penalty_points = 2 * late_count + 5 * absent_count`.

---

## 2. Domain Policy & Value Objects (`app/report/domain/title_scoring.py`)

### Violation Penalty Weights (SSOT)

| `ViolationSourceType` | Penalty Points |
| --- | --- |
| `MEETING_ABSENCE` | `5` |
| `HOMEWORK_OVERDUE` | `3` |
| `DUTY_OVERDUE` | `3` |
| `MEETING_LATE` | `2` |
| `MEETING_EVAL_OVERDUE` | `2` |
| `MANUAL` / `LEGACY_IMPORT` / other active `CHARGE` | `2` |

### Title Evaluation Rules

```text
if (
    total_activity_hours == 0
    and total_bonus_points == 0
    and late_count == 0
    and absent_count == 0
    and violation_count == 0
):
    return "Chưa hoạt động"

total_score = total_bonus_points - violation_penalty_points

if violation_count >= 3:
    return "Hoạt động kém"
if total_score > 30:
    return "Tích cực"
return "Bình thường"
```

---

## 3. Application DTOs (`backend/app/report/application/dtos.py`)

### `ParticipationReportDto` (Updated)
- Bổ sung trường: `violation_penalty_points: int = 0`
- `total_points = total_bonus_points - violation_penalty_points`

### `TitleReportItemDto` (Unchanged shape, updated calculation)
- `user: UserSummaryDto`
- `title: str | None`
- `total_points: int` — bằng `total_bonus_points - violation_penalty_points`
- `violation_count: int`
- `hours: float`

### `RecalculateMonthlyStatsUserResultDto` *(NEW — internal/cron notification support)*
- `user_id: int`
- `user_name: str`
- `assigned_title: str`
- `total_activity_hours: float`
- `total_bonus_points: int`
- `violation_penalty_points: int`
- `total_score: int`
- `violation_count: int`

### `RecalculateMonthlyStatsResultDto` (Existing)
- `month: int`
- `year: int`
- `processed_users: int`
- `title_counts: dict[str, int]`
