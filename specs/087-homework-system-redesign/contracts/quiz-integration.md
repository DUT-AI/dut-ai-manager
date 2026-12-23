# Contract: Quiz ↔ Manage Integration API

**Feature**: `087-homework-system-redesign` | **Date**: 2026-12-20

> **Nguyên tắc cốt lõi:** Quiz **KHÔNG** gửi trường `is_passed`. Quiz chỉ cung cấp nội dung bài học và dữ liệu chấm thô; Manage tự tính `is_passed` bằng Domain Policy SSOT.

## 1. Quiz API Endpoints (Manage Pulls from Quiz)

Header bắt buộc: `Authorization: Bearer <QUIZ_WEBHOOK_SECRET>`, `Content-Type: application/json`.

### 1.1. `GET /api/v1/lessons` *(Mới — phục vụ tìm kiếm Lesson trên Form Manage)*
- **Query params:** `search: str | None`, `page: int = 1`, `page_size: int = 20`
- **Response (`200 OK`):**
```json
{
  "data": [
    {
      "slug": "ml-linear-regression",
      "name": "Linear & Logistic Regression",
      "url": "/lessons/ml-linear-regression",
      "has_coding": true,
      "coding_count": 5,
      "has_game": true,
      "game_question_count": 15
    }
  ],
  "total": 42
}
```

### 1.2. `GET /api/v1/lessons/{slug}/metadata`
```json
{
  "slug": "ml-linear-regression",
  "name": "Linear & Logistic Regression",
  "has_coding": true,
  "has_game": true,
  "coding_count": 5,
  "game_question_count": 15,
  "is_ready": true
}
```

### 1.3. `GET /api/v1/lessons/{slug}/exercises`
```json
{
  "exercises": [
    {
      "id": "ex-001",
      "title": "Bài 1: Gradient Descent cơ bản",
      "order_index": 1
    }
  ]
}
```

### 1.4. `GET /api/v1/homeworks/{slug}/submissions-for-sync` (Coding Raw Data)
```json
{
  "data": [
    {
      "submission_id": "sub-991",
      "user_id": 42,
      "exercise_id": "ex-001",
      "exercise_title": "Bài 1: Gradient Descent cơ bản",
      "submitted_at": "2026-12-20T09:30:00Z",
      "grading_status": "GRADED",
      "score": 8.5,
      "attempt_number": 2,
      "original_filename": "solution.py",
      "score_details": "8/10 test cases passed"
    }
  ]
}
```
- **Lưu ý:** Không có trường `is_passed`. Nếu Quiz cũ trả `status` thay vì `grading_status`, Manage map `grading_status = sub.get("grading_status") or sub.get("status")`.

### 1.5. `GET /api/v1/game/{slug}/sessions-for-sync` (Game Raw Data)
```json
{
  "data": [
    {
      "session_id": "gs-501",
      "user_id": 42,
      "completed_at": "2026-12-20T09:45:00Z",
      "is_completed": true,
      "answered_count": 15,
      "total_questions": 15,
      "correct_count": 13,
      "is_game_over": false,
      "remaining_lives": 2,
      "final_score": 1300,
      "gold": 250,
      "attempt_count": 1
    }
  ]
}
```
- **Lưu ý:** Quiz trả cả các session thua cuộc (`is_game_over: true`, `remaining_lives: 0`) hoặc chưa xong để Manage ghi nhận lịch sử chơi và tính `is_passed = false`.

## 2. Webhook Endpoint (Quiz Pushes to Manage)

### `POST /api/v1/homeworks/webhook/submission`
- **Auth:** `requireManageApiKey()` (`secrets.compare_digest` với `QUIZ_WEBHOOK_SECRET`).
- **Payload Coding (`type: "CODING"`):**
```json
{
  "lesson_slug": "ml-linear-regression",
  "user_id": 42,
  "type": "CODING",
  "submission_id": "sub-991",
  "exercise_id": "ex-001",
  "exercise_title": "Bài 1: Gradient Descent cơ bản",
  "submitted_at": "2026-12-20T09:30:00Z",
  "grading_status": "GRADED",
  "score": 8.5,
  "attempt_number": 2,
  "original_filename": "solution.py"
}
```
- **Payload Game (`type: "GAME"`):**
```json
{
  "lesson_slug": "ml-linear-regression",
  "user_id": 42,
  "type": "GAME",
  "submission_id": "gs-501",
  "submitted_at": "2026-12-20T09:45:00Z",
  "score": 1300,
  "attempt_number": 1,
  "details": {
    "session_id": "gs-501",
    "is_completed": true,
    "answered_count": 15,
    "total_questions": 15,
    "correct_count": 13,
    "is_game_over": false,
    "remaining_lives": 2,
    "final_score": 1300,
    "gold": 250
  }
}
```
- **Contract Guarantee:** `HomeworkSubmissionWebhookIn` **KHÔNG** khai báo field `is_passed`. Manage tính `is_passed` bằng `evaluate_coding_submission_passed` / `evaluate_game_submission_passed` trước khi persist.
- **Idempotency:** Khớp `external_submission_id` (hoặc `(homework_id, user_id, type, exercise_id, submitted_at)` khi thiếu `external_submission_id`) để cập nhật khi bài chuyển từ `PENDING` sang `GRADED`.
