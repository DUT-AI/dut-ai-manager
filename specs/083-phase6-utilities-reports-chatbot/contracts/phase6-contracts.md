# Hợp đồng Giao diện & API (Phase 1): PHA 6 (`zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`)

**Feature**: `083-phase6-utilities-reports-chatbot` | **Date**: 2026-12-19

---

## 1. Module Public Contracts (`contracts.py`)

### Mở rộng nhỏ ở `app/user/contracts.py` (Tier 1)
- Bổ sung `UserZaloLinkPort(Protocol)`:
  - `async def bind_zalo_id(self, user_id: int, zalo_id: str) -> None: ...`
  - `async def set_zalo_bind_code(self, user_id: int, bind_code: str) -> None: ...`
  - `async def bind_zalo_bot_by_code(self, bind_code: str, zalo_bot_id: str) -> UserSummaryDto | None: ...`

### Các Contracts Pha 6 (Giữ nguyên hợp đồng Pha 1)
- **`app/zalo/contracts.py`**: `ZaloMessagingPort` (`send_plain_text_to_user`).
- **`app/billing/contracts.py`**: `BillingQueryPort` (`list_invoices_for_actor`), `InvoiceCreatedEvent`, `InvoicePaidEvent`.
- **`app/expense/contracts.py`**: `ExpenseQueryPort` (`get_total_expenses`).
- **`app/reminder/contracts.py`**: `NotificationDispatchPort` (`enqueue_user_notification`).
- **`app/report/contracts.py`**: `ReportQueryPort` (`get_member_monthly_summary`, `get_monthly_leaderboard`).
- **`app/chatbot/contracts.py`**: `ChatSessionSummaryDto`.

---

## 2. REST API Endpoints (Gắn trên `app/main.py` với prefix `/api/v1`)

- **`zalo` (`/api/v1/zalo`)**: `GET /login-url`, `POST /bind`, `GET /bot/generate-bind-code`, `POST /bot/webhook`, `GET/POST /webhook`, `GET/POST /miniapp/webhook`.
- **`billing` (`/api/v1/billing`)**: `POST /`, `PUT /{invoice_id}`, `PATCH /{invoice_id}/status`, `POST /generate`, `GET /me`, `GET /`, `GET /report/matrix`, `GET /summary`, `GET /{invoice_id}`, `POST /webhook/sepay`, `DELETE /{invoice_id}`.
- **`expense` (`/api/v1/expenses`)**: `GET /`, `GET /summary`, `GET /{expense_id}`, `POST /`, `PUT /{expense_id}`, `PATCH /{expense_id}/status`, `DELETE /{expense_id}`.
- **`reminder` (`/api/v1/notifications`)**: `POST /trigger`, `GET /my`, `GET /unread-count`, `PATCH /{id}/read`, `POST /read-all`, `DELETE /read-all`, `DELETE /{id}`, `POST /housekeeping`, `GET /push-public-key`, `POST /push-subscriptions`, `DELETE /push-subscriptions`, `POST /test-push`.
- **`report` (`/api/v1/reports`)**: `GET /daily-summary`, `GET /monthly-stats`, `GET /participation`, `GET /bonus-points`, `GET /violations`, `GET /titles`, `GET /users/{user_id}/current-title`, `GET /leaderboard`, `GET /activity-trend`.
- **`chatbot` (`/api/v1/chatbot`)**: `POST /chat` (SSE streaming), `GET /sessions`, `GET /sessions/{session_id}/messages`, `DELETE /sessions/{session_id}`, `GET /quick-prompts`.

---

## 3. Outbox Consumers & Leader Cron Jobs (`app/worker/main.py`)

| Loại | Tên / Event Type | Handler | Hành động |
|---|---|---|---|
| Outbox Consumer | `billing.invoice_created.v1`<br>`billing.invoice_paid.v1` | `OnInvoiceNotificationHandler` | Gửi thông báo tạo/thanh toán hóa đơn qua `AsyncNotificationDispatcher` |
| Leader Cron Job | `reminder_scan_and_send` | `ScanAndSendRemindersCommandHandler` | Quét hạn bài tập, họp sắp tới, đánh giá, lịch trực & gửi nhắc không spam trùng |
| Leader Cron Job | `reminder_housekeeping` | `CleanExpiredNotificationsCommandHandler` | Dọn dẹp thông báo cũ quá hạn lưu trữ |
