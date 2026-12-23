# Danh sách Tác vụ (Tasks): PHA 4 — Xây lại Tầng Tài nguyên Nghiệp vụ Gốc (`meeting`, `homework`, `duty`)

**Input**: Design documents from `/specs/081-phase4-core-resources/`
**Prerequisites**: [plan.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/081-phase4-core-resources/plan.md), [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/081-phase4-core-resources/spec.md), [research.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/081-phase4-core-resources/research.md), [data-model.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/081-phase4-core-resources/data-model.md), [phase4-contracts.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/081-phase4-core-resources/contracts/phase4-contracts.md)

**Format**: `[ID] [P?] [Story] Description`
- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn thành)
- **[Story]**: Ánh xạ tới User Story trong `spec.md` (`US1` = `meeting`, `US2` = `homework`, `US3` = `duty`)

---

## Phase 1: Setup & Mở rộng Contract `user`

**Purpose**: Bổ sung phương thức tra cứu người dùng theo mã thẻ điểm danh trên `UserQueryPort` để `meeting` hỗ trợ quét thẻ ESP32 mà không vi phạm ranh giới module `user`.

- [X] T001 Mở rộng `UserQueryPort` trong `backend/app/user/contracts.py` với `get_summary_by_card_code(card_code: str) -> UserSummaryDto | None` và hiện thực hóa truy vấn bất đồng bộ tương ứng trong `backend/app/user/infrastructure/query_port.py`

---

## Phase 2: User Story 1 — Module `meeting` (Tier 4, `depends_on: ["user", "team"]`) 🎯 MVP

**Goal**: Di cư hoàn toàn `meeting` sang Full Async + CQRS + Self-Contained Roster (`meetings.version`, `has_excused_absence`, `excused_late_until`), xóa sạch mọi phụ thuộc vào `permission_request`, hiện thực hóa `MeetingQueryPort` và `MeetingEnrollmentPort` an toàn đồng thời (`FOR UPDATE`).

**Independent Test**: Tạo buổi sinh hoạt có `max_seats = 1`, bắn 2 yêu cầu `enroll_trainee` đồng thời (chỉ 1 thành công, 1 `CapacityExceededError`), kiểm chứng `transfer_trainee` rollback nguyên tử khi buổi đích đầy, điểm danh ESP32/QR lũy đẳng, và kiểm tra ghế trống 100% nội bộ.

