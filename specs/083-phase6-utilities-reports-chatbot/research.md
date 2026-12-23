# Nghiên cứu Kỹ thuật (Phase 0): PHA 6 — `zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`

**Feature**: `083-phase6-utilities-reports-chatbot` | **Date**: 2026-12-19

## 1. Tích hợp `zalo` (Tier 8) không import `UserModel`

- **Decision**:
  - Mở rộng `app/user/contracts.py` với `UserZaloLinkPort(Protocol)` (`bind_zalo_id`, `set_zalo_bind_code`, `bind_zalo_bot_by_code`, `get_user_by_zalo_id`) và hiện thực hóa trong `app/user/infrastructure/zalo_link_port.py` trên cùng `AsyncSession`.
  - Chuyển `zalo_client.py` sang `httpx.AsyncClient` bất đồng bộ; giữ `zalo_bot_client.py` bất đồng bộ; hiện thực hóa `ZaloMessagingPort.send_plain_text_to_user(user_id, title, body)` gọi `UserQueryPort.get_contact(user_id)` (sử dụng `zalo_bot_id`).
  - Tách `zalo/application/use_cases.py` thành các Command/Query Handlers riêng biệt trong `commands/` & `queries/`.
- **Rationale**: Tuân thủ tuyệt đối rào chắn `tach.toml` (`zalo` Tier 8 chỉ phụ thuộc `app.user.contracts`) và không để `zalo` chạm vào `users` table trực tiếp.

## 2. `billing` & `expense` (Tier 8) — Hóa đơn, SePay Lũy đẳng & Chi tiêu

- **Decision**:
  - **`billing`**:
    - Tách `billing/application/use_cases.py` thành `commands/` (`create_invoices`, `update_invoice`, `mark_invoice_paid`, `process_sepay_webhook`, `delete_invoice`) và `queries/` (`list_my_invoices`, `list_invoices`, `get_invoice_by_id`, `get_billing_matrix`, `get_billing_summary`).
    - Khi lập hóa đơn vi phạm, gọi `ViolationQueryPort.list_unbilled_active_charges(user_id, month, year)` (0 import `ViolationModel`).
    - Webhook SePay (`process_sepay_webhook`): xác thực API Key/Secret qua `secrets.compare_digest` (không hardcode, dùng `settings.SEPAY_API_KEY`), kiểm tra lũy đẳng theo `transaction_id` / trạng thái `PAID` của hóa đơn trong `AsyncUnitOfWork` (khóa `FOR UPDATE`), phát `InvoicePaidEvent` đúng 1 lần.
    - Xóa `billing/application/notification_handler.py` cũ; chuyển thông báo `InvoiceCreatedEvent` và `InvoicePaidEvent` sang Outbox Consumers trên `app/worker/main.py`.
  - **`expense`**:
    - Tách `expense/application/use_cases.py` thành `commands/` (`create_expense`, `update_expense`, `update_expense_status`, `delete_expense`) và `queries/` (`list_expenses`, `get_expense_by_id`, `get_expense_summary`), hiện thực hóa `ExpenseQueryPort`.
    - Cô lập `ExpenseModel`, `InvoiceModel`, `InvoiceItemModel` (xóa mọi `relationship("UserModel")`).
- **Rationale**: Đảm bảo tính nhất quán tài chính, chống ghi nhận trùng thanh toán SePay và tuân thủ tuyệt đối DAG.

## 3. `reminder` (Tier 9) — Thông báo In-App, Web Push & Leader Worker Scanners

- **Decision**:
  - Tách các `*_use_case.py` sang `commands/` (`mark_read`, `mark_all_read`, `delete_notification`, `delete_all_read`, `clean_expired_notifications`, `register_push_subscription`, `unregister_push_subscription`, `send_web_push`, `scan_and_send_reminders`) và `queries/` (`list_my_notifications`, `get_unread_count`).
  - Hiện thực hóa `NotificationDispatchPort` (`enqueue_user_notification`) dùng `AsyncNotificationDispatcher` + `UserQueryPort`.
  - Chuyển 4 scanners (`homework_scanner`, `upcoming_meeting_scanner`, `meeting_evaluation_scanner`, `duty_scanner`) sang 100% Async chỉ gọi qua `contracts.py` Ports (`HomeworkQueryPort`, `MeetingQueryPort`, `DutyQueryPort`, `UserQueryPort`) — không import ORM của module khác; dùng bảng `notifications` (`task_type`, `task_id`, `reminder_stage`) chống spam nhắc trùng.
  - Đăng ký 2 Leader Cron Jobs trên `WorkerCronCoordinator` trong `app/worker/main.py`: `reminder_scan_and_send` và `reminder_housekeeping`.
