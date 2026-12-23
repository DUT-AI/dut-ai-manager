# Contract: Manage Homework REST API & RBAC

**Feature**: `087-homework-system-redesign` | **Date**: 2026-12-20

## 1. RBAC Matrix (`app/homework/controller.py`)

| Endpoint | Method | Required Permission / Rule | Notes |
|---|---|---|---|
| `/api/v1/homeworks/quiz/lessons` | `GET` | `HomeworkPermission.CREATE` or `UPDATE` | Proxy tìm kiếm Lesson từ Quiz |
| `/api/v1/homeworks/quiz/lessons/{slug}/catalog` | `GET` | `HomeworkPermission.CREATE` or `UPDATE` | Proxy metadata + danh sách bài con từ Quiz |
| `/api/v1/homeworks` | `GET` | `HomeworkPermission.MANAGE` | Danh sách bài tập quản trị (kèm `deadline` chung) |
| `/api/v1/homeworks` | `POST` | `HomeworkPermission.CREATE` | Tạo bài tập mới + `selected_exercise_ids` + `deadline` chung |
| `/api/v1/homeworks/{id}` | `GET` | `HomeworkPermission.MANAGE` | Chi tiết bài tập + danh mục bài con + assignees |
| `/api/v1/homeworks/{id}` | `PUT` | `HomeworkPermission.UPDATE` | Sửa bài tập, danh sách bài con chỉ định, hạn chung |
| `/api/v1/homeworks/{id}` | `DELETE` | `HomeworkPermission.DELETE` | Xóa bài tập |
| `/api/v1/homeworks/{id}/submission-status` | `GET` | `HomeworkPermission.MANAGE` | Bảng ma trận học viên tổng hợp |
| `/api/v1/homeworks/{id}/users/{user_id}/submissions` | `GET` | `HomeworkPermission.MANAGE` **hoặc** `current_user.user_id == user_id` | Lịch sử nộp bài chi tiết (kèm `user_deadline`) |
| `/api/v1/homeworks/report/unsubmitted` | `GET` | `HomeworkPermission.MANAGE` | Báo cáo chưa nộp (có `assigned_count`, không N+1) |
| `/api/v1/homeworks/report/unsubmitted/{user_id}` | `GET` | `HomeworkPermission.MANAGE` **hoặc** `current_user.user_id == user_id` | Danh sách bài nợ của 1 user |
| `/api/v1/homeworks/{id}/sync` | `POST` | `HomeworkPermission.MANAGE` **hoặc** assignee của bài tập | Đồng bộ thủ công (luôn mở kể cả khi đã hoàn thành) |
| `/api/v1/homeworks/me` | `GET` | `HomeworkPermission.READ` | Danh sách bài tập của tôi (dùng hạn cá nhân) |
| `/api/v1/homeworks/me/{id}` | `GET` | `HomeworkPermission.READ` | Chi tiết bài tập của tôi (dùng hạn cá nhân) |
| `/api/v1/homeworks/me/sync` | `POST` | `HomeworkPermission.READ` | Đồng bộ các bài tập của tôi |
| `/api/v1/homeworks/webhook/submission` | `POST` | `requireManageApiKey()` | Webhook duy nhất nhận submission từ Quiz |

**Endpoints bị xóa bỏ hoàn toàn (Principle X — Zero legacy aliases):**
- `POST /api/v1/homeworks/{homework_id}/submissions` (lỗ hổng cho user thường tự ghi submission).
- `GET /api/v1/homeworks/users/{user_id}/submissions` (route alias bị lỗi logic gán `user_id` làm `homework_id`).

## 2. Updated Request / Response DTOs

### 2.1. `HomeworkCreate` & `HomeworkUpdate`
```json
{
  "title": "Tuần 1: Linear Regression",
  "slug": "ml-linear-regression",
  "link": "/lessons/ml-linear-regression",
  "deadline": "2026-12-25T16:59:00Z",
  "requires_coding": true,
  "requires_game": true,
  "selection_mode": "SELECTED",
  "selected_exercise_ids": ["ex-001", "ex-002", "ex-003"],
  "assignee_ids": [1, 2, 3],
  "force_override_deadlines": false
}
```

### 2.2. `HomeworkSubmissionStatusResponse` (Admin Tracking Matrix)
- Giữ `coding_exercises: list[ExerciseSummaryDTO]` (tỉ lệ hoàn thành từng bài con) và `total_completed_count: int`.
- `homework_deadline: datetime` *(MỚI — hạn nộp chung của bài tập)*.
- `students: list[StudentHomeworkDetailDTO]` *(nguồn dữ liệu chính cho bảng ma trận 1 bảng)*:
  - `user_id: int`, `name: str | None`, `avatar_url: str | None`
  - `completion_status: "NOT_STARTED" | "IN_PROGRESS" | "COMPLETED"` *(MỚI)*
  - `timeliness_status: "UPCOMING" | "ON_TIME" | "LATE" | "OVERDUE"` *(MỚI)*
  - `completed_at: datetime | None` *(MỚI)*
  - `deadline: datetime` *(MỚI — hạn nộp cá nhân của học viên)*
  - `is_deadline_extended: bool` *(MỚI — `deadline > homework_deadline`)*
  - `total_coding_required: int`, `total_coding_completed: int`, `coding_status: str`, `coding_is_late: bool`, `coding_submitted_at: datetime | None`
  - `coding_exercises: list[StudentExerciseStatusDTO]`
  - `game_is_submitted: bool`, `game_is_late: bool`, `game_submitted_at: datetime | None`, `game_score: float | None`

### 2.3. `HomeworkReportResponse` (Báo cáo chưa nộp)
- `user_id: int`
- `owner: UserRef`
- `assigned_count: int` *(MỚI — tổng số bài được giao; `0` => hiển thị "Chưa được giao bài")*
- `unsubmitted_count: int`
