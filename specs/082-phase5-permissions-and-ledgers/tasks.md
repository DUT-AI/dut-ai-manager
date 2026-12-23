# Danh sách Tác vụ (Tasks): PHA 5 — Tầng Quy trình Đơn từ & Sổ cái Điểm / Vi phạm (`permission_request`, `violation`, `bonus_point`)

**Input**: Design documents from `/specs/082-phase5-permissions-and-ledgers/`
**Prerequisites**: [plan.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/082-phase5-permissions-and-ledgers/plan.md), [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/082-phase5-permissions-and-ledgers/spec.md), [research.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/082-phase5-permissions-and-ledgers/research.md), [data-model.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/082-phase5-permissions-and-ledgers/data-model.md), [phase5-contracts.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/082-phase5-permissions-and-ledgers/contracts/phase5-contracts.md)

**Format**: `[ID] [P?] [Story] Description`
- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn thành)
- **[Story]**: Ánh xạ tới User Story trong `spec.md` (`US1` = `permission_request`, `US2` = `violation`, `US3` = `bonus_point`)

---

## Phase 1: Setup & Cổng Đồng bộ Thống kê Tháng (`UserMonthlyStatsPort`)

**Purpose**: Cung cấp cổng cập nhật nguyên tử bảng `monthly_stats` từ `user` để `violation` và `bonus_point` cập nhật thống kê tháng trong cùng `AsyncUnitOfWork` mà không vi phạm ranh giới module.

- [X] T001 Mở rộng `backend/app/user/contracts.py` với `UserMonthlyStatsPort(Protocol)` (`adjust_violation_count`, `adjust_bonus_points`)
- [X] T002 Triển khai `SqlUserMonthlyStatsPort` (UPSERT nguyên tử trên `AsyncSession`) trong `backend/app/user/infrastructure/monthly_stats_port.py` và đăng ký vào `UserProvider` tại `backend/app/user/providers.py`

---

## Phase 2: User Story 1 — Module `permission_request` (Tier 6, `depends_on: ["user", "meeting", "homework"]`) 🎯 MVP

**Goal**: Di cư hoàn toàn `permission_request` sang State Machine (`SUBMITTED -> APPROVED | REJECTED -> CANCELLED`), `ApprovalPolicy` (`AutoApprovalPolicy`, `ManualApprovalPolicy`), và 6 async strategies chỉ gọi qua `MeetingEnrollmentPort` / `HomeworkDeadlinePort` (xóa sạch 7 repo ngoại lai).

**Independent Test**: Gửi đơn `JOIN_MEETING` / `CHANGE_MEETING` / `ABSENCE` / `LATE` / `POSTPONE` tự động duyệt đồng bộ sang `meeting`/`homework`, từ chối khi hết chỗ, gửi đơn `OTHER` giữ ở `SUBMITTED` để Admin duyệt/từ chối, và hủy đơn hoàn tác trạng thái.

