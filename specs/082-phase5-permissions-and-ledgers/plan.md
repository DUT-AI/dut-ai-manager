# Kế hoạch Triển khai: PHA 5 — Tầng Quy trình Đơn từ & Sổ cái Điểm / Vi phạm (`permission_request`, `violation`, `bonus_point`)

**Branch**: `082-phase5-permissions-and-ledgers` | **Date**: 2026-12-18 | **Spec**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/082-phase5-permissions-and-ledgers/spec.md)

**Input**: Feature specification from `/specs/082-phase5-permissions-and-ledgers/spec.md`

## Summary

Di cư hoàn toàn 3 phân hệ `permission_request` (Tier 6) $\rightarrow$ `violation` & `bonus_point` (Tier 7) sang kiến trúc **Full Async + CQRS + Explicit `AsyncUnitOfWork` + Transactional Outbox**. Xây dựng `PermissionRequest` theo mô hình **State Machine + ApprovalPolicy** chỉ gọi qua `MeetingEnrollmentPort` / `HomeworkDeadlinePort` (xóa sạch 7 repo ngoại lai); xây dựng `violation` và `bonus_point` thành **2 Sổ cái Bất biến độc lập** (`CHARGE`/`WAIVER` và `AWARD`/`REVERSAL`) đồng bộ nguyên tử `monthly_stats` qua `UserMonthlyStatsPort`; đăng ký Outbox Consumers trên Worker, gắn 3 router API v2 lên `app/main.py` và khóa cứng `tach.toml`.

## Technical Context

**Language/Version**: Python 3.12+  
**Primary Dependencies**: FastAPI, SQLAlchemy 2.0 (`AsyncSession` + `psycopg` v3), Pydantic V2 (`ConfigDict(frozen=True)`, Discriminated Union), Dishka 1.9+  
**Storage**: PostgreSQL (head `053_violation_bonus_ledgers`, không cần migration mới) + Redis  
**Testing**: `pytest`, `pytest-asyncio`, `httpx.AsyncClient`, PostgreSQL thật (`POSTGRES_SERVER=127.0.0.1`), `ruff`, `ty`, `tests/architecture/`  
**Target Platform**: Linux/macOS server (FastAPI Gateway + Dedicated Outbox Worker)  
**Project Type**: Backend web service (Modular Monolith)  
**Performance Goals**: Đường đọc danh sách/số dư sổ cái và đơn từ dùng Pure Async SQL Projection + aggregate `SUM(weight_delta)` / `SUM(points)` trực tiếp tại DB; cập nhật `monthly_stats` bằng 1 lệnh UPSERT nguyên tử.  
**Constraints**: Tuân thủ tuyệt đối DAG `backend/tach.toml` (10 module enforced); 0 import chéo ngoài `contracts.py`; 0 `# noqa`, 0 `hasattr`/`getattr`, 0 `# type: ignore`; 100% UTC datetime (`DTZ`).  
**Scale/Scope**: 3 module (`permission_request`, `violation`, `bonus_point`), mở rộng `UserMonthlyStatsPort` trên `user`, cập nhật `app/main.py`, `app/worker/main.py`, `backend/tach.toml`, và bộ integration tests Pha 5.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I, II, VII, IX (Clean Arch, Dishka, SRP Handlers, Pure Composition)**: Đạt — Tách rõ `domain/`, `application/commands/`, `application/queries/`, `application/event_handlers/`, `infrastructure/`; xóa sạch toàn bộ `*_use_case.py`, `notification_handler.py`, `permission_handler.py` cũ.
- **III (UTC `DTZ`)**: Đạt — Mọi `occurred_at`, `decided_at`, `cancelled_at` là timezone-aware UTC; tính `year`/`month` cho `monthly_stats` theo múi giờ `Asia/Ho_Chi_Minh`.
- **IV & VI (Outbox & Idempotency)**: Đạt — Outbox Consumer của `violation` kiểm tra `(user_id, source_type, source_id)` chống phạt trùng khi retry.
- **XIII, XIV, XVII, XIX, XX (Type Safety, Typed JSON, SSOT, Zero `# noqa`)**: Đạt — `PermissionPayloadJSON` TypeDecorator cho `permission_requests.payload`, cấm tuyệt đối `# noqa`, `hasattr`, `getattr`, `# type: ignore`.