- [X] T002 [US1] Chuẩn hóa `Meeting(AggregateRoot[int])`, `MeetingParticipant`, `MeetingEvaluation`, `MeetingOverallEvaluation` và `AttendancePolicy` trong `backend/app/meeting/domain/` (`meeting.py`, `participant.py`, `evaluation.py`, `attendance_policy.py`, `entity.py`) với self-roster (`available_seats`, `enroll_trainee`, `cancel_trainee_enrollment`, `mark_excused_absence`, `revoke_excused_absence`, `set_excused_late_arrival`, `clear_excused_late_arrival`, `check_in`, `update_schedule`) phát sinh các Integration Events trong `contracts.py` (0 `hasattr`/`getattr`)
- [X] T003 [US1] Cô lập ORM models trong `backend/app/meeting/infrastructure/model.py` (map đầy đủ `meetings.version`, `has_excused_absence`, `excused_late_until`; xóa hoàn toàn `from app.user.infrastructure.model import UserModel` và mọi `relationship("UserModel")`)
- [X] T004 [US1] Viết lại toàn bộ Async Repositories (dùng `AsyncSession`, khóa `FOR UPDATE` theo thứ tự `min/max ID` + kiểm tra `version` cho thao tác ghi danh/chuyển ca) trong `backend/app/meeting/infrastructure/repositories/` (`meeting_repository.py`, `participant_repository.py`, `meeting_evaluation_repository.py`, `meeting_overall_evaluation_repository.py`)
- [X] T005 [US1] Triển khai `SqlMeetingQueryPort` (Pure Async SQL Projection tự tính ghế trống 100% nội bộ từ `meeting_participants.has_excused_absence`) và `SqlMeetingEnrollmentPort` (dùng `AsyncUnitOfWork` + khóa đồng thời) trong `backend/app/meeting/infrastructure/ports_impl.py`
- [X] T006 [P] [US1] Chuẩn hóa internal ports (`backend/app/meeting/application/ports.py`), async SSE broker không dùng static EventBus (`backend/app/meeting/application/sse_broker.py`), và frozen Pydantic V2 schemas trong `backend/app/meeting/schemas/` (`meeting_schemas.py`, `participant_schemas.py`, `evaluation_schemas.py`)
- [X] T007 [P] [US1] Triển khai các Command Handlers quản lý buổi họp & điểm danh (dùng `AsyncUnitOfWork` + `DomainError`) trong `backend/app/meeting/application/commands/` (`create_meeting.py`, `update_meeting.py`, `delete_meeting.py`, `checkin.py`, `checkin_with_card.py` qua `UserQueryPort.get_summary_by_card_code`, `checkout.py`, `batch_check_in.py`, `update_participant_status.py`)
- [X] T008 [P] [US1] Triển khai các Command Handlers đánh giá & tác vụ kiểm tra định kỳ trong `backend/app/meeting/application/commands/` (`submit_trainee_evaluation.py`, `submit_meeting_overall_evaluation.py`, `check_meeting_attendance.py`, `check_evaluation_deadline.py`)
- [X] T009 [P] [US1] Triển khai các Pure Async SQL Query Handlers (làm giàu thông tin user/team qua `UserQueryPort` & `TeamQueryPort`, 0 `PermissionRequestRepository`) trong `backend/app/meeting/application/queries/` (`list_meetings.py`, `get_meeting_by_id.py`, `get_upcoming_meetings_with_seats.py`, `calculate_current_capacity.py`, `get_meeting_evaluation_summary.py`, `get_meeting_overall_evaluation.py`, `get_my_evaluation_result.py`)
- [X] T010 [US1] Cập nhật các controllers trong `backend/app/meeting/controllers/` (`meeting_controller.py`, `attendance_controller.py`, `evaluation_controller.py`, `dependencies.py`) và `backend/app/meeting/controller.py` sang 100% Async + Dishka + `AuthPrincipal`
- [X] T011 [US1] Cập nhật `backend/app/meeting/providers.py` (`MeetingProvider` đăng ký `MeetingQueryPort`, `MeetingEnrollmentPort`, repos, SSE broker, command/query handlers) và xóa toàn bộ các file legacy `backend/app/meeting/application/*_use_case.py`, `event_handlers.py`, `sse_handler.py` cũ

**Checkpoint**: Module `meeting` hoàn thiện độc lập, tự tính ghế trống 100% nội bộ, sẵn sàng cho `duty` và Pha 5.

---

## Phase 3: User Story 2 — Module `homework` (Tier 4, `depends_on: ["user", "team"]`)

**Goal**: Di cư hoàn toàn `homework` sang Full Async + CQRS, giữ nguyên SSOT đánh giá trên `Homework` AggregateRoot, chuyển đồng bộ Quiz/Game sang `httpx.AsyncClient`, và hiện thực hóa `HomeworkQueryPort` + `HomeworkDeadlinePort`.

**Independent Test**: Tạo bài tập với hạn nộp riêng từng assignee, nộp bài và đánh giá SSOT trên AggregateRoot, gia hạn/khôi phục hạn nộp qua `HomeworkDeadlinePort` không ảnh hưởng assignee khác, và xác nhận `HomeworkAssignedEvent`/`HomeworkGradedEvent`/`HomeworkOverdueDetectedEvent` trong Outbox.