- [X] T003 [US1] Chuẩn hóa `PermissionRequest(AggregateRoot[int])` (State Machine `submit`/`approve`/`reject`/`cancel` ném `InvalidStateTransitionError`), `ApprovalPolicy` (`AutoApprovalPolicy`, `ManualApprovalPolicy`) và Discriminated Union payloads bất biến trong `backend/app/permission_request/domain/` (`entity.py`, `approval_policy.py`, `payloads.py`, `value_objects.py`)
- [X] T004 [US1] Cô lập `PermissionRequestModel` trong `backend/app/permission_request/infrastructure/model.py` (khớp migration `052`: bỏ `is_deleted`, map `status`, `decided_by`, `decided_at`, `decision_note`, `cancelled_by`, `cancelled_at`, `cancel_reason`, dùng `PermissionPayloadJSON(TypeDecorator)` cho cột `payload`, không import ORM module khác)
- [X] T005 [US1] Viết lại `AsyncPermissionRequestRepository` trong `backend/app/permission_request/infrastructure/repository.py` và triển khai `SqlPermissionQueryPort` trong `backend/app/permission_request/infrastructure/query_port.py`
- [X] T006 [P] [US1] Chuẩn hóa internal ports (`backend/app/permission_request/application/ports.py`), frozen schemas (`backend/app/permission_request/schemas.py`), và viết lại 6 async strategies chỉ gọi qua `MeetingEnrollmentPort`/`MeetingQueryPort`/`HomeworkDeadlinePort`/`HomeworkQueryPort` trong `backend/app/permission_request/application/strategies/` (`base.py`, `absence_strategy.py`, `late_strategy.py`, `postpone_strategy.py`, `change_meeting_strategy.py`, `join_meeting_strategy.py`, `other_strategy.py`, `registry.py`)
- [X] T007 [P] [US1] Triển khai các Command Handlers API v2 (dùng `AsyncUnitOfWork` + `DomainError`) trong `backend/app/permission_request/application/commands/` (`submit_permission_request.py`, `approve_permission_request.py`, `reject_permission_request.py`, `cancel_permission_request.py`)
- [X] T008 [P] [US1] Triển khai Pure Async SQL Query Handlers trong `backend/app/permission_request/application/queries/` (`list_permission_requests.py`, `get_permission_request_detail.py`) và Outbox notification handler trong `backend/app/permission_request/application/event_handlers/on_permission_status_notification.py`
- [X] T009 [US1] Cập nhật thin FastAPI router API v2 (`POST /`, `POST /{id}/approve`, `POST /{id}/reject`, `POST /{id}/cancel`, `GET /`, `GET /{id}`) trong `backend/app/permission_request/controller.py`
- [X] T010 [US1] Cập nhật `backend/app/permission_request/providers.py` (`PermissionRequestProvider` đăng ký `PermissionQueryPort`, strategies, handlers) và xóa toàn bộ file legacy `backend/app/permission_request/application/*_use_case.py` và `event_handlers.py` cũ

**Checkpoint**: Module `permission_request` hoàn thiện độc lập, 0 import chéo ngoài `contracts.py`, mở cổng cho `violation`.

---

## Phase 3: User Story 2 — Module `violation` (Tier 7, `depends_on: ["user", "meeting", "homework", "duty", "permission_request"]`)

**Goal**: Di cư hoàn toàn `violation` sang mô hình Sổ cái Bất biến (`CHARGE` / `WAIVER`), đồng bộ nguyên tử `monthly_stats` qua `UserMonthlyStatsPort`, chống double-waive 2 lớp, và đăng ký Outbox Consumer lũy đẳng nhận các sự kiện quá hạn/vắng/trễ từ Pha 4.

**Independent Test**: Worker nhận sự kiện quá hạn 2 lần chỉ tạo 1 `CHARGE (+1)` và `monthly_stats.violation_count == 1`; Admin gọi `waive` tạo `WAIVER (-1)` và `active_violation_count == 0`; gọi `waive` lần 2 trả về `ResourceConflictError` (409).

- [X] T011 [US2] Chuẩn hóa `ViolationLedgerEntry(AggregateRoot[int])` (`create_charge`, `create_waiver`), `ViolationEntryType`, `ViolationSourceType` trong `backend/app/violation/domain/` (`entity.py`, `constants.py`)
- [X] T012 [US2] Cô lập `ViolationModel` trong `backend/app/violation/infrastructure/model.py` (khớp migration `053`: bỏ `is_deleted`, map `entry_type`, `weight_delta`, `reference_entry_id`, `source_type`, `source_id`, `date` UTC, xóa mọi import/relationship tới `UserModel`)
- [X] T013 [US2] Viết lại `AsyncViolationRepository` (kèm `exists_charge_by_source`, `exists_waiver_for_charge`, dịch `IntegrityError` của `uq_violations_waiver_per_charge` sang `ResourceConflictError`) trong `backend/app/violation/infrastructure/repository.py` và triển khai `SqlViolationQueryPort` trong `backend/app/violation/infrastructure/query_port.py`
- [X] T014 [P] [US2] Chuẩn hóa frozen DTOs & internal ports trong `backend/app/violation/application/dtos.py`, `backend/app/violation/application/ports.py` và `backend/app/violation/schemas.py`
- [X] T015 [P] [US2] Triển khai Command Handlers API v2 (đồng bộ nguyên tử `UserMonthlyStatsPort.adjust_violation_count` trong cùng `AsyncUnitOfWork`) trong `backend/app/violation/application/commands/` (`create_violation_charge.py`, `waive_violation.py`, `bulk_waive_violations.py`)
- [X] T016 [P] [US2] Triển khai Pure Async SQL Query Handlers trong `backend/app/violation/application/queries/` (`list_violations.py`, `get_user_violation_balance.py`) và Outbox Event Handlers lũy đẳng trong `backend/app/violation/application/event_handlers/` (`on_violation_source_detected.py`, `on_violation_notification.py`)
- [X] T017 [US2] Cập nhật thin FastAPI router API v2 (`GET /`, `GET /balance/{user_id}`, `POST /`, `POST /{entry_id}/waive`, `POST /bulk-waive`) trong `backend/app/violation/controller.py`
- [X] T018 [US2] Cập nhật `backend/app/violation/providers.py` (`ViolationProvider` đăng ký `ViolationQueryPort` và handlers) và xóa toàn bộ file legacy `backend/app/violation/application/*_use_case.py`, `event_handlers.py`, `notification_handler.py`, `permission_handler.py`

