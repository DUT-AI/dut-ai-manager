# Kế hoạch Triển khai: PHA 4 — Xây lại Tầng Tài nguyên Nghiệp vụ Gốc (`meeting`, `homework`, `duty`)

**Branch**: `081-phase4-core-resources` | **Date**: 2026-12-16 | **Spec**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/081-phase4-core-resources/spec.md)

**Input**: Feature specification from `/specs/081-phase4-core-resources/spec.md`

## Summary

Di cư hoàn toàn 3 phân hệ tài nguyên nghiệp vụ gốc (`meeting` & `homework` ở Tier 4 $\rightarrow$ `duty` ở Tier 5) sang kiến trúc **Strict Modular Monolith + Pragmatic CQRS + 100% Native Async + Explicit `AsyncUnitOfWork` + Outbox Worker**. Xây dựng `Meeting` tự trị hoàn toàn về ghế ngồi và khóa đồng thời (`FOR UPDATE` + `version`), giữ vững SSOT đánh giá trên `Homework`, giải phóng trách nhiệm nhắc trực nhật về `duty` qua Outbox Consumers trên Worker, đăng ký các Cron Jobs quét quá hạn trên Leader Worker, gắn 3 router lên `app/main.py` và khóa cứng `tach.toml`.

## Technical Context

**Language/Version**: Python 3.12+  
**Primary Dependencies**: FastAPI, SQLAlchemy 2.0 (`AsyncSession` + `psycopg` v3), Pydantic V2 (`ConfigDict(frozen=True)`), Dishka 1.9+, `httpx` (async Quiz/Game API client), `redis.asyncio` (SSE Pub/Sub & Worker Leader lock)  
**Storage**: PostgreSQL (head `053_violation_bonus_ledgers`, không cần migration mới) + Redis  
**Testing**: `pytest`, `pytest-asyncio`, `httpx.AsyncClient` (`ASGITransport`), PostgreSQL thật (kèm concurrency race-condition tests), `ruff`, `ty`, `tests/architecture/`  
**Target Platform**: Linux/macOS server (FastAPI Gateway + Dedicated Outbox & Cron Worker)  
**Project Type**: Backend web service (Modular Monolith)  
**Performance Goals**: Đường đọc `/meetings`, `/meetings/available-seats`, `/homeworks`, `/duties` dùng Pure Async SQL Projection (không N+1, không phụ thuộc `permission_request`); điểm danh ESP32/QR độ trễ thấp và lũy đẳng.  
**Constraints**: Tuân thủ tuyệt đối 10-tier DAG (`backend/tach.toml`); 0 import chéo ngoài `contracts.py`; 0 `fastapi`/`sqlalchemy` trong `domain/` và `application/`; 0 `HTTPException` trong `application/`; 0 `hasattr`/`getattr`/`dict[str, Any]` trong domain & ORM; 100% UTC datetime (`DTZ`).  
**Scale/Scope**: 3 module nghiệp vụ gốc (`meeting`, `homework`, `duty`), mở rộng 1 method trên `UserQueryPort` (`card_code`), cập nhật `app/main.py`, `app/worker/main.py`, `backend/tach.toml`, và bộ integration + concurrency tests Pha 4.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Clean Architecture & Practical DDD**: Đạt — Cô lập 100% ORM models (xóa `UserModel`/`Meeting` relationships xuyên module), tách rõ `domain/`, `application/commands/`, `application/queries/`, `application/event_handlers/`, `infrastructure/`.
- **II. Dishka DI**: Đạt — `MeetingProvider`, `HomeworkProvider`, `DutyProvider` đăng ký đầy đủ Ports, Async Repos, Command/Query/Event Handlers.
- **III. Enterprise UTC (`DTZ`)**: Đạt — Mọi mốc thời gian họp, điểm danh, hạn nộp, lịch trực đều timezone-aware UTC; job cuối ngày/quá hạn chiếu sang `Asia/Ho_Chi_Minh` khi tính ngày địa phương.
- **IV. Event-Driven via Outbox**: Đạt — Xóa sạch static `EventBus` handlers cũ (`meeting/application/event_handlers.py`, `homework/application/event_handlers.py`, `duty/notification_handler.py`), chuyển toàn bộ sang Outbox + Worker.
- **VI. Idempotency**: Đạt — Điểm danh ESP32/QR và Outbox Consumers của `duty` đều lũy đẳng.
- **VII & IX. Single-Responsibility Handlers & Pure Composition**: Đạt — 1 file / 1 CommandHandler hoặc QueryHandler, xóa các file `*_use_case.py` và `manage_duty_use_case.py` cũ.
- **XIII, XIV, XVII, XIX. Type Safety, No Fake Optionals, Typed JSON, SSOT**: Đạt — `DutyChecklistJSON` TypeDecorator cho `cleaning_duties.checklist`, SSOT trên `Homework` & `Meeting`, cấm tuyệt đối `hasattr`/`getattr`/fallback hai đường.