- [X] T012 [US2] Chuẩn hóa `Homework(AggregateRoot[int])`, `HomeworkAssignee`, `HomeworkExercise`, `HomeworkSubmission` và Value Objects trong `backend/app/homework/domain/` (`entity.py`, `value_objects.py`, `ports/*.py` chuyển sang `async def`) đảm bảo SSOT đánh giá không fallback hai đường và phát sinh Integration Events trong `contracts.py`
- [X] T013 [US2] Cô lập ORM models trong `backend/app/homework/infrastructure/model.py` (không import ORM module khác, đảm bảo cột JSON dùng `TypeDecorator` định kiểu mạnh) và chuyển `backend/app/homework/infrastructure/quiz_api.py` sang `httpx.AsyncClient` bất đồng bộ
- [X] T014 [US2] Viết lại 4 Async Repositories trên `AsyncSession` trong `backend/app/homework/infrastructure/` (`homework_repository.py`, `homework_assignee_repository.py`, `homework_exercise_repository.py`, `homework_submission_repository.py`) và cập nhật in-memory repos (`in_memory/*.py`) sang `async def`
- [X] T015 [US2] Triển khai `SqlHomeworkQueryPort` và `SqlHomeworkDeadlinePort` (`extend_assignee_deadline`, `restore_assignee_deadline` dùng `AsyncUnitOfWork`) trong `backend/app/homework/infrastructure/ports_impl.py`
- [X] T016 [P] [US2] Chuẩn hóa frozen Pydantic V2 DTOs trong `backend/app/homework/application/dtos/` (`common.py`, `homework_dtos.py`, `submission_dtos.py`, `report_dtos.py`) đảm bảo Non-Null Contract DTOs
- [X] T017 [P] [US2] Triển khai các Command Handlers (dùng `AsyncUnitOfWork` + `DomainError`) trong `backend/app/homework/application/commands/` (`create_homework.py`, `update_homework.py`, `delete_homework.py`, `record_submission.py`, `sync_homework.py`, `sync_my_unsubmitted_homeworks.py`, `rescan_all_homeworks.py`, `backfill_homework_exercises.py`, `check_overdue_homework.py`)
- [X] T018 [P] [US2] Triển khai các Pure Async SQL Query Handlers (làm giàu user/team qua `UserQueryPort` & `TeamQueryPort`) trong `backend/app/homework/application/queries/` (`get_homeworks_paged.py`, `get_homework_detail.py`, `get_my_homework_detail.py`, `get_user_homeworks.py`, `get_homework_submission_status.py`, `get_user_homework_submissions.py`, `get_unsubmitted_homeworks_for_user.py`, `get_unsubmitted_homework_report.py`)
- [X] T019 [US2] Cập nhật `backend/app/homework/controller.py` sang 100% Async + Dishka + `AuthPrincipal`
- [X] T020 [US2] Cập nhật `backend/app/homework/providers.py` (`HomeworkProvider` đăng ký `HomeworkQueryPort`, `HomeworkDeadlinePort`, repos, `QuizApiClient`, command/query handlers) và xóa toàn bộ các file legacy `backend/app/homework/application/*_use_case.py` và `event_handlers.py` cũ

**Checkpoint**: Module `homework` hoàn thiện độc lập, SSOT sạch, mở cổng `HomeworkDeadlinePort` cho Pha 5.

---

## Phase 4: User Story 3 — Module `duty` (Tier 5, `depends_on: ["user", "team", "meeting"]`)

**Goal**: Di cư hoàn toàn `duty` sang Full Async + CQRS, cô lập `CleaningDutyModel` với `DutyChecklistJSON` `TypeDecorator`, hiện thực hóa `DutyQueryPort`, và triển khai Outbox Consumers phản ứng với `TraineeEnrolledInMeetingEvent` & `MeetingScheduleUpdatedEvent` từ `meeting`.

**Independent Test**: Tạo lịch trực gắn với buổi họp, nộp minh chứng và duyệt/từ chối, mô phỏng `TraineeEnrolledInMeetingEvent` / `MeetingScheduleUpdatedEvent` chạy qua Outbox Worker để xác nhận `duty` xử lý lũy đẳng và gửi thông báo qua `AsyncNotificationDispatcher`.