**Checkpoint**: Sổ cái vi phạm bất biến `CHARGE`/`WAIVER` hoạt động độc lập, khớp 100% `monthly_stats`.

---

## Phase 4: User Story 3 — Module `bonus_point` (Tier 7, `depends_on: ["user", "meeting", "homework", "duty"]`)

**Goal**: Di cư hoàn toàn `bonus_point` sang mô hình Sổ cái Bất biến độc lập (`AWARD` / `REVERSAL`), đồng bộ nguyên tử `monthly_stats` qua `UserMonthlyStatsPort`, chống double-reversal 2 lớp, và hiện thực hóa `BonusPointQueryPort`.

**Independent Test**: Cộng điểm thưởng `AWARD (+5)` $\rightarrow$ `net_points == 5` & `monthly_stats.bonus_points == 5`; gọi `reverse` $\rightarrow$ sinh `REVERSAL (-5)`, `net_points == 0` & `monthly_stats.bonus_points == 0`; gọi `reverse` lần 2 trả về `ResourceConflictError` (409).

- [X] T019 [US3] Chuẩn hóa `BonusLedgerEntry(AggregateRoot[int])` (`create_award`, `create_reversal`), `BonusEntryType` trong `backend/app/bonus_point/domain/` (`entity.py`, `value_objects.py`)
- [X] T020 [US3] Cô lập `BonusPointModel` trong `backend/app/bonus_point/infrastructure/model.py` (khớp migration `053`: bỏ `is_deleted`, map `entry_type`, `points`, `type`, `reference_entry_id`, `source_type`, `source_id`, `date` UTC, xóa import/relationship tới `UserModel`)
- [X] T021 [US3] Viết lại `AsyncBonusPointRepository` (kèm `exists_reversal_for_award`, dịch `IntegrityError` của `uq_bonus_points_reversal_per_award` sang `ResourceConflictError`) trong `backend/app/bonus_point/infrastructure/repository.py` và triển khai `SqlBonusPointQueryPort` trong `backend/app/bonus_point/infrastructure/query_port.py`
- [X] T022 [P] [US3] Chuẩn hóa frozen DTOs & internal ports trong `backend/app/bonus_point/application/dtos.py` và `backend/app/bonus_point/application/ports.py`
- [X] T023 [P] [US3] Triển khai Command Handlers API v2 (đồng bộ nguyên tử `UserMonthlyStatsPort.adjust_bonus_points` trong cùng `AsyncUnitOfWork`) trong `backend/app/bonus_point/application/commands/` (`award_bonus_points.py`, `reverse_bonus_point.py`, `calculate_activity_points.py`)
- [X] T024 [P] [US3] Triển khai Pure Async SQL Query Handlers trong `backend/app/bonus_point/application/queries/` (`list_bonus_points.py`, `get_user_bonus_balance.py`) và Outbox notification handler trong `backend/app/bonus_point/application/event_handlers/on_bonus_point_notification.py`
- [X] T025 [US3] Cập nhật thin FastAPI router API v2 (`GET /`, `GET /balance/{user_id}`, `POST /`, `POST /{entry_id}/reverse`, `POST /calculate-activity`) trong `backend/app/bonus_point/controller.py`, cập nhật `backend/app/bonus_point/providers.py` (`BonusPointProvider`), và xóa toàn bộ file legacy `backend/app/bonus_point/application/*_use_case.py` và `notification_handler.py`

