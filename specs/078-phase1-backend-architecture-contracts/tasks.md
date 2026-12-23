---

description: "Danh sách tác vụ triển khai cho Pha 1 — Chốt Thiết kế Đích Toàn cục, Hợp đồng Ranh giới 16 Modules & Lược đồ Dữ liệu Thế hệ mới"
---

# Tasks: Pha 1 — Chốt Thiết Kế Đích Toàn Cục, Hợp Đồng Ranh Giới 16 Modules & Lược Đồ Dữ Liệu Thế Hệ Mới

**Input**: Design documents from `/specs/078-phase1-backend-architecture-contracts/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/module-contracts.md`, `contracts/domain-errors-and-rest-v2.md`, `quickstart.md`

**Tests**: Có bao gồm bộ kiểm thử kiến trúc AST (`test_architecture_fitness.py`), kiểm thử đối soát nâng/hạ cấp migration (`test_phase1_migrations_and_backfill.py`) và kiểm thử từ điển lỗi chuẩn (`test_domain_errors_and_principal.py`) theo cổng khóa bắt buộc của mô hình thác nước.

**Organization**: Tác vụ được nhóm theo từng User Story trong `spec.md` (`US1`, `US2`, `US3`) để triển khai và nghiệm thu độc lập từng trụ cột của Pha 1.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác tệp, không phụ thuộc tác vụ chưa hoàn thành)
- **[Story]**: Nhãn User Story tương ứng (`[US1]`, `[US2]`, `[US3]`)
- Tất cả tác vụ đều chỉ rõ đường dẫn tệp tuyệt đối từ gốc repository.

---

## Phase 1: Setup (Chuẩn bị & Xác nhận Baseline)

**Purpose**: Kiểm tra head Alembic hiện tại (`049_reconcile_legacy_attendance`), xác nhận baseline unit tests đang xanh và tạo cây thư mục test kiến trúc cho Pha 1.

- [X] T001 Xác nhận Alembic head đơn nhất `049_reconcile_legacy_attendance` và khởi tạo gói kiểm thử kiến trúc tại `backend/tests/architecture/__init__.py` cùng `backend/tests/unit/architecture/__init__.py`

---

## Phase 2: Foundational (Hạt nhân Kiểu tĩnh & Định danh Thuần khiết)

**Purpose**: Xây dựng hạt nhân lỗi cơ sở, cấu hình hằng số dùng chung và làm sạch `AuthPrincipal` khỏi phụ thuộc FastAPI để cả 16 tệp `contracts.py` ở `US1` và hệ thống lỗi ở `US3` dùng chung an toàn.

**⚠️ CRITICAL**: Phải hoàn tất Phase 2 trước khi bắt đầu các User Story.

- [X] T002 [P] Bổ sung cấu hình chuẩn `VIOLATION_CHECK_DELAY_DAYS: int = 1` vào `Settings` để gỡ bỏ phụ thuộc ngược từ `meeting`/`homework` sang `violation` trong `backend/app/core/config.py`
- [X] T003 Khởi tạo lớp gốc `DomainError(Exception)` (`error_code: str`, `message: str`, `details: dict[str, str | int | float | bool | None]`) và `ForbiddenError` (`error_code = "FORBIDDEN"`) thuần Python (0 import từ `fastapi`/`starlette`/`sqlalchemy`) trong `backend/app/shared/domain/exceptions.py`
- [X] T004 Làm sạch `AuthPrincipal` sang bất biến `ConfigDict(frozen=True)`, xóa bỏ hoàn toàn `from fastapi import status` và `BadRequestException`, thay bằng `raise ForbiddenError("Thao tác chỉ dành cho tài khoản người dùng cá nhân")` tại property `user_id` trong `backend/app/core/principal.py`

**Checkpoint**: `AuthPrincipal` và `DomainError` gốc đã hoàn toàn độc lập giao vận — các User Story `US1`, `US2`, `US3` có thể triển khai song song hoặc tuần tự.

---