- [X] T021 [US3] Chuẩn hóa `CleaningDuty(AggregateRoot[int])`, `DutyChecklistItem` (frozen VO), `DutyStatus` trong `backend/app/duty/domain/entity.py` (sửa cảnh báo Pydantic `@field_validator` `parse_team_id` và phát sinh `DutyScheduledEvent`, `DutyEvidenceSubmittedEvent`, `DutyOverdueDetectedEvent`)
- [X] T022 [US3] Cô lập `CleaningDutyModel` trong `backend/app/duty/infrastructure/model.py` (xóa hoàn toàn `relationship("Meeting")` và `relationship("UserModel")`, thay `checklist: Mapped[list[dict]]` bằng `DutyChecklistJSON(TypeDecorator)` định kiểu `list[DutyChecklistItem]`)
- [X] T023 [US3] Viết lại `AsyncDutyRepository` trong `backend/app/duty/infrastructure/repository.py` và triển khai `SqlDutyQueryPort` (làm giàu `team_names` qua `TeamQueryPort`) trong `backend/app/duty/infrastructure/query_port.py`
- [X] T024 [P] [US3] Chuẩn hóa frozen Pydantic V2 DTOs trong `backend/app/duty/application/dtos.py` và triển khai Command Handlers trong `backend/app/duty/application/commands/` (`create_duty.py`, `update_duty.py`, `delete_duty.py`, `toggle_duty_schedule.py`, `submit_duty_evidence.py`, `approve_duty.py`, `reject_duty.py`, `check_overdue_duties.py`)
- [X] T025 [P] [US3] Triển khai Pure Async SQL Query Handlers (làm giàu thông tin user/team/meeting qua `UserQueryPort`, `TeamQueryPort`, `MeetingQueryPort`) trong `backend/app/duty/application/queries/` (`list_duties.py`, `get_duty_by_id.py`, `get_my_duties.py`, `get_active_duties_by_meeting.py`)
- [X] T026 [P] [US3] Triển khai các Outbox Event Handlers lũy đẳng trong `backend/app/duty/application/event_handlers/` (`on_trainee_enrolled.py`, `on_meeting_schedule_updated.py`, `on_duty_scheduled.py` dùng `AsyncNotificationDispatcher`, `UserQueryPort`, `MeetingQueryPort`)
- [X] T027 [US3] Cập nhật `backend/app/duty/controller.py` sang 100% Async + Dishka + `AuthPrincipal`
- [X] T028 [US3] Cập nhật `backend/app/duty/providers.py` (`DutyProvider` đăng ký `DutyQueryPort`, repos, command/query/event handlers) và xóa toàn bộ các file legacy `backend/app/duty/application/*_use_case.py` và `backend/app/duty/notification_handler.py`

**Checkpoint**: Module `duty` hoàn thiện độc lập, nhận sự kiện tự động từ `meeting` qua Outbox Worker.

---

## Phase 5: Wiring, Worker Crons, Hàng rào Kiến trúc & Cổng khóa Pha 4 (Exit Gate)

**Purpose**: Kết nối 3 module vào Gateway & Worker, đăng ký 4 Leader Cron Jobs, khóa cứng `tach.toml`, viết integration + concurrency tests trên PostgreSQL thật và chạy toàn bộ cổng kiểm định.

- [X] T029 Đăng ký `MeetingProvider`, `HomeworkProvider`, `DutyProvider` và gắn 3 routers (`/api/v1/meetings`, `/api/v1/homeworks`, `/api/v1/duties`) trong `backend/app/main.py`
- [X] T030 Đăng ký 3 providers, Outbox consumers (`meeting.trainee_enrolled.v1`, `meeting.schedule_updated.v1`, `duty.scheduled.v1`) và 4 Leader Cron Jobs (`meeting_attendance_end_of_day`, `meeting_evaluation_overdue`, `homework_overdue_scan`, `duty_overdue_scan`) trong `backend/app/worker/main.py`
- [X] T031 Thêm `"app/meeting"`, `"app/homework"`, `"app/duty"` vào `strict_enforced_paths` trong `backend/tach.toml` và cập nhật kiểm tra kiến trúc nếu cần
- [X] T032 [P] Viết bộ integration & concurrency tests Full Async trên PostgreSQL thật trong `backend/tests/integration/phase4/` (`conftest.py`, `test_meeting_roster_and_concurrency.py`, `test_homework_ssot_and_deadlines.py`, `test_duty_and_meeting_outbox.py`)
- [X] T033 Chạy toàn bộ cổng kiểm định Pha 4 theo `quickstart.md`: `pytest tests/architecture/ tests/unit/architecture/ tests/integration/phase2/ tests/integration/phase3/ tests/integration/phase4/ -v`, `ruff check`, và `ty check` (bao gồm `app/shared/providers.py`)