**Checkpoint**: Cả 3 phân hệ Pha 5 hoàn thiện độc lập, tuân thủ tuyệt đối Hiến pháp v1.15.0 (0 `# noqa`, 0 `hasattr`/`getattr`).

---

## Phase 5: Wiring, Hàng rào Kiến trúc & Cổng khóa Pha 5 (Exit Gate)

**Purpose**: Kết nối 3 phân hệ vào Gateway & Worker, khóa cứng `tach.toml`, viết integration tests trên PostgreSQL thật và chạy toàn bộ cổng kiểm định.

- [X] T026 Đăng ký `PermissionRequestProvider`, `ViolationProvider`, `BonusPointProvider` và gắn 3 routers (`/api/v1/permissions`, `/api/v1/violations`, `/api/v1/bonus-points`) trong `backend/app/main.py`
- [X] T027 Đăng ký 3 providers và toàn bộ Outbox consumers Pha 5 (5 nguồn sự kiện vi phạm + thông báo `permission_request`, `violation`, `bonus_point`) trong `backend/app/worker/main.py`
- [X] T028 Thêm `"app/permission_request"`, `"app/violation"`, `"app/bonus_point"` vào `strict_enforced_paths` trong `backend/tach.toml`
- [X] T029 [P] Viết bộ integration tests Full Async trên PostgreSQL thật trong `backend/tests/integration/phase5/` (`conftest.py`, `test_permission_state_machine_and_facades.py`, `test_violation_ledger_and_outbox.py`, `test_bonus_point_ledger.py`)
- [X] T030 Chạy toàn bộ cổng kiểm định Pha 5 theo `quickstart.md`: `pytest tests/architecture/ tests/unit/architecture/ -v`, `POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/integration/phase5/ -v` (`0 skipped`), `ruff check`, `ty check`, và xác nhận `0` `# noqa`/`hasattr`/`getattr`/`type: ignore`

---

## Dependencies & Execution Order

### Thứ tự Phụ thuộc theo Pha (Strict DAG Order)
1. **Phase 1 (T001–T002)** $\rightarrow$ Mở rộng `UserMonthlyStatsPort`.
2. **Phase 2 (`permission_request` — T003–T010)** và **Phase 4 (`bonus_point` — T019–T025)** $\rightarrow$ Không phụ thuộc lẫn nhau, có thể triển khai **song song** sau Phase 1.
3. **Phase 3 (`violation` — T011–T018)** $\rightarrow$ Tier 7 (`depends_on` có `permission_request`), triển khai sau Phase 1 và Phase 2 (`permission_request`).
4. **Phase 5 (Wiring & Exit Gate — T026–T030)** $\rightarrow$ Sau khi hoàn tất cả 3 phân hệ.

### Cơ hội Thực thi Song song (Parallel Opportunities)
- Cấp module: **Phase 2 (`permission_request`)** và **Phase 4 (`bonus_point`)** chạy song song hoàn toàn.
- Bên trong từng module: nhóm DTOs/Schemas, Command Handlers, Query Handlers và Event Handlers đều gắn `[P]` chạy song song sau khi xong Domain + Infrastructure của module đó.

## Implementation Strategy

- **MVP First**: Hoàn thành `T001`–`T002` $\rightarrow$ `permission_request` (`T003`–`T010`) để khóa xong State Machine + Facades Pha 4.
- **Parallel & Incremental**: Triển khai `bonus_point` (`T019`–`T025`) song song với `permission_request`, tiếp nối `violation` (`T011`–`T018`) kết nối Outbox consumers, và chốt Phase 5 (`T026`–`T030`) với PostgreSQL integration tests (`0 skipped`) + `tach`/`ruff`/`ty` + `0 # noqa`.
