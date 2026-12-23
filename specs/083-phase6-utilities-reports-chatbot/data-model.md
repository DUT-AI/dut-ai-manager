# Mô hình Dữ liệu (Phase 1): PHA 6 — `zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`

**Feature**: `083-phase6-utilities-reports-chatbot` | **Date**: 2026-12-19

> Lưu ý: Không tạo Alembic migration mới ở Pha 6 — toàn bộ bảng (`invoices`, `invoice_items`, `expenses`, `notifications`, `push_subscriptions`, `chat_sessions`, `chat_messages`, `monthly_user_stats`) đã tồn tại ở trạng thái chuẩn sau Pha 1.

---

## 1. Module `zalo` (Tier 8 — `depends_on: ["user"]`)
- Không sở hữu bảng riêng; thao tác liên kết Zalo trên bảng `users` thông qua `UserZaloLinkPort` (`app/user/contracts.py`) và tra cứu thông tin liên hệ qua `UserQueryPort`.

## 2. Module `billing` (Tier 8 — `depends_on: ["user", "team", "violation"]`)
- **`Invoice(AggregateRoot[int])`** & **`InvoiceItem`** (`app/billing/domain/entity.py`):
  - `id`, `user_id`, `fund_code`, `billing_period: date`, `amount: int`, `status` (`PENDING`, `PAID`, `CANCELLED`), `reference_code`, `transaction_id`, `paid_at: datetime | None`, `items: list[InvoiceItem]`.
  - Hành vi miền: `create(...)` $\rightarrow$ ghi `InvoiceCreatedEvent`; `mark_paid(transaction_id, paid_at)` (lũy đẳng nếu đã `PAID` cùng `transaction_id`) $\rightarrow$ ghi `InvoicePaidEvent`.
- **ORM Isolated**: `InvoiceModel`, `InvoiceItemModel` — xóa `relationship("UserModel")` và mọi import chéo.

## 3. Module `expense` (Tier 8 — `depends_on: ["user", "team"]`)
- **`Expense(AggregateRoot[int])`** (`app/expense/domain/entity.py`):
  - `id`, `fund_code`, `category`, `amount: int` (> 0), `description`, `status`, `spent_at: datetime` (UTC), `created_by: int`.
- **ORM Isolated**: `ExpenseModel` — xóa `relationship("UserModel")`.

## 4. Module `reminder` (Tier 9)
- **`Notification`** (`notifications`) & **`PushSubscription`** (`push_subscriptions`):
  - `Notification`: `id`, `user_id`, `title`, `content`, `category`, `level`, `action_url`, `is_read`, `task_type`, `task_id`, `reminder_stage`, `created_at` (UTC).
  - `PushSubscription`: `id`, `user_id`, `endpoint`, `p256dh`, `auth`, `user_agent`.
- **ORM Isolated**: `NotificationModel`, `PushSubscriptionModel` — xóa mọi `relationship("UserModel")`.

## 5. Module `report` (Tier 9 — Pure CQRS Read Module)
- Không có Domain Aggregate ghi hay Write Repository.
- Chỉ định nghĩa các Read DTOs bất biến (`ConfigDict(frozen=True)`) cho `DailySummaryDto`, `MonthlyStatsDto`, `ReportResponseDto`, `TitleReportItemDto`, `ActivityTrendItemDto`, `MemberMonthlySummaryDto`.

## 6. Module `chatbot` (Tier 10 — Top of DAG)
- **`ChatSession(AggregateRoot[UUID])`** & **`ChatMessage`** (`app/chatbot/domain/entity.py`):
  - `ChatSession`: `id: UUID`, `user_id: int`, `title: str`, `messages: list[ChatMessage]`, `created_at`, `updated_at`.
  - `ChatMessage`: `id: UUID`, `session_id: UUID`, `role` (`user` | `assistant` | `tool`), `content: str`, `tool_calls` (typed Value Object qua `TypeDecorator`), `created_at`.
- **Domain Service**: `Agent` (`app/chatbot/domain/agent.py`) + `ContextBudgetPolicy` + `AgentLoopState` + `AgentStreamEvent` (thuần domain, 0 framework).
- **ORM Isolated**: `ChatSessionModel`, `ChatMessageModel` (`chat_sessions`, `chat_messages`) — xóa `relationship("UserModel")`.