## Phase 3: User Story 1 - Khóa cứng ranh giới và cổng hợp đồng giao tiếp một chiều cho toàn bộ 16 phân hệ nghiệp vụ (Priority: P1) 🎯 MVP

**Goal**: Thiết lập biểu đồ DAG 10 bậc (0 vòng lặp) cho toàn bộ 16 modules trong `backend/tach.toml`, xây dựng đủ 16 tệp `backend/app/<module>/contracts.py` thuần kiểu tĩnh (Frozen DTOs, Async `Protocol` Ports mang `AuthPrincipal`, Frozen Integration Events) và khóa cứng bằng bộ kiểm thử Fitness Functions AST.

**Independent Test**: Chạy `pytest backend/tests/architecture/test_architecture_fitness.py -v` xác nhận DAG 16 modules không có chu trình, đủ 16 tệp `contracts.py` hợp lệ, và 0 tệp nào import từ `fastapi`, `starlette`, `sqlalchemy`, `.infrastructure.` hay `.application.`.

### Implementation for User Story 1

- [X] T005 [US1] Tạo cấu hình ranh giới kiến trúc khai báo đầy đủ 16 modules theo DAG 10 bậc (`user` -> `rbac`/`team` -> `auth` -> `meeting`/`homework` -> `duty` -> `permission_request` -> `violation`/`bonus_point` -> `zalo`/`billing`/`expense` -> `reminder`/`report` -> `chatbot`), `interfaces = ["contracts.py"]` và danh sách `strict_enforced_paths` trong `backend/tach.toml`
- [X] T006 [US1] Tạo hợp đồng Bậc 1 (`depends_on: []`) gồm `UserSummaryDto`, `UserContactDto`, `UserQueryPort` (`get_summary`, `get_summaries_by_ids`, `get_contact`, `list_active_user_ids`) và `UserRegisteredEvent`, `UserDeactivatedEvent`, `UserTimezoneUpdatedEvent` trong `backend/app/user/contracts.py`
- [X] T007 [P] [US1] Tạo hợp đồng Bậc 2 (`depends_on: ["user"]`) gồm `RoleSummaryDto`, `ActorAuthorizationDto`, `ApiKeyPrincipalDto`, `RbacQueryPort`, `RbacAssignmentPort` trong `backend/app/rbac/contracts.py`
- [X] T008 [P] [US1] Tạo hợp đồng Bậc 2 (`depends_on: ["user"]`) gồm `TeamSummaryDto` và `TeamQueryPort` (`get_team`, `get_teams_by_ids`, `get_user_team_ids`) trong `backend/app/team/contracts.py`
- [X] T009 [US1] Tạo hợp đồng Bậc 3 (`depends_on: ["user", "rbac"]`) gồm `AuthenticatedSessionDto`, `TokenVerifierPort` và `AccountCreatedEvent`, `PasswordResetRequestedEvent` trong `backend/app/auth/contracts.py`
- [X] T010 [P] [US1] Tạo hợp đồng Bậc 4 (`depends_on: ["user", "team"]`) gồm `MeetingSummaryDto`, `ParticipantEnrollmentDto`, `MeetingQueryPort`, `MeetingEnrollmentPort` (`enroll_trainee`, `cancel_trainee_enrollment`, `transfer_trainee`, `revert_transfer`, `mark_excused_absence`, `revoke_excused_absence`, `set_excused_late_arrival`, `clear_excused_late_arrival`) và 8 Integration Events của `meeting` trong `backend/app/meeting/contracts.py`
- [X] T011 [P] [US1] Tạo hợp đồng Bậc 4 (`depends_on: ["user", "team"]`) gồm `HomeworkSummaryDto`, `UserHomeworkComplianceDto`, `HomeworkQueryPort`, `HomeworkDeadlinePort` (`extend_assignee_deadline`, `restore_assignee_deadline`) và `HomeworkAssignedEvent`, `HomeworkGradedEvent`, `HomeworkOverdueDetectedEvent` trong `backend/app/homework/contracts.py`
- [X] T012 [US1] Tạo hợp đồng Bậc 5 (`depends_on: ["user", "team", "meeting"]`) gồm `DutyScheduleSummaryDto`, `DutyQueryPort` và `DutyScheduledEvent`, `DutyEvidenceSubmittedEvent`, `DutyOverdueDetectedEvent` trong `backend/app/duty/contracts.py`
- [X] T013 [US1] Tạo hợp đồng Bậc 6 (`depends_on: ["user", "meeting", "homework"]`) gồm `PermissionStatusLiteral`, `PermissionCategoryLiteral`, `PermissionRequestSummaryDto`, `PermissionQueryPort` và `PermissionRequestSubmittedEvent`, `PermissionRequestApprovedEvent`, `PermissionRequestRejectedEvent`, `PermissionRequestCancelledEvent` trong `backend/app/permission_request/contracts.py`
- [X] T014 [P] [US1] Tạo hợp đồng Bậc 7 (`depends_on: ["user", "meeting", "homework", "duty", "permission_request"]`) gồm `ViolationEntryTypeLiteral`, `ViolationLedgerEntryDto`, `UserViolationBalanceDto`, `ViolationQueryPort` và `ViolationChargedEvent`, `ViolationWaivedEvent` trong `backend/app/violation/contracts.py`
- [X] T015 [P] [US1] Tạo hợp đồng Bậc 7 (`depends_on: ["user", "meeting", "homework", "duty"]`) gồm `BonusEntryTypeLiteral`, `BonusLedgerEntryDto`, `UserBonusBalanceDto`, `BonusPointQueryPort` và `BonusPointAwardedEvent`, `BonusPointReversedEvent` trong `backend/app/bonus_point/contracts.py`
- [X] T016 [P] [US1] Tạo hợp đồng Bậc 8 (`depends_on: ["user"]`) gồm `ZaloDeliveryResultDto` và `ZaloMessagingPort` trong `backend/app/zalo/contracts.py`
- [X] T017 [P] [US1] Tạo hợp đồng Bậc 8 (`depends_on: ["user", "team", "violation"]`) gồm `InvoiceSummaryDto`, `BillingQueryPort` và `InvoiceCreatedEvent`, `InvoicePaidEvent` trong `backend/app/billing/contracts.py`
- [X] T018 [P] [US1] Tạo hợp đồng Bậc 8 (`depends_on: ["user", "team"]`) gồm `ExpenseSummaryDto` và `ExpenseQueryPort` trong `backend/app/expense/contracts.py`
- [X] T019 [P] [US1] Tạo hợp đồng Bậc 9 (`depends_on: ["user", "team", "meeting", "homework", "duty", "permission_request", "violation", "bonus_point", "billing", "zalo"]`) gồm `PlainTextNotificationDto` và `NotificationDispatchPort` trong `backend/app/reminder/contracts.py`
- [X] T020 [P] [US1] Tạo hợp đồng Bậc 9 (`depends_on: ["user", "team", "meeting", "homework", "permission_request", "violation", "bonus_point", "billing", "expense"]`) gồm `MemberMonthlySummaryDto` và `ReportQueryPort` trong `backend/app/report/contracts.py`
- [X] T021 [US1] Tạo hợp đồng Bậc 10 (`depends_on: ["user", "meeting", "homework", "duty", "permission_request", "violation", "bonus_point", "billing", "report"]`) gồm `ChatSessionSummaryDto` đóng khóa đỉnh DAG trong `backend/app/chatbot/contracts.py`

