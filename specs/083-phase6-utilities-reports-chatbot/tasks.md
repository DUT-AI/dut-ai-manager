# Danh sách Tác vụ (Tasks): PHA 6 — Tầng Tiện ích, Báo cáo Tổng hợp & AI Agent (`zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`)

**Input**: Design documents from `/specs/083-phase6-utilities-reports-chatbot/`
**Prerequisites**: [plan.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/083-phase6-utilities-reports-chatbot/plan.md), [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/083-phase6-utilities-reports-chatbot/spec.md), [research.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/083-phase6-utilities-reports-chatbot/research.md), [data-model.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/083-phase6-utilities-reports-chatbot/data-model.md), [phase6-contracts.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/083-phase6-utilities-reports-chatbot/contracts/phase6-contracts.md)

**Format**: `[ID] [P?] [Story] Description`
- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn thành)
- **[Story]**: Ánh xạ tới User Story trong `spec.md` (`US1` = `zalo`/`billing`/`expense`, `US2` = `reminder`/`report`, `US3` = `chatbot`)

---

## Phase 1: Setup & Cổng Liên kết Zalo (`UserZaloLinkPort`)

**Purpose**: Cung cấp cổng cập nhật liên kết Zalo trên bảng `users` qua `app/user/contracts.py` để `zalo` (Tier 8) không import `UserModel`.

- [X] T001 Mở rộng `backend/app/user/contracts.py` với `UserZaloLinkPort(Protocol)` (`bind_zalo_id`, `set_zalo_bind_code`, `bind_zalo_bot_by_code`)
- [X] T002 Triển khai `SqlUserZaloLinkPort` (dùng chung `AsyncSession`) trong `backend/app/user/infrastructure/zalo_link_port.py` và đăng ký vào `UserProvider` tại `backend/app/user/providers.py`

---

## Phase 2: User Story 1 — Tier 8 (`zalo`, `billing`, `expense`) 🎯 MVP

**Goal**: Di cư hoàn toàn 3 module Tier 8 sang Full Async + CQRS, hiện thực hóa `ZaloMessagingPort`, `BillingQueryPort` (kèm webhook SePay lũy đẳng), `ExpenseQueryPort`, và xóa sạch các file `use_cases.py` gom cục cũ.

**Independent Test**: Liên kết Zalo Bot bind code và gửi tin qua `ZaloMessagingPort`; tạo hóa đơn từ `ViolationQueryPort` và bắn webhook SePay trùng `transaction_id` đúng 1 lần thanh toán; tạo/duyệt khoản chi và kiểm chứng `ExpenseQueryPort`.

### 2A. Module `zalo` (`depends_on: ["user"]`)
- [X] T003 [P] [US1] Chuyển `backend/app/zalo/infrastructure/zalo_client.py` sang `httpx.AsyncClient`, rà soát `backend/app/zalo/infrastructure/zalo_bot_client.py`, và triển khai `ZaloMessagingAdapter` hiện thực hóa `ZaloMessagingPort` (dùng `UserQueryPort.get_contact` với `zalo_bot_id`) trong `backend/app/zalo/infrastructure/messaging_port.py`
- [X] T004 [P] [US1] Chuẩn hóa frozen schemas trong `backend/app/zalo/schemas.py` và tách `use_cases.py` thành Command/Query Handlers trong `backend/app/zalo/application/commands/` (`bind_zalo_account.py`, `generate_bot_bind_code.py`, `handle_bot_webhook.py`, `handle_miniapp_webhook.py`) và `backend/app/zalo/application/queries/get_login_url.py`
- [X] T005 [US1] Cập nhật `backend/app/zalo/controller.py` sang 100% Async + Dishka + `AuthPrincipal`, cập nhật `backend/app/zalo/providers.py` (`ZaloProvider`), và xóa `backend/app/zalo/application/use_cases.py`

