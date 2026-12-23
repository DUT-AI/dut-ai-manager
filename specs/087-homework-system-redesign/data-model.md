# Data Model: Homework System Redesign (Quiz ↔ Manage)

**Feature**: `087-homework-system-redesign` | **Date**: 2026-12-20

## 1. Entity & Schema Changes (PostgreSQL / Alembic)

- **Migration Revision ID**: `055_hw_redesign_deadlines_mode` (30 ký tự, $\le 32$ ký tự theo Constitution, `down_revision = "054_rbac_role_flags"`).

### 1.1. Table `homeworks`
| Column | Type | Nullable | Default | Notes |
|---|---|---|---|---|
| `id` | `Integer` (PK) | No | Auto | Giữ nguyên |
| `title` | `String(255)` | No | — | Giữ nguyên |
| `link` | `String(500)` | Yes | `NULL` | URL bài học trên Quiz |
| `slug` | `String(255)` | Yes | `NULL` | Slug bài học trên Quiz |
| **`deadline`** *(MỚI)* | `TIMESTAMPTZ` | **No** | Backfilled | **Hạn nộp chung** khởi tạo ban đầu (UTC). Backfill từ `MIN(homework_assignees.deadline)` hoặc `created_at`. |
| **`selection_mode`** *(MỚI)* | `String(20)` | **No** | `'ALL'` (legacy) / `'SELECTED'` (app) | `'SELECTED'` (chỉ định bài con) hoặc `'ALL'` (lấy toàn bộ bài con của Lesson). |
| `requires_coding` | `Boolean` | No | `true` | Không bị ghi đè bởi sync |
| `requires_game` | `Boolean` | No | `false` | Không bị ghi đè bởi sync |
| `last_synced_at` | `TIMESTAMPTZ` | Yes | `NULL` | Thời điểm đồng bộ gần nhất |

### 1.2. Table `homework_exercises`
Giữ nguyên schema hiện có (`id`, `homework_id`, `exercise_id`, `title`, `order_index`, `is_active`, timestamps, unique `(homework_id, exercise_id)`).
- `is_active = True`: bài con bắt buộc phải đạt để hoàn thành phần Coding.
- `is_active = False`: bài con đã bị Quiz gỡ bỏ hoặc admin bỏ chọn khi sửa bài tập (xóa mềm, giữ nguyên lịch sử nộp).

### 1.3. Table `homework_assignees`
Giữ nguyên schema hiện có (`id`, `homework_id`, `user_id`, `deadline TIMESTAMPTZ NOT NULL`, audit timestamps).
- `deadline`: **Hạn nộp cá nhân** của học viên. Khởi tạo bằng `homeworks.deadline`; khi đơn xin gia hạn được duyệt chỉ cập nhật cột này.
- Cờ dẫn xuất (không lưu DB): `is_deadline_extended = assignee.deadline > homework.deadline`.

### 1.4. Table `homework_submissions`
| Column | Change | Notes |
|---|---|---|
| `is_passed` | **Đổi `default=False`, `server_default="false"`** | Fail-closed; luôn được tính bởi Domain Policy của Manage, không nhận từ Quiz. |
| `details` (`SubmissionDetailsJSON`) | Mở rộng Value Objects (tương thích dữ liệu cũ) | Xem mục 2 bên dưới. |

## 2. Strongly-Typed Value Objects (`app/homework/domain/value_objects.py`)

### `CodingSubmissionDetails` (`ConfigDict(frozen=True)`)
- `submission_id: str | None = None`
- `original_filename: str | None = None`
- `grading_status: str | None = None` *(chuẩn hóa từ `grading_status` hoặc `status` của Quiz)*
- `status: str | None = None` *(giữ đọc tương thích bản ghi JSON cũ)*
- `score_details: str | None = None`
- `source: str = "webhook"` (`"webhook"` | `"manual_sync"` | `"worker_reconcile"`)

### `GameSubmissionDetails` (`ConfigDict(frozen=True)`)
- `session_id: str | None = None`
- `final_score: float | None = None`
- `gold: int = 0`
- `attempt_count: int = 1`
- `is_completed: bool = False`
- `answered_count: int = 0`
- `total_questions: int = 0`
- `correct_count: int = 0`
- `is_game_over: bool = False` *(thua cuộc / hết mạng)*
- `remaining_lives: int | None = None`
- `source: str = "webhook"`

## 3. Domain Validation & State Transitions

### 3.1. `is_passed` Evaluation Rules (SSOT)
```text
Coding is_passed:
  grading_status.upper() in {"GRADED", "COMPLETED", "EVALUATED", "PASSED", "ACCEPTED"}
  AND score is not None
  AND score >= 7.0

Game is_passed:
  is_completed is True
  AND total_questions > 0
  AND answered_count >= total_questions
  AND is_game_over is False
  AND (remaining_lives is None OR remaining_lives > 0)
```

### 3.2. Homework Overall Status State Machine
- `NOT_STARTED`: Chưa đạt phần bắt buộc nào (`total_coding_completed == 0` và `not game_submitted`).
- `IN_PROGRESS`: Đạt một phần (ví dụ `0 < total_coding_completed < total_coding_required`, hoặc xong Coding nhưng chưa xong Game, hoặc xong Game nhưng chưa xong Coding).
- `COMPLETED`: Đạt 100% các phần bắt buộc (`requires_coding => active_exercises non-empty AND all active exercises passed`; `requires_game => at least 1 passed game`).
- `TimelinessStatus`:
  - Khi `COMPLETED`: `ON_TIME` nếu `completed_at <= assignee.deadline`, ngược lại `LATE`.
  - Khi chưa `COMPLETED`: `OVERDUE` nếu `now > assignee.deadline`, ngược lại `UPCOMING`.

### 3.3. Invariant Constraints
- Không cho phép tạo/cập nhật `Homework` với `requires_coding = False` và `requires_game = False`.
- Không cho phép tạo `Homework` với `requires_coding = True` mà không có ít nhất 1 `HomeworkExercise` hợp lệ từ Quiz.
- `HomeworkSubmission` là append-only; cập nhật chỉ xảy ra khi trùng `external_submission_id` (ví dụ chuyển từ `PENDING` sang `GRADED` kèm `score`), lúc đó `is_passed` được tính lại hoàn toàn bởi Domain Policy.