### Tests for User Story 1

- [X] T022 [US1] Viết bộ kiểm thử Architecture Fitness Functions bằng `tomllib` + `ast` kiểm chứng: (1) DAG trong `tach.toml` đủ 16 modules và 0 cycles qua sắp xếp tô-pô, (2) mọi import giữa các `contracts.py` tuân thủ đúng `depends_on`, (3) 0 import từ `fastapi`/`starlette`/`sqlalchemy`/`.infrastructure.`/`.application.` trong `strict_enforced_paths`, (4) mọi DTO/Event đều `frozen=True` và mọi phương thức Port đều là `async def` trong `backend/tests/architecture/test_architecture_fitness.py`

**Checkpoint**: User Story 1 hoàn tất — ranh giới 16 modules đã khóa cứng bằng kiểm thử AST tự động.

---

## Phase 4: User Story 2 - Chuẩn hóa lược đồ dữ liệu đích một lần duy nhất kèm chuyển đổi bảo toàn 100% dữ liệu hiệu lực (Priority: P1)

**Goal**: Viết chuỗi 4 bản Alembic migrations nguyên tử (`050` $\rightarrow$ `053`, mọi revision ID `<= 32` ký tự) tạo bảng `outbox_events`, nâng cấp tự chủ ghế ngồi & phép vắng/trễ trên `meetings`/`meeting_participants`, chuyển `permission_requests` sang State Machine, và chuyển `violations` + `bonus_points` sang 2 Sổ cái Bất biến độc lập với Option B cleanup + Zero-Loss Backfill và `downgrade()` an toàn.

