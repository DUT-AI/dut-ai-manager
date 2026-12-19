# Kế hoạch Triển khai: PHA 6 — Tầng Tiện ích, Báo cáo Tổng hợp & AI Agent (`zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`)

**Branch**: `083-phase6-utilities-reports-chatbot` | **Date**: 2026-12-19 | **Spec**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/083-phase6-utilities-reports-chatbot/spec.md)

**Input**: Feature specification from `/specs/083-phase6-utilities-reports-chatbot/spec.md`

## Summary

Di cư 6 phân hệ cuối cùng của hệ thống (`zalo`, `billing`, `expense` ở Tier 8 $\rightarrow$ `reminder`, `report` ở Tier 9 $\rightarrow$ `chatbot` ở Tier 10) sang kiến trúc **Strict Modular Monolith + Pragmatic CQRS + 100% Native Async + Explicit `AsyncUnitOfWork` + Outbox Worker**, hoàn tất **16/16 modules** trên `app/main.py`, `app/worker/main.py`, và `backend/tach.toml`, đồng thời dọn sạch toàn bộ code legacy cũ.

## Technical Context

**Language/Version**: Python 3.12+  
**Primary Dependencies**: FastAPI, SQLAlchemy 2.0 (`AsyncSession` + `psycopg` v3), Pydantic V2 (`ConfigDict(frozen=True)`), Dishka 1.9+, `httpx` (async Zalo/LLM clients), `pywebpush` (chạy qua `asyncio.to_thread` không chặn event loop)  
**Storage**: PostgreSQL (head `053_violation_bonus_ledgers`, không cần migration mới) + Redis  
**Testing**: `pytest`, `pytest-asyncio`, `httpx.AsyncClient`, PostgreSQL thật (`POSTGRES_SERVER=127.0.0.1`), `ruff`, `ty`, `tests/architecture/`  
**Target Platform**: Linux/macOS server (FastAPI Gateway + Dedicated Outbox & Cron Worker)  
**Project Type**: Backend web service (Modular Monolith)  
**Performance Goals**: `report` dùng Pure Async SQL Analytics Queries (0 ORM entity mapping thừa); `chatbot` streaming SSE không chặn event loop; `reminder` scanners chạy trên 1 Leader Worker.  
**Constraints**: Khóa cứng **16/16 modules** trong `backend/tach.toml`; 0 import chéo ngoài `contracts.py`; 0 `# noqa`, 0 `hasattr`/`getattr`, 0 `# type: ignore`; 100% UTC datetime (`DTZ`); AI Agent tools bắt buộc truyền `AuthPrincipal`.  
**Scale/Scope**: 6 module cuối cùng (`zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`), mở rộng `UserZaloLinkPort` trên `user`, xóa `app/core/scheduler.py` legacy, gắn vào `app/main.py` + `app/worker/main.py` + `backend/tach.toml`, và bộ integration tests Pha 6.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I, II, VII, IX (Clean Arch, Dishka, SRP Handlers, Pure Composition)**: Đạt — Xóa sạch toàn bộ `use_cases.py` gom cục (`zalo`, `billing`, `expense`, `report`) và `*_use_case.py` cũ (`reminder`, `chatbot`).
- **III (UTC `DTZ`)**: Đạt — Toàn bộ `spent_at`, `paid_at`, `created_at`, lịch quét nhắc nhở dùng UTC và chiếu sang `Asia/Ho_Chi_Minh` khi tính ngày/tháng.
- **IV & VI (Outbox & Idempotency)**: Đạt — Webhook SePay lũy đẳng theo `transaction_id`, `InvoiceCreatedEvent`/`InvoicePaidEvent` gửi qua Outbox Worker, `reminder` scanners chống spam theo `(task_type, task_id, reminder_stage)`.
- **XI (Plain Text Notifications)**: Đạt — Mọi nội dung nhắc nhở và `ZaloMessagingPort` dùng plain text sạch (không raw markdown).
- **XVIII (Autonomous Agent & ReAct Separation)**: Đạt — `SendChatMessageCommandHandler` chỉ là Thin Orchestrator; ReAct loop + `ContextBudgetPolicy` nằm trọn trong Domain Service `Agent`; mọi Tools chỉ gọi qua `contracts.py` với `AuthPrincipal`.
- **XIII, XIV, XVII, XIX, XX (Type Safety, Typed JSON, SSOT, Zero `# noqa`)**: Đạt — Tuyệt đối 0 `# noqa`, 0 `hasattr`/`getattr`, 0 `# type: ignore`.

*Post-Design Re-check*: Thiết kế đạt 100% các cổng Hiến pháp v1.15.0.

## Project Structure

### Documentation (this feature)

```text
specs/083-phase6-utilities-reports-chatbot/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── phase6-contracts.md
└── tasks.md             # Sinh bởi /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── tach.toml                                # Thêm app/zalo, app/billing, app/expense, app/reminder, app/report, app/chatbot (16/16 enforced!)
├── app/
│   ├── main.py                              # Đăng ký 6 providers & mount 6 routers cuối cùng (đủ 16/16 modules)
│   ├── worker/
│   │   └── main.py                          # Đăng ký 6 providers, Outbox consumers billing & 2 Leader Cron Jobs reminder
│   ├── core/                                # Xóa scheduler.py legacy nếu không còn sử dụng
│   ├── user/
│   │   ├── contracts.py                     # Thêm UserZaloLinkPort
│   │   └── infrastructure/zalo_link_port.py # Hiện thực hóa liên kết Zalo trên AsyncSession
│   ├── zalo/                                # Tier 8 (depends_on: ["user"])
│   ├── billing/                             # Tier 8 (depends_on: ["user", "team", "violation"])
│   ├── expense/                             # Tier 8 (depends_on: ["user", "team"])
│   ├── reminder/                            # Tier 9 (Notifications, Web Push, Leader Cron Scanners)
│   ├── report/                              # Tier 9 (Pure CQRS Read Module — queries/ + SqlReportQueryPort)
│   └── chatbot/                             # Tier 10 (Principal-Scoped ReAct Agent + AsyncUoW + contracts.py Tools)
└── tests/
    └── integration/
        └── phase6/                          # Integration tests Full Async cho cả 6 modules trên PostgreSQL thật
```

**Structure Decision**: Hoàn tất thống nhất 16/16 module theo cùng chuẩn Modular Monolith + CQRS (`domain/`, `application/commands/`, `application/queries/`, `application/event_handlers/`, `infrastructure/`, `controller.py`, `providers.py`), riêng `report` là Pure CQRS Read Module không tạo Write Aggregate giả tạo.

## Complexity Tracking

Không có vi phạm Hiến pháp nào cần giải trình.
