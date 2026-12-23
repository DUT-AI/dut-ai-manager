# Research & Architecture Decisions: Homework System Redesign (Quiz ↔ Manage)

**Feature**: `087-homework-system-redesign` | **Date**: 2026-12-20

## Decision 1: Manage-Owned `is_passed` Calculation (Fail-Closed, Zero Default `True`)

- **Decision**: Xóa hoàn toàn trường `is_passed` khỏi `HomeworkSubmissionWebhookIn` và không đọc `is_passed` từ Quiz API. Bổ sung 2 pure domain functions trong `app/homework/domain/evaluation_rules.py`:
  - `evaluate_coding_submission_passed(grading_status: str | None, score: float | None) -> bool`: chỉ trả `True` khi `grading_status.strip().upper() in COMPLETED_CODING_STATUSES` (`{"GRADED", "COMPLETED", "EVALUATED", "PASSED", "ACCEPTED"}`) và `score is not None and score >= 7.0`.
  - `evaluate_game_submission_passed(is_completed: bool, answered_count: int | None, total_questions: int | None, is_game_over: bool | None, remaining_lives: int | None) -> bool`: chỉ trả `True` khi `is_completed is True`, `total_questions is not None and total_questions > 0`, `answered_count is not None and answered_count >= total_questions`, `is_game_over is False`, và (`remaining_lives is None or remaining_lives > 0`).
  - Đổi DB default cột `homework_submissions.is_passed` thành `server_default="false"` và sửa `frontend/src/features/homework/utils/submissionUtils.ts` dùng `Boolean(raw.is_passed)` (xóa fallback `score >= 5 : true`).
- **Rationale**: Quiz chỉ là hệ thống chấm thô và không gửi `is_passed`. Khi trước đây mặc định `is_passed=True` ở 3 tầng (Pydantic DTO, SQLAlchemy column, Frontend normalizer), bất kỳ lỗi payload hoặc bài chưa chấm xong đều biến thành "Hoàn thành". Fail-closed loại bỏ 100% false-positive.
- **Alternatives considered**:
  - *Để Quiz tự gửi `is_passed`*: Bị bác bỏ vì Quiz không có trường này và tiêu chuẩn đạt (score >= 7, không thua mạng) là quy định nghiệp vụ thuộc về Manage.
  - *Lưu raw rồi chỉ tính động khi đọc*: Bị bác bỏ vì `homework_submissions.is_passed` đang được dùng rộng rãi trong DTO, timeline và các truy vấn đọc; tính và lưu lúc ingest (cộng thêm khả năng recompute khi sync) đảm bảo nhất quán và đọc nhanh.

## Decision 2: Dual Deadlines (`homeworks.deadline` vs `homework_assignees.deadline`)

- **Decision**: Khôi phục cột `homeworks.deadline` (`DateTime(timezone=True)`, `NOT NULL`) làm **hạn nộp chung khởi tạo ban đầu**, đồng thời giữ nguyên `homework_assignees.deadline` (`DateTime(timezone=True)`, `NOT NULL`) làm **hạn nộp cá nhân của từng học viên**.
  - Backfill migration: với các `homeworks` hiện có trong DB, backfill `homeworks.deadline = COALESCE((SELECT MIN(deadline) FROM homework_assignees WHERE homework_id = homeworks.id), homeworks.created_at)` trước khi đặt `NOT NULL`.
  - Khi cập nhật `homeworks.deadline` qua `UpdateHomeworkCommandHandler`:
    - Nếu `force_override_deadlines = False`: chỉ cập nhật `homework_assignees.deadline` cho các học viên có `assignee.deadline == old_homework.deadline` (chưa gia hạn riêng); giữ nguyên hạn cá nhân của các học viên đã được gia hạn/delay.
    - Nếu `force_override_deadlines = True`: cập nhật toàn bộ `homework_assignees.deadline = new_deadline`.
  - Trong `StudentHomeworkDetailDTO`, trả thêm `deadline: datetime` (hạn cá nhân) và `is_deadline_extended: bool` (`assignee.deadline > homework.deadline`).
- **Rationale**: Trước đây spec `039` bỏ `homeworks.deadline` và lấy `MIN(assignee.deadline)` thay thế, dẫn đến không phân biệt được ai được gia hạn so với hạn gốc và modal lịch sử dùng sai hạn chung cho học viên đã gia hạn.
- **Alternatives considered**:
  - *Chỉ lưu `is_extended` boolean trên `homework_assignees`*: Không đủ vì khi admin muốn xem lại hạn gốc ban đầu của bài tập nếu mọi học viên đều đã đổi hạn thì không còn mốc tham chiếu.

## Decision 3: Lesson Search Proxy & Selective Exercise Assignment (`selection_mode`)