**Independent Test**: Chạy `pytest backend/tests/unit/architecture/test_phase1_migrations_and_backfill.py -v` xác minh upgrade `049 -> 053`, đối soát khớp 100% cả 4 chỉ số hiệu lực (ghế trống, đơn hợp lệ, tổng vi phạm hiệu lực kèm bảo toàn `invoice_items.reference_id`, tổng điểm thưởng hiệu lực) và downgrade `053 -> 049` thành công.

### Implementation for User Story 2

- [X] T023 [US2] Tạo migration `revision = "050_create_outbox_events"` (`down_revision = "049_reconcile_legacy_attendance"`, 24 ký tự) khởi tạo bảng `outbox_events` (`id UUID PK`, `event_type VARCHAR(150) NOT NULL`, `aggregate_type VARCHAR(80) NOT NULL`, `aggregate_id VARCHAR(64) NOT NULL`, `payload JSONB NOT NULL`, `status VARCHAR(20) NOT NULL DEFAULT 'PENDING'`, `retry_count INT NOT NULL DEFAULT 0`, `max_retries INT NOT NULL DEFAULT 5`, `available_at TIMESTAMPTZ NOT NULL`, `processed_at TIMESTAMPTZ NULL`, `last_error TEXT NULL`, `created_at TIMESTAMPTZ NOT NULL`) kèm partial indexes `ix_outbox_events_poll` (`WHERE status = 'PENDING'`), `ix_outbox_events_aggregate`, `ix_outbox_events_dead_letter` (`WHERE status = 'DEAD_LETTER'`) trong `backend/alembic/versions/050_create_outbox_events.py`
- [X] T024 [US2] Tạo migration `revision = "051_meeting_self_roster_v2"` (`down_revision = "050_create_outbox_events"`, 26 ký tự) thêm `meetings.version INTEGER NOT NULL DEFAULT 1`, `meeting_participants.has_excused_absence BOOLEAN NOT NULL DEFAULT FALSE`, `meeting_participants.excused_late_until TIMESTAMPTZ NULL`, index `ix_meeting_participants_seat_calc`, kèm SQL backfill `has_excused_absence` từ `punctuality_status = 'ABSENT_EXCUSED'` hoặc đơn `ABSENCE` (`is_deleted = FALSE`) và backfill `excused_late_until` từ đơn `LATE` mới nhất (`is_deleted = FALSE`) trong `backend/alembic/versions/051_meeting_self_roster_v2.py`
- [X] T025 [US2] Tạo migration `revision = "052_permission_state_machine"` (`down_revision = "051_meeting_self_roster_v2"`, 28 ký tự) thêm `status VARCHAR(30) NOT NULL DEFAULT 'SUBMITTED'`, `decided_by INT NULL FK users.id`, `decided_at TIMESTAMPTZ NULL`, `decision_note VARCHAR(500) NULL`, `cancelled_by INT NULL FK users.id`, `cancelled_at TIMESTAMPTZ NULL`, `cancel_reason VARCHAR(500) NULL`, index `ix_permission_requests_status_category`, backfill `is_deleted = FALSE -> 'APPROVED'` & `is_deleted = TRUE -> 'CANCELLED'`, xóa cột `is_deleted` và hỗ trợ khôi phục `is_deleted` khi `downgrade()` trong `backend/alembic/versions/052_permission_state_machine.py`
- [X] T026 [US2] Tạo migration `revision = "053_violation_bonus_ledgers"` (`down_revision = "052_permission_state_machine"`, 27 ký tự) thực thi Option B cho 2 Sổ cái độc lập: (1) trên `bonus_points` xóa cứng `is_deleted = TRUE`, đổi `date` sang `TIMESTAMPTZ`, chuẩn hóa `type NOT NULL DEFAULT 'OTHER'`, thêm `entry_type VARCHAR(20) NOT NULL DEFAULT 'AWARD'`, `reference_entry_id INT NULL FK bonus_points.id`, `source_type VARCHAR(40) NOT NULL DEFAULT 'MANUAL'`, `source_id VARCHAR(64) NULL`, unique partial index `uq_bonus_points_reversal_per_award` (`WHERE entry_type = 'REVERSAL'`), xóa `is_deleted`; (2) trên `violations` xóa cứng các dòng `is_deleted = TRUE` không nằm trong `invoice_items.reference_id`, thêm `entry_type VARCHAR(20) NOT NULL DEFAULT 'CHARGE'`, `weight_delta INT NOT NULL DEFAULT 1`, `reference_entry_id INT NULL FK violations.id`, `source_type VARCHAR(40) NOT NULL DEFAULT 'MANUAL'`, `source_id VARCHAR(64) NULL`, tự động sinh bút toán đối ứng `WAIVER` (`weight_delta = -1`) cho các dòng `is_deleted = TRUE` dính `invoice_items`, thêm CHECK constraint & unique partial index `uq_violations_waiver_per_charge` (`WHERE entry_type = 'WAIVER'`), xóa `is_deleted` trong `backend/alembic/versions/053_violation_bonus_ledgers.py`