### 2B. Module `billing` (`depends_on: ["user", "team", "violation"]`)
- [X] T006 [P] [US1] Chuẩn hóa `Invoice(AggregateRoot[int])` và `InvoiceItem` (hành vi `create`, `mark_paid` lũy đẳng phát `InvoiceCreatedEvent`/`InvoicePaidEvent`) trong `backend/app/billing/domain/entity.py` và cô lập `InvoiceModel`/`InvoiceItemModel` trong `backend/app/billing/infrastructure/model.py` (xóa import/relationship tới `UserModel`)
- [X] T007 [US1] Viết lại `AsyncInvoiceRepository` (kèm `get_by_reference_code_for_update`, `exists_by_transaction_id`) trong `backend/app/billing/infrastructure/repository.py` và triển khai `SqlBillingQueryPort` trong `backend/app/billing/infrastructure/query_port.py`
- [X] T008 [P] [US1] Chuẩn hóa frozen schemas (`backend/app/billing/schemas.py`), internal ports (`backend/app/billing/application/ports.py`), và triển khai Command Handlers trong `backend/app/billing/application/commands/` (`create_invoice.py`, `generate_violation_invoices.py` qua `ViolationQueryPort`, `update_invoice.py`, `update_invoice_status.py`, `process_sepay_webhook.py` lũy đẳng + `secrets.compare_digest`, `delete_invoice.py`)
- [X] T009 [P] [US1] Triển khai Pure Async SQL Query Handlers trong `backend/app/billing/application/queries/` (`list_my_invoices.py`, `list_invoices.py`, `get_invoice_by_id.py`, `get_billing_matrix.py`, `get_billing_summary.py`) và Outbox notification handler trong `backend/app/billing/application/event_handlers/on_invoice_notification.py`
- [X] T010 [US1] Cập nhật `backend/app/billing/controller.py` và `backend/app/billing/providers.py` (`BillingProvider`), xóa `backend/app/billing/application/use_cases.py` và `backend/app/billing/application/notification_handler.py`

### 2C. Module `expense` (`depends_on: ["user", "team"]`)
- [X] T011 [P] [US1] Chuẩn hóa `Expense(AggregateRoot[int])` trong `backend/app/expense/domain/entity.py` và cô lập `ExpenseModel` trong `backend/app/expense/infrastructure/model.py` (xóa import/relationship tới `UserModel`)
- [X] T012 [US1] Viết lại `AsyncExpenseRepository` trong `backend/app/expense/infrastructure/repository.py` và triển khai `SqlExpenseQueryPort` trong `backend/app/expense/infrastructure/query_port.py`
- [X] T013 [P] [US1] Chuẩn hóa frozen schemas (`backend/app/expense/schemas.py`), triển khai Command Handlers trong `backend/app/expense/application/commands/` (`create_expense.py`, `update_expense.py`, `update_expense_status.py`, `delete_expense.py`) và Query Handlers trong `backend/app/expense/application/queries/` (`list_expenses.py`, `get_expense_by_id.py`, `get_expense_summary.py`)
- [X] T014 [US1] Cập nhật `backend/app/expense/controller.py` và `backend/app/expense/providers.py` (`ExpenseProvider`), xóa `backend/app/expense/application/use_cases.py`

**Checkpoint**: Toàn bộ Tier 8 (`zalo`, `billing`, `expense`) hoàn thiện độc lập.

---

## Phase 3: User Story 2 — Tier 9 (`reminder`, `report`)

**Goal**: Di cư `reminder` (thông báo In-App, Web Push, 4 async scanners chạy trên Leader Worker, `NotificationDispatchPort`) và xây mới `report` thành Pure CQRS Read Module (`ReportQueryPort`, không Entity/Repo ghi giả tạo).

**Independent Test**: Quản lý thông báo In-App + Web Push và chạy `ScanAndSendRemindersCommandHandler` 2 lần không spam trùng; gọi `ReportQueryPort` và các endpoint báo cáo khớp 100% số liệu sổ cái/buổi họp và tuân thủ phân quyền `AuthPrincipal`.

### 3A. Module `reminder`
- [X] T015 [US2] Chuẩn hóa `Notification` & `PushSubscription` domain entities (`backend/app/reminder/domain/entity.py`), async repo ports (`backend/app/reminder/domain/repository.py`), và cô lập ORM models trong `backend/app/reminder/infrastructure/model.py` (xóa import/relationship tới `UserModel`)
- [X] T016 [US2] Viết lại `AsyncNotificationRepository` & `AsyncPushSubscriptionRepository` trong `backend/app/reminder/infrastructure/repository.py`, chuyển `backend/app/reminder/infrastructure/web_push_service.py` sang async (`asyncio.to_thread`), và triển khai `SqlNotificationDispatchPort` trong `backend/app/reminder/infrastructure/dispatch_port.py`
- [X] T017 [P] [US2] Viết lại 4 async scanners chỉ gọi `contracts.py` Ports trong `backend/app/reminder/application/scanners/` (`base_scanner.py`, `homework_scanner.py`, `upcoming_meeting_scanner.py`, `meeting_evaluation_scanner.py`, `duty_scanner.py`) và cập nhật `reminder_dispatcher.py` (plain text, 0 markdown)
- [X] T018 [P] [US2] Chuẩn hóa frozen DTOs (`backend/app/reminder/application/dtos.py`), triển khai Command Handlers trong `backend/app/reminder/application/commands/` (`scan_and_send_reminders.py`, `mark_notification_read.py`, `mark_all_notifications_read.py`, `delete_notification.py`, `delete_all_read_notifications.py`, `clean_expired_notifications.py`, `register_push_subscription.py`, `unregister_push_subscription.py`, `send_web_push.py`) và Query Handlers trong `backend/app/reminder/application/queries/` (`list_my_notifications.py`, `get_unread_count.py`)
- [X] T019 [US2] Cập nhật `backend/app/reminder/controller.py` và `backend/app/reminder/providers.py` (`ReminderProvider`), xóa toàn bộ các file legacy `backend/app/reminder/application/*_use_case.py`