*Post-Design Re-check*: Thiết kế đạt 100% các cổng Hiến pháp v1.15.0.

## Project Structure

### Documentation (this feature)

```text
specs/082-phase5-permissions-and-ledgers/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── phase5-contracts.md
└── tasks.md             # Sinh bởi /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── tach.toml                                # Thêm app/permission_request, app/violation, app/bonus_point vào strict_enforced_paths
├── app/
│   ├── main.py                              # Đăng ký 3 providers & mount 3 routers (/api/v1/permissions, /violations, /bonus-points)
│   ├── worker/
│   │   └── main.py                          # Đăng ký 3 providers & Outbox consumers cho violation/permission/bonus notifications
│   ├── user/
│   │   ├── contracts.py                     # Thêm UserMonthlyStatsPort
│   │   └── infrastructure/monthly_stats_port.py # Hiện thực hóa UPSERT nguyên tử monthly_stats
│   ├── permission_request/                  # Tier 6 (depends_on: ["user", "meeting", "homework"])
│   │   ├── contracts.py
│   │   ├── domain/                          # PermissionRequest AggregateRoot (State Machine), ApprovalPolicy, payloads (Discriminated Union)
│   │   ├── application/
│   │   │   ├── commands/                    # submit, approve, reject, cancel
│   │   │   ├── queries/                     # list_permission_requests, get_permission_request_detail
│   │   │   ├── strategies/                  # 6 async strategies chỉ gọi qua MeetingEnrollmentPort / HomeworkDeadlinePort
│   │   │   ├── event_handlers/              # on_permission_status_notification
│   │   │   └── ports.py
│   │   ├── infrastructure/                  # Isolated PermissionRequestModel (0 is_deleted, PermissionPayloadJSON), AsyncRepo, SqlPermissionQueryPort
│   │   ├── schemas.py, controller.py, providers.py
│   ├── violation/                           # Tier 7 (depends_on: ["user", "meeting", "homework", "duty", "permission_request"])
│   │   ├── contracts.py
│   │   ├── domain/                          # ViolationLedgerEntry AggregateRoot (CHARGE/WAIVER), constants
│   │   ├── application/
│   │   │   ├── commands/                    # create_charge, waive_violation, bulk_waive_violations
│   │   │   ├── queries/                     # list_violations, get_user_violation_balance
│   │   │   ├── event_handlers/              # on_violation_source_detected (idempotent), on_violation_notification
│   │   │   └── dtos.py, ports.py
│   │   ├── infrastructure/                  # Isolated ViolationModel (0 is_deleted), AsyncViolationRepository, SqlViolationQueryPort
│   │   ├── controller.py, providers.py
│   └── bonus_point/                         # Tier 7 (depends_on: ["user", "meeting", "homework", "duty"])
│       ├── contracts.py
│       ├── domain/                          # BonusLedgerEntry AggregateRoot (AWARD/REVERSAL)
│       ├── application/
│       │   ├── commands/                    # award_bonus_points, reverse_bonus_point, calculate_activity_points
│       │   ├── queries/                     # list_bonus_points, get_user_bonus_balance
│       │   ├── event_handlers/              # on_bonus_point_notification
│       │   └── dtos.py, ports.py
│       ├── infrastructure/                  # Isolated BonusPointModel (0 is_deleted), AsyncBonusPointRepository, SqlBonusPointQueryPort
│       ├── controller.py, providers.py
└── tests/
    └── integration/
        └── phase5/                          # Integration tests Full Async trên PostgreSQL thật
```

**Structure Decision**: Tiếp nối nhất quán mô hình Modular Monolith + CQRS của Pha 3 & 4, giữ `violation` và `bonus_point` là 2 sổ cái bất biến hoàn toàn độc lập, và dùng `UserMonthlyStatsPort` để đồng bộ `monthly_stats` trong cùng `AsyncUnitOfWork` mà không phá vỡ rào chắn `tach.toml`.

## Complexity Tracking

Không có vi phạm Hiến pháp nào cần giải trình.