### Tests for User Story 2

- [X] T027 [US2] Viết bộ kiểm thử chuỗi migrations `050`–`053` xác minh: giới hạn độ dài revision ID `<= 32` ký tự, tính liên tục `down_revision`, thực thi `upgrade` trên dữ liệu lịch sử mẫu (có đơn `ABSENCE`/`LATE` active & deleted, `bonus_points` active & deleted, `violations` active, deleted thường & deleted dính `invoice_items`), đối soát khớp 100% 4 chỉ số hiệu lực trước/sau migration và thực thi `downgrade` an toàn trong `backend/tests/unit/architecture/test_phase1_migrations_and_backfill.py`

**Checkpoint**: User Story 2 hoàn tất — toàn bộ lược đồ dữ liệu đích và logic Zero-Loss Backfill được chứng minh chính xác 100%.

---

## Phase 5: User Story 3 - Thống nhất từ điển lỗi nghiệp vụ và chuẩn hóa hợp đồng giao tiếp đối ngoại v2 sạch từ gốc (Priority: P2)

**Goal**: Hoàn thiện đầy đủ 10 lớp lỗi nghiệp vụ chuẩn trong `DomainError` kèm bảng ánh xạ HTTP status, tiện ích che dấu thông tin nhạy cảm (`SensitivePayloadRedactor`), và gắn global handler cho `DomainError` + redaction vào `main.py` để vừa sẵn sàng cho Pha 2–6 vừa giữ tương thích 100% bộ test hiện tại.

**Independent Test**: Chạy `pytest backend/tests/unit/architecture/test_domain_errors_and_principal.py -v` xác minh toàn bộ 10 lớp `DomainError` ánh xạ đúng `error_code` & HTTP status, `AuthPrincipal` bất biến chặn truy cập `user_id` của API Key bằng `ForbiddenError` (ánh xạ ra HTTP `403`), và `redact_sensitive_data` che sạch mọi khóa mật khẩu/token lồng nhau.