### 3B. Module `report` (Pure CQRS Read Module)
- [X] T020 [P] [US2] Chuẩn hóa frozen Read DTOs trong `backend/app/report/application/dtos.py` và `backend/app/report/schemas.py`
- [X] T021 [P] [US2] Triển khai `SqlReportQueryPort` (Pure Async SQL Analytics Queries, kiểm soát quyền bằng `AuthPrincipal.is_manager` / `principal.id`) trong `backend/app/report/infrastructure/query_port.py` và các Query Handlers trong `backend/app/report/application/queries/` (`get_daily_summary.py`, `get_monthly_stats.py`, `get_participation_report.py`, `get_bonus_points_report.py`, `get_violations_report.py`, `get_titles_report.py`, `get_user_current_title.py`, `get_leaderboard.py`, `get_activity_trend.py`)
- [X] T022 [US2] Cập nhật `backend/app/report/controller.py` và `backend/app/report/providers.py` (`ReportProvider`), xóa toàn bộ file legacy `use_cases.py`, `participation_use_cases.py`, `title_use_cases.py`, `trend_use_cases.py`

**Checkpoint**: Tier 9 (`reminder`, `report`) hoàn thiện, mở cổng `ReportQueryPort` cho `chatbot`.

---

## Phase 4: User Story 3 — Tier 10 (`chatbot` — Principal-Scoped ReAct Agent)

**Goal**: Di cư `chatbot` sang Full Async + `AsyncUnitOfWork`, giữ vòng lặp ReAct thuần trong Domain Service `Agent` (Hiến pháp XVIII), và thay toàn bộ AI Tools sang gọi `contracts.py` Ports bắt buộc truyền `AuthPrincipal`.

**Independent Test**: Gửi tin nhắn với mock LLM client gọi tool tra cứu $\rightarrow$ lưu session & messages nguyên tử qua `AsyncUnitOfWork` và stream SSE; kiểm chứng user thường hỏi dữ liệu user khác bị `AuthPrincipal` chặn bằng `ForbiddenError`.

- [X] T023 [US3] Rà soát thuần khiết Domain `ChatSession(AggregateRoot[UUID])`, `ChatMessage`, `Agent` (ReAct loop, `ContextBudgetPolicy`, `AgentLoopState`, `AgentStreamEvent` — 0 `hasattr`/`getattr`, 0 framework) trong `backend/app/chatbot/domain/` (`entity.py`, `value_objects.py`, `agent.py`)
- [X] T024 [US3] Cô lập ORM models trong `backend/app/chatbot/infrastructure/models.py` (xóa `relationship("UserModel")`, dùng typed `TypeDecorator` cho cột JSON), viết lại `AsyncChatRepository` trong `backend/app/chatbot/infrastructure/repository.py` và đảm bảo `backend/app/chatbot/infrastructure/llm_client.py` 100% async (0 `hasattr`/`# noqa`)
- [X] T025 [US3] Viết lại toàn bộ Principal-Scoped Tools trong `backend/app/chatbot/infrastructure/tools/` (`base.py`, `registry.py`, và các tool gọi duy nhất qua `contracts.py` Ports của `meeting`, `homework`, `duty`, `permission_request`, `violation`, `bonus_point`, `billing`, `report`, `user` kèm `AuthPrincipal` bắt buộc) và xóa file thừa `backend/app/chatbot/infrastructure/tools_registry.py`
- [X] T026 [P] [US3] Chuẩn hóa frozen schemas (`backend/app/chatbot/schemas.py`), triển khai Thin Orchestrator Command Handlers trong `backend/app/chatbot/application/commands/` (`send_chat_message.py`, `delete_chat_session.py`) và Query Handlers trong `backend/app/chatbot/application/queries/` (`list_chat_sessions.py`, `get_session_messages.py`, `get_quick_prompts.py`)
- [X] T027 [US3] Cập nhật `backend/app/chatbot/controller.py` và `backend/app/chatbot/providers.py` (`ChatbotProvider`), xóa toàn bộ file legacy `backend/app/chatbot/application/*_use_case.py`