---

## Dependencies & Execution Order

### Thứ tự Phụ thuộc theo Pha (Strict DAG Order)
1. **Phase 1 (T001)** $\rightarrow$ Mở rộng `UserQueryPort.get_summary_by_card_code`.
2. **Phase 2 (`meeting` — T002–T011)** và **Phase 3 (`homework` — T012–T020)** $\rightarrow$ Cùng ở Tier 4 (`depends_on: ["user", "team"]`), có thể triển khai **song song** sau khi xong Phase 1.
3. **Phase 4 (`duty` — T021–T028)** $\rightarrow$ Tier 5 (`depends_on: ["user", "team", "meeting"]`), triển khai sau khi xong Phase 2 (`meeting`).
4. **Phase 5 (Wiring, Crons & Exit Gate — T029–T033)** $\rightarrow$ Sau khi hoàn tất cả 3 module.

### Cơ hội Thực thi Song song (Parallel Opportunities)
- Cấp module: **Phase 2 (`meeting`)** và **Phase 3 (`homework`)** chạy song song hoàn toàn.
- Bên trong từng module: nhóm DTOs/Schemas, Command Handlers, Query Handlers và Event Handlers đều gắn `[P]` chạy song song sau khi xong Domain + Infrastructure của module đó.

## Implementation Strategy

- **MVP First**: Hoàn thành `T001` $\rightarrow$ `meeting` (`T002`–`T011`) để thông luồng tự tính ghế trống + khóa đồng thời + điểm danh ESP32/QR.
- **Parallel & Incremental**: Triển khai `homework` (`T012`–`T020`) song song với `meeting`, tiếp nối `duty` (`T021`–`T028`), và chốt Phase 5 (`T029`–`T033`) với concurrency tests + `tach`/`ruff`/`ty`.

---

## Phase 6: Convergence

- [X] T034 Loại bỏ `# noqa: BLE001` trong `parse_client_time_to_utc` tại `backend/app/meeting/application/support.py` bằng cách bắt đúng nhóm ngoại lệ cụ thể `(ValueError, TypeError)` per Constitution XX (contradicts)
- [X] T035 Loại bỏ `# noqa: BLE001` trong khối tổng hợp âm thanh TTS tại `backend/app/meeting/application/commands/checkin_with_card.py` bằng cách bắt đúng ngoại lệ cụ thể (ví dụ `(OSError, RuntimeError, TimeoutError, ValueError)`) per Constitution XX (contradicts)
- [X] T036 Loại bỏ `# noqa: C901` khỏi `create_app()` tại `backend/app/main.py` bằng cách tách đăng ký exception handlers/middleware ra helper riêng per Constitution XX (contradicts)
- [X] T037 Loại bỏ `__getitem__` dùng `getattr(self, item)` và kiểu `Any` khỏi `HomeworkWebhookResponse` tại `backend/app/homework/application/dtos/submission_dtos.py` (cập nhật call sites dùng thuộc tính tường minh) per Constitution XIII (contradicts)
- [X] T038 Loại bỏ `hasattr(submission_type, "value")` trong `find_submission_match` tại `backend/app/homework/infrastructure/homework_submission_repository.py`, thay bằng kiểm tra kiểu tường minh `SubmissionType` per Constitution XIII (contradicts)
- [X] T039 Khởi động PostgreSQL/Docker và chạy lại `pytest tests/integration/phase4/ -v` (đảm bảo 0 `SKIPPED`, toàn bộ integration & concurrency tests pass trên PostgreSQL thật) per SC-001 & SC-003 (partial)