### Implementation for User Story 3

- [X] T028 [P] [US3] Hoàn thiện đầy đủ 10 lớp lỗi nghiệp vụ chuẩn (`DomainError`, `ValidationDomainError` [400], `BusinessRuleViolationError` [422], `EntityNotFoundError` [404], `ResourceConflictError` [409], `CapacityExceededError` [409], `ConcurrencyConflictError` [409], `AuthenticationRequiredError` [401], `ForbiddenError` [403], `InvalidStateTransitionError` [409]) cùng hàm ánh xạ `get_http_status_for_domain_error` trong `backend/app/shared/domain/exceptions.py`
- [X] T029 [P] [US3] Xây dựng tiện ích thuần `redact_sensitive_data` (hỗ trợ đệ quy `dict`, `list`, JSON string cho tập khóa không phân biệt hoa thường `password`, `old_password`, `new_password`, `token`, `access_token`, `refresh_token`, `reset_token`, `secret`, `api_key`, `authorization` -> `"***REDACTED***"`) trong `backend/app/shared/domain/redaction.py`
- [X] T030 [US3] Đăng ký `@_app.exception_handler(DomainError)` trả envelope chuẩn (`is_success: false`, `error_code`, `message`, `details`) và áp dụng `redact_sensitive_data` khi ghi log request body lỗi trong `validation_exception_handler`, `bad_request_exception_handler` và `domain_error_exception_handler` tại `backend/app/main.py`

### Tests for User Story 3

- [X] T031 [US3] Viết unit tests toàn diện cho 10 lớp `DomainError`, bảng ánh xạ HTTP status, `AuthPrincipal` (`frozen=True`, `has_permission`, `ForbiddenError` trên API Key), `redact_sensitive_data` (dict phẳng, dict lồng nhau, JSON body string) và global `DomainError` handler trong `backend/tests/unit/architecture/test_domain_errors_and_principal.py`

**Checkpoint**: User Story 3 hoàn tất — hệ thống lỗi nghiệp vụ chuẩn và bảo mật nhật ký đã sẵn sàng cho toàn bộ Pha 2–7.

---

## Phase 6: Polish & Cross-Cutting Concerns (Khóa Cổng Nghiệm Thu Pha 1)

**Purpose**: Chạy kiểm định toàn diện theo `quickstart.md` và xác nhận Zero Regression trên các bài kiểm thử hiện hành của dự án trước khi chính thức đóng cổng Pha 1.