*Post-Design Re-check*: Thiết kế trong `research.md`, `data-model.md`, và `contracts/phase4-contracts.md` đạt 100% các cổng Hiến pháp.

## Project Structure

### Documentation (this feature)

```text
specs/081-phase4-core-resources/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── phase4-contracts.md
└── tasks.md             # Sinh bởi /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── tach.toml                                # Thêm app/meeting, app/homework, app/duty vào strict_enforced_paths
├── app/
│   ├── main.py                              # Đăng ký MeetingProvider, HomeworkProvider, DutyProvider & mount 3 routers
│   ├── worker/
│   │   └── main.py                          # Đăng ký 3 providers, Outbox consumers (duty/notifications) & 4 Leader Cron Jobs
│   ├── user/
│   │   ├── contracts.py                     # Thêm get_summary_by_card_code vào UserQueryPort
│   │   └── infrastructure/query_port.py     # Hiện thực hóa get_summary_by_card_code
│   ├── meeting/                             # Tier 4 (depends_on: ["user", "team"])
│   │   ├── contracts.py
│   │   ├── domain/                          # Meeting AggregateRoot (self-roster + version), Participant, Evaluation, AttendancePolicy
│   │   ├── application/
│   │   │   ├── commands/                    # CRUD, enrollment/transfer/excused, checkin/card/batch/checkout, evaluations, end-of-day/eval-deadline checks
│   │   │   ├── queries/                     # list_meetings, available_seats (100% nội bộ), capacity, evaluation summaries
│   │   │   ├── ports.py                     # Internal repo & read ports
│   │   │   └── sse_broker.py                # Async Redis/in-memory SSE broadcast (0 legacy EventBus)
│   │   ├── infrastructure/                  # Isolated ORM models, Async repos (FOR UPDATE + version), SqlMeetingQueryPort, SqlMeetingEnrollmentPort
│   │   ├── controllers/ & controller.py
│   │   └── providers.py
│   ├── homework/                            # Tier 4 (depends_on: ["user", "team"])
│   │   ├── contracts.py
│   │   ├── domain/                          # Homework AggregateRoot (SSOT), Value Objects, internal ports
│   │   ├── application/
│   │   │   ├── commands/                    # create/update/delete, record_submission, sync/rescan/backfill, check_overdue, extend/restore deadline
│   │   │   ├── queries/                     # paged, detail, my_detail, user_homeworks, submission_status, unsubmitted reports
│   │   │   └── dtos/
│   │   ├── infrastructure/                  # Isolated ORM models, Async repos, async quiz_api (httpx), SqlHomeworkQueryPort, SqlHomeworkDeadlinePort
│   │   ├── controller.py
│   │   └── providers.py
│   └── duty/                                # Tier 5 (depends_on: ["user", "team", "meeting"])
│       ├── contracts.py
│       ├── domain/                          # CleaningDuty AggregateRoot, DutyChecklistItem VO
│       ├── application/
│       │   ├── commands/                    # create/update/delete, toggle_schedule, submit_evidence, approve/reject, check_overdue
│       │   ├── queries/                     # list_duties, get_duty_by_id, my_duties, active_by_meeting
│       │   ├── event_handlers/              # on_trainee_enrolled, on_meeting_schedule_updated, on_duty_scheduled
│       │   └── dtos.py
│       ├── infrastructure/                  # Isolated CleaningDutyModel (DutyChecklistJSON TypeDecorator), AsyncDutyRepository, SqlDutyQueryPort
│       ├── controller.py
│       └── providers.py
└── tests/
    └── integration/
        └── phase4/                          # Integration + concurrency tests cho meeting, homework, duty & worker outbox
```

**Structure Decision**: Tiếp nối chính xác mô hình Modular Monolith + CQRS đã khóa ở Pha 3 cho 3 module tài nguyên gốc (`meeting`, `homework`, `duty`), xóa sạch các file `*_use_case.py`, `event_handlers.py` cũ và `notification_handler.py` cũ sau khi thay thế.

## Complexity Tracking

Không có vi phạm Hiến pháp nào cần giải trình.