**Checkpoint**: Cả 16/16 modules hoàn thiện 100% kiến trúc mới.

---

## Phase 5: Wiring 16/16 Modules, Dọn Legacy & Cổng khóa Pha 6 (Exit Gate)

**Purpose**: Gắn toàn bộ 6 module cuối lên Gateway & Worker, khóa cứng 16/16 module trên `tach.toml`, xóa file legacy cũ, viết integration tests Pha 6 trên PostgreSQL thật và kiểm định toàn diện.

- [X] T028 Đăng ký 6 Dishka providers (`ZaloProvider`, `BillingProvider`, `ExpenseProvider`, `ReminderProvider`, `ReportProvider`, `ChatbotProvider`) và gắn 6 routers lên `backend/app/main.py` (đủ 16/16 modules)
- [X] T029 Đăng ký 6 providers, Outbox consumers `billing` (`billing.invoice_created.v1`, `billing.invoice_paid.v1`) và 2 Leader Cron Jobs `reminder` (`reminder_scan_and_send`, `reminder_housekeeping`) trong `backend/app/worker/main.py`
- [X] T030 Thêm `"app/zalo"`, `"app/billing"`, `"app/expense"`, `"app/reminder"`, `"app/report"`, `"app/chatbot"` vào `strict_enforced_paths` trong `backend/tach.toml` (đủ 16/16 modules) và xóa file legacy `backend/app/core/scheduler.py` (cập nhật `forbidden_legacy_files` nếu cần)
- [X] T031 [P] Viết bộ integration tests Full Async trên PostgreSQL thật trong `backend/tests/integration/phase6/` (`conftest.py`, `test_zalo_billing_expense.py`, `test_reminder_and_report.py`, `test_chatbot_principal_scoped_agent.py`)
- [X] T032 Chạy toàn bộ cổng kiểm định Pha 6 theo `quickstart.md`: `POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/architecture/ tests/unit/architecture/ tests/integration/phase2/ tests/integration/phase3/ tests/integration/phase4/ tests/integration/phase5/ tests/integration/phase6/ -v` (`0 skipped`), `ruff check app/`, `ty check`, và xác nhận `0` `# noqa`/`hasattr`/`getattr`/`type: ignore` trên toàn bộ Pha 6

---

## Dependencies & Execution Order

### Thứ tự Phụ thuộc theo Pha (Strict DAG Order)
1. **Phase 1 (T001–T002)** $\rightarrow$ Mở rộng `UserZaloLinkPort`.
2. **Phase 2 (Tier 8 — T003–T014)**: 3 nhánh `zalo` (`T003`–`T005`), `billing` (`T006`–`T010`), `expense` (`T011`–`T014`) hoàn toàn độc lập và có thể triển khai **song song**.
3. **Phase 3 (Tier 9 — T015–T022)**: `reminder` (`T015`–`T019`) và `report` (`T020`–`T022`) có thể triển khai **song song** sau khi xong Phase 2.
4. **Phase 4 (Tier 10 — T023–T027)**: `chatbot` triển khai sau khi có `ReportQueryPort` và các cổng Tier 8–9.
5. **Phase 5 (Wiring & Exit Gate — T028–T032)**: Khóa cứng 16/16 modules và chạy toàn bộ bộ test Pha 1–6.

### Cơ hội Thực thi Song song (Parallel Opportunities)
- Trong Phase 2: `zalo`, `billing`, và `expense` chạy song song.
- Trong Phase 3: `reminder` và `report` chạy song song.
- Trong từng module: nhóm Schemas/DTOs, Command Handlers, Query Handlers gắn `[P]` chạy song song.

## Implementation Strategy

- **MVP First**: Hoàn thành Phase 1 (`T001`–`T002`) $\rightarrow$ Tier 8 (`zalo`, `billing`, `expense`).
- **Incremental Completion**: Song song `reminder` + `report` (Tier 9) $\rightarrow$ `chatbot` (Tier 10) $\rightarrow$ chốt Phase 5 (16/16 modules enforced, xóa legacy, toàn bộ test Pha 1–6 xanh 100%).