- [X] T032 Chạy `ruff check` trên toàn bộ tệp mới/chỉnh sửa của Pha 1 (`backend/app/*/contracts.py`, `backend/app/shared/domain/exceptions.py`, `backend/app/shared/domain/redaction.py`, `backend/app/core/principal.py`, `backend/app/core/config.py`, `backend/alembic/versions/05*.py`, `backend/tests/architecture/`, `backend/tests/unit/architecture/`)
- [X] T033 [P] Chạy trọn bộ kiểm thử cổng khóa Pha 1 (`pytest backend/tests/architecture/ backend/tests/unit/architecture/ -v`) và bộ unit tests hiện hành (`pytest backend/tests/unit/ -v`) để xác nhận 0 regression và nghiệm thu toàn bộ tiêu chí trong `specs/078-phase1-backend-architecture-contracts/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Thực thi ngay lập tức.
- **Foundational (Phase 2)**: Phụ thuộc Phase 1 — **CHẶN** các User Stories (vì `AuthPrincipal` bất biến và `DomainError` gốc là hạt nhân dùng chung).
- **User Story 1 (Phase 3 - P1)**: Phụ thuộc Phase 2. Bên trong `US1`, các tệp `contracts.py` đi theo thứ tự bậc DAG 1 $\rightarrow$ 10; các module cùng bậc chạy song song (`[P]`).
- **User Story 2 (Phase 4 - P1)**: Phụ thuộc Phase 2 — **Độc lập hoàn toàn với `US1` và `US3`**, có thể triển khai song song với `US1`. Bên trong `US2`, 4 tệp migrations nối tiếp `T023 (050) -> T024 (051) -> T025 (052) -> T026 (053) -> T027 (Tests)`.
- **User Story 3 (Phase 5 - P2)**: Phụ thuộc Phase 2 — có thể chạy song song với `US1` và `US2`.
- **Polish (Phase 6)**: Phụ thuộc hoàn tất Phase 3, 4, 5.

### Parallel Opportunities

- **Trong US1 (16 `contracts.py`)**:
  - Song song Bậc 2: `T007` (`rbac`), `T008` (`team`)
  - Song song Bậc 4: `T010` (`meeting`), `T011` (`homework`)
  - Song song Bậc 7: `T014` (`violation`), `T015` (`bonus_point`)
  - Song song Bậc 8: `T016` (`zalo`), `T017` (`billing`), `T018` (`expense`)
  - Song song Bậc 9: `T019` (`reminder`), `T020` (`report`)
- **Giữa các Stories**: Sau khi xong `T004` (Phase 2), 3 nhánh `US1` (`T005`–`T022`), `US2` (`T023`–`T027`) và `US3` (`T028`–`T031`) hoàn toàn khác tệp và có thể chạy song song.
- **Trong US3**: `T028` (`exceptions.py`) và `T029` (`redaction.py`) chạy song song.

---

## Parallel Example: User Story 1 (Các Bậc DAG Song Song)

```bash
# Sau khi hoàn tất T006 (app/user/contracts.py - Bậc 1), chạy song song Bậc 2:
Task T007: "Tạo hợp đồng Bậc 2 trong backend/app/rbac/contracts.py"
Task T008: "Tạo hợp đồng Bậc 2 trong backend/app/team/contracts.py"

# Sau Bậc 3, chạy song song Bậc 4:
Task T010: "Tạo hợp đồng Bậc 4 trong backend/app/meeting/contracts.py"
Task T011: "Tạo hợp đồng Bậc 4 trong backend/app/homework/contracts.py"

# Sau Bậc 7, chạy song song cả 3 tệp Bậc 8:
Task T016: "Tạo hợp đồng Bậc 8 trong backend/app/zalo/contracts.py"
Task T017: "Tạo hợp đồng Bậc 8 trong backend/app/billing/contracts.py"
Task T018: "Tạo hợp đồng Bậc 8 trong backend/app/expense/contracts.py"
```

---

## Implementation Strategy

### Waterfall Phase-1 Lock Strategy (Khóa Cứng Toàn Bộ Pha 1 Trước Khi Sang Pha 2)

1. Hoàn thành **Phase 1 + Phase 2** (`T001`–`T004`): Chuẩn hóa hạt nhân `DomainError` gốc, `AuthPrincipal` bất biến và `VIOLATION_CHECK_DELAY_DAYS`.
2. Hoàn thành **Phase 3 — US1** (`T005`–`T022`): Khóa cứng `tach.toml`, toàn bộ 16 `contracts.py` và chạy pass bài kiểm thử kiến trúc AST (`0 cycles`, `0 framework leaks`).
3. Hoàn thành **Phase 4 — US2** (`T023`–`T027`): Xây chuỗi 4 migrations `050`–`053` và chạy pass bài đối soát Zero-Loss Backfill + Downgrade.
4. Hoàn thành **Phase 5 — US3** (`T028`–`T031`): Hoàn thiện 10 lớp `DomainError`, `SensitivePayloadRedactor` và handler tại `main.py`.
5. Hoàn thành **Phase 6 — Gate Verification** (`T032`–`T033`): Kiểm định `ruff` + toàn bộ `pytest` xanh 100% -> **Chính thức đóng cổng Pha 1 và chuyển sang Pha 2 (Full Async Core, UoW, Outbox & Worker)**.