- **Rationale**: Loại bỏ hoàn toàn APScheduler khỏi Web process, chạy quét nhắc nhở tập trung trên 1 Leader Worker duy nhất.

## 4. `report` (Tier 9) — Pure CQRS Read Module

- **Decision**:
  - Không tạo Domain Entity hay Write Repository giả tạo.
  - Viết toàn bộ báo cáo phân tích dưới dạng Pure Async SQL Queries trong `app/report/application/queries/` và `SqlReportQueryPort` (`app/report/infrastructure/query_port.py`), làm giàu/đọc từ các bảng thống kê & sổ cái (`monthly_user_stats`, `violations`, `bonus_points`, `meetings`, `meeting_participants`, `invoices`, `expenses`, `users`, `teams`) với kiểm soát quyền `AuthPrincipal.is_manager` / `principal.id` trên mọi phương thức.
  - Xóa các file `use_cases.py`, `participation_use_cases.py`, `title_use_cases.py`, `trend_use_cases.py` cũ.
- **Rationale**: Tối ưu hiệu năng truy vấn phân tích tổng hợp và tuân thủ đúng định hướng Pure CQRS Read Module trong lộ trình.

## 5. `chatbot` (Tier 10) — Principal-Scoped ReAct Agent

- **Decision**:
  - Giữ vững kiến trúc Hiến pháp Nguyên tắc XVIII:
    - `SendChatMessageCommandHandler` là **Thin Orchestrator**: nạp/tạo phiên qua `AsyncChatRepository` + `AsyncUnitOfWork`, lưu tin nhắn user, ủy quyền vòng lặp ReAct hoàn toàn cho Domain Service `Agent` (`app/chatbot/domain/agent.py`), stream `AgentStreamEvent` ra SSE, lưu phản hồi assistant trong `AsyncUnitOfWork`.
    - `Agent`, `ContextBudgetPolicy`, `AgentLoopState`, `AgentStreamEvent` thuần Domain (0 `fastapi`, 0 `sqlalchemy`, 0 `hasattr`/`getattr`).
  - **Principal-Scoped Tools** (`app/chatbot/infrastructure/tools/`):
    - Xóa sạch mọi tool chạy SQL tự do (`dynamic database agent` / raw SQL query) hoặc import repository nội bộ của module khác.
    - Mọi tool (`MeetingTool`, `HomeworkTool`, `DutyTool`, `PermissionTool`, `ViolationTool`, `BonusPointTool`, `BillingTool`, `ReportTool`, `PolicyKnowledgeTool`) nhận `principal: AuthPrincipal` khi thực thi và **chỉ gọi qua `contracts.py` Ports** (`MeetingQueryPort`, `HomeworkQueryPort`, `DutyQueryPort`, `PermissionQueryPort`, `ViolationQueryPort`, `BonusPointQueryPort`, `BillingQueryPort`, `ReportQueryPort`).
    - Nếu người dùng thường hỏi dữ liệu của `user_id` khác, Port tự động ném `ForbiddenError` và tool trả về thông điệp từ chối an toàn cho LLM.
- **Rationale**: Khóa chặt lỗ hổng IDOR/Prompt Injection ở tầng dữ liệu bằng `AuthPrincipal` mà vẫn giữ trải nghiệm ReAct streaming đầy đủ.

## 6. Hoàn tất 16/16 Modules & Dọn sạch Legacy

- **Decision**:
  - Thêm toàn bộ 6 module Pha 6 vào `strict_enforced_paths` trong `backend/tach.toml` (đạt **16/16 module** được kiểm soát AST cứng).
  - Xóa `backend/app/core/scheduler.py` và mọi file legacy không còn sử dụng.
  - Tuân thủ 100% Hiến pháp v1.15.0: `0` `# noqa`, `0` `hasattr`/`getattr`, `0` `# type: ignore`.