- **Decision**:
  - Thêm cột `homeworks.selection_mode` (`String(20)`, default `"SELECTED"`, server_default `"ALL"` cho dữ liệu cũ đã tồn tại) để phân biệt bài tập chỉ định tập con bài tập (`SELECTED`) với bài tập lấy toàn bộ bài con của Lesson (`ALL`).
  - Thêm 2 endpoint proxy trên Manage (`GET /api/v1/homeworks/quiz/lessons?search=&page=&page_size=` và `GET /api/v1/homeworks/quiz/lessons/{slug}/catalog`) gọi `QuizApiClient` để Frontend không bao giờ gọi trực tiếp Quiz API hoặc lộ `QUIZ_WEBHOOK_SECRET`.
  - `HomeworkCreate` nhận thêm `selected_exercise_ids: list[str] | None = None`. Khi `requires_coding=True`:
    - Bắt buộc gọi `quiz_api.get_lesson_exercises(slug)` (không nuốt exception). Nếu danh sách rỗng hoặc `selected_exercise_ids` không khớp ít nhất 1 bài con hợp lệ trên Quiz → raise `ValidationDomainError` (fail-fast).
    - Nếu `selected_exercise_ids` được truyền (không rỗng) → đặt `selection_mode="SELECTED"` và chỉ lưu các bài con được chọn vào `homework_exercises`. Nếu `None` → `selection_mode="ALL"` và lưu toàn bộ bài con của Lesson.
  - Trong `SyncHomeworkFromQuizCommandHandler`:
    - **Không bao giờ** ghi đè `homework.requires_coding` hoặc `homework.requires_game`.
    - Nếu `get_lesson_exercises(slug)` lỗi/timeout → giữ nguyên `homework_exercises` hiện tại.
    - Nếu thành công: cập nhật `title`/`order_index` cho các bài con đang quản lý; đánh dấu `is_active=False` cho bài con bị Quiz xóa; chỉ tự thêm bài con mới của Quiz khi `homework.selection_mode == "ALL"`.
- **Rationale**: Đáp ứng trực tiếp yêu cầu chọn 3/5 bài từ Lesson và khóa chặt 2 nguyên nhân gây false-positive (tạo bài rỗng `homework_exercises` và sync tự tắt `requires_coding`/`requires_game`).
- **Alternatives considered**:
  - *Frontend gọi trực tiếp Quiz API*: Bị bác bỏ vì vi phạm bảo mật (cần API key) và CORS.

## Decision 4: 3-Layer Synchronization & Pre-Overdue Worker Reconciliation

- **Decision**:
  1. **Layer 1 — Webhook Realtime**: `POST /api/v1/homeworks/webhook/submission` (yêu cầu `requireManageApiKey`) tính `is_passed` bằng Domain Policy và upsert idempotent.
  2. **Layer 2 — Worker Reconciliation**:
     - Thêm cron task `reconcile_active_homeworks` trên Leader Worker (`worker/`) chạy định kỳ (ví dụ mỗi 30 phút) cho các bài tập đang mở hoặc quá hạn trong vòng 3 ngày gần nhất.
     - Trong `CheckOverdueHomeworkCommandHandler.execute()`: trước khi đánh giá các `due_assignments` của `target_date`, gọi `SyncHomeworkFromQuizCommandHandler.execute(hw_id)` (có bắt lỗi theo từng `hw_id` để không chặn các bài khác, nhưng ghi log warning rõ ràng) cho từng `homework_id` duy nhất đến hạn.
  3. **Layer 3 — Manual Sync Always Available**: Giữ nút Đồng bộ thủ công cho Admin (`HomeworkPage`, `HomeworkDetailPage`) và **bỏ điều kiện `!isCompleted`** trên `HomeworkCard` & `MyHomeworkDetailPage` để học viên luôn đồng bộ lại được.
- **Rationale**: Đảm bảo realtime UX qua webhook, chống phạt oan 100% khi webhook rớt mạng trước giờ quét quá hạn, và cho phép tự phục hồi bằng tay bất cứ lúc nào.

## Decision 5: Admin Tracking Matrix, Report N+1 Elimination & RBAC Hardening

- **Decision**:
  - **Admin Tracking**: Mở rộng `StudentHomeworkDetailDTO` với `completion_status`, `timeliness_status`, `completed_at`, `deadline`, `is_deadline_extended`, `coding_submitted_at`, `game_is_game_over`, `game_answered_count`, `game_total_questions`. Frontend `HomeworkDetailPage` chuyển sang **1 bảng ma trận học viên duy nhất** (`HomeworkStudentMatrixTable`) + `SubmissionHistoryModal` nhận `deadline={historyUser.deadline}` (hạn cá nhân).
  - **Báo cáo (`GetUnsubmittedHomeworkReportQueryHandler`)**: Thay vòng lặp `2N+1` queries bằng 4 batch queries cố định (`list_active_user_ids` + `get_summaries_by_ids`, `get_all` homeworks, `get_all_assignees_grouped`, `get_all_submissions` + `get_active_by_homework_ids`), trả thêm `assigned_count: int` trên `HomeworkReportResponse`.
  - **RBAC (`controller.py`)**:
    - Xóa `POST /homeworks/{homework_id}/submissions` và route alias lỗi `GET /users/{user_id}/submissions`.
    - Các endpoint quản trị (`GET /homeworks`, `GET /homeworks/{id}`, `GET /homeworks/{id}/submission-status`, `GET /homeworks/report/unsubmitted`, `GET /homeworks/report/unsubmitted/{user_id}`, `GET /homeworks/quiz/*`) yêu cầu `HomeworkPermission.MANAGE` (riêng `GET /homeworks/{id}/users/{user_id}/submissions` cho phép `MANAGE` hoặc `current_user.user_id == user_id`; `POST /homeworks/{id}/sync` cho phép `MANAGE` hoặc học viên đang là assignee của bài tập đó).
- **Rationale**: Tuân thủ Nguyên tắc II (Explicit `AuthPrincipal` & Permission Catalog), Nguyên tắc VII (CQRS hiệu năng cao) và Nguyên tắc X (Zero redundant aliases).
