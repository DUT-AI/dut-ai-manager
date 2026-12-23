# Implementation Plan: Pha 2 — Xây Mới Tầng Lõi Bất Đồng Bộ, Đơn Vị Giao Dịch & Tiến Trình Nền Độc Lập

**Branch**: `079-phase2-async-core-outbox-worker` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/079-phase2-async-core-outbox-worker/spec.md`

## Summary

Thay thế dứt điểm bộ khung nửa Sync/Async cũ trong `backend/app/core/` và `backend/app/shared/` bằng nền tảng Full Async thế hệ mới trước khi di cư 16 phân hệ nghiệp vụ ở Pha 3–6:
1. **100% Async Database & Explicit `AsyncUnitOfWork`**: Xóa bỏ Sync `Engine`/`Session`, `BaseRepository` cũ, static `EventBus` và `ContextVar` ẩn; xây mới `AsyncEngine` (`psycopg` v3 async có cấu hình pool/pre-ping/recycle), `async_sessionmaker[AsyncSession]`, `AggregateRoot` và `SqlAlchemyAsyncUnitOfWork` ghi nguyên tử dữ liệu + `outbox_events`.
2. **Dedicated Worker Process (`app/worker/`)**: Chạy tách biệt với Web API — hỗ trợ **đa Worker song song** cho Outbox Relay (`FOR UPDATE SKIP LOCKED`, exponential backoff, `DEAD_LETTER` + CLI Replay) và đảm bảo **duy nhất 1 Worker** giữ khóa điều phối Redis (`RedisSchedulerCoordinator`) thực thi tác vụ Cron, đồng thời vận hành `AsyncNotificationDispatcher` với `AsyncSession` riêng của Worker.
3. **Gateway sạch & Hàng rào CI Cứng**: Dọn `main.py` (gỡ APScheduler, gỡ `request_container_middleware` & `set_user_context`, giữ Global `DomainError` + `redact_sensitive_data` handlers), tách SQLAlchemy khỏi `shared/domain/query_support.py`, bật `ruff` rule `ASYNC`, mở rộng `tach.toml` + `test_architecture_fitness.py` chặn tái xuất hiện tệp legacy và kiểm chứng luồng E2E Pha 2 trên PostgreSQL thật.

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI, SQLAlchemy 2.0 Async (`sqlalchemy.ext.asyncio`), `psycopg` v3 async (`postgresql+psycopg`), Dishka (`AsyncContainer`), Redis (`redis.asyncio`), Pydantic v2, Loguru, APScheduler (chỉ dùng bên trong Worker Cron Coordinator, xóa khỏi Web API)

**Storage**: PostgreSQL (bảng `outbox_events` từ Migration `050` của Pha 1) + Redis (khóa phân tán Leader Lock cho Cron trên Worker)

**Testing**: `pytest` + `pytest-asyncio` (Architecture Fitness Suite + Integration Tests trên PostgreSQL thật cho UoW/Outbox/Multi-Worker/Replay/Cron Lock) + `ruff` (`DTZ`, `ASYNC`, `UP`, `B`, `I`) + `ty` (static type check)

**Target Platform**: Linux/macOS Backend Server (2 tiến trình độc lập: `api` qua `uvicorn app.main:app` và `worker` qua `python -m app.worker.main`)

**Project Type**: Modular Monolith Backend Core + Dedicated Worker (`backend/`)

**Performance Goals**: Claim batch Outbox qua partial index `ix_outbox_events_poll` < 5ms; 0 blocking I/O trên FastAPI Event Loop; hỗ trợ chạy N Worker song song với 0 xử lý trùng lặp

**Constraints**: Xóa dứt điểm bộ khung cũ ở Pha 2 (theo quyết định Feature Freeze — các phân hệ nghiệp vụ Pha 3–6 sẽ được nối lại lần lượt khi di cư xong từng pha); 100% UTC-aware timestamps (`DTZ`); 0 `fastapi`/`sqlalchemy` trong `shared/domain/`

**Scale/Scope**: ~14 tệp mới (`aggregate.py`, `unit_of_work.py`, `outbox*.py`, `sqlalchemy_query_builder.py`, gói `app/worker/*`, `async_dispatcher.py`, bộ test tích hợp Pha 2), ~6 tệp cập nhật (`providers.py`, `main.py`, `query_support.py`, `tach.toml`, `pyproject.toml`, `test_architecture_fitness.py`), và ~8 tệp legacy xóa dứt điểm

## Constitution Check

*GATE: Evaluated before Phase 0 and re-checked after Phase 1 design — ALL PASSED.*

| Nguyên tắc Hiến pháp | Trạng thái | Đối chiếu thiết kế Pha 2 |
|----------------------|------------|--------------------------|
| **I. Clean Architecture & Practical DDD** | PASS | Tách hoàn toàn SQLAlchemy khỏi `shared/domain/query_support.py`; định nghĩa `AggregateRoot`, `AsyncUnitOfWork` (Protocol) và `OutboxEventRecord` thuần Python trong `shared/domain/`. |
| **II. Dependency Injection with Dishka** | PASS | Toàn bộ `AsyncEngine`, `async_sessionmaker`, `AsyncSession`, `AsyncUnitOfWork`, `AsyncOutboxRepository`, `Redis` và `AsyncNotificationDispatcher` được cấp phát qua `InfrastructureProvider` trong Dishka (cả ở Web API lẫn Worker). |
| **III. Enterprise UTC Storage** | PASS | Toàn bộ `available_at`, `processed_at`, `created_at` trong Outbox và `AggregateRoot.bump_version()` dùng `datetime.now(UTC)` (`DTZ` clean). |
| **IV. Event-Driven Decoupling** | PASS | Nâng cấp từ in-process static `EventBus` lên **Transactional Outbox + Dedicated Worker** với `AsyncSession` độc lập cho mỗi sự kiện, loại bỏ 100% rủi ro Ghost Notification và lỗi đóng Session sớm. |
| **X. Zero Redundant Backward Compatibility** | PASS | Xóa bỏ dứt điểm toàn bộ giàn giáo cũ (`database.py` thừa, `base_repository.py`, `event_bus.py`, `request_context.py`, `core/context.py`, `middleware/auth.py`, `core/events.py`). |
| **XI. Plain Text Notifications** | PASS | `AsyncNotificationDispatcher` giữ chuẩn plain-text `NotificationPayload` và fault isolation giữa các kênh. |
| **XIII, XIV & XVII. Strict Type Safety & Fail-Fast** | PASS | Loại bỏ `BaseRepository` dùng `hasattr`/`getattr`; mọi constructor trên `SqlAlchemyAsyncUnitOfWork`, `AsyncOutboxRepository`, `OutboxRelayRunner`, `AsyncNotificationDispatcher` khai báo mandatory collaborators non-nullable; kiểm chứng bằng `ty check`. |

## Project Structure

### Documentation (this feature)

```text
specs/079-phase2-async-core-outbox-worker/
├── spec.md                                    # Đặc tả Pha 2 đã làm rõ 3 quyết định vận hành
├── plan.md                                    # Tài liệu này (/speckit-plan)
├── research.md                                # Quyết định kỹ thuật Async Driver, UoW, Worker & Cleanup (Phase 0)
├── data-model.md                              # AggregateRoot, OutboxStatus, OutboxEventRecord & State Diagram (Phase 1)
├── quickstart.md                              # Kịch bản kiểm định cổng khóa Pha 2 trên PostgreSQL thật (Phase 1)
├── checklists/
│   └── requirements.md                        # Bảng kiểm chất lượng đặc tả (16/16 pass)
└── contracts/
    └── core-runtime-contracts.md              # Giao thức AsyncUnitOfWork, Worker Relay, Cron Lock & Replay CLI
```

### Source Code (repository root)

```text
backend/
├── pyproject.toml                                                # [MOD] Bật rule "ASYNC" trong [tool.ruff.lint]
├── tach.toml                                                     # [MOD] Thêm các tệp shared/domain mới vào strict_enforced_paths
├── app/
│   ├── main.py                                                   # [MOD] Gateway v2 sạch: bỏ scheduler/request_container/set_user_context, gắn Dishka Async Core + DomainError/Redaction handlers
│   ├── core/
│   │   ├── config.py                                             # [MOD] Thêm tham số pool DB & Outbox Worker (DB_POOL_SIZE, DB_MAX_OVERFLOW, OUTBOX_POLL_INTERVAL_SECONDS, OUTBOX_BASE_RETRY_SECONDS)
│   │   ├── context.py                                            # [DEL] Xóa ContextVar user_id ẩn
│   │   ├── database.py                                           # [DEL] Xóa Sync database cũ
│   │   ├── events.py                                             # [DEL] Xóa đăng ký static EventBus cũ
│   │   └── scheduler_coordinator.py                              # [KEEP/REUSE] Dùng trong WorkerCronCoordinator (bỏ khỏi Web API)
│   ├── middleware/
│   │   └── auth.py                                               # [DEL] Xóa middleware set ContextVar user_id ẩn
│   ├── shared/
│   │   ├── providers.py                                          # [MOD] Cung cấp AsyncEngine, async_sessionmaker, AsyncSession (no auto-commit), AsyncUnitOfWork, AsyncOutboxRepository, Redis, AsyncNotificationDispatcher
│   │   ├── domain/
│   │   │   ├── aggregate.py                                      # [NEW] AggregateRoot[TId] (version, record_event, pull_events, bump_version)
│   │   │   ├── unit_of_work.py                                   # [NEW] AsyncUnitOfWork Protocol thuần Domain
│   │   │   ├── outbox.py                                         # [NEW] OutboxStatus & OutboxEventRecord (frozen=True)
│   │   │   ├── query_support.py                                  # [MOD] Tách sạch SQLAlchemy, chỉ giữ pure Value Objects
│   │   │   └── event_bus.py                                      # [DEL] Xóa static global EventBus
│   │   └── infrastructure/
│   │       ├── database.py                                       # [DEL] Xóa Sync Engine trùng lặp
│   │       ├── base_repository.py                                # [DEL] Xóa BaseRepository dùng hasattr/session.merge
│   │       ├── request_context.py                                # [DEL] Xóa ContextVar Service Locator
│   │       ├── sqlalchemy_query_builder.py                       # [NEW] Phần biên dịch QuerySupport sang SQLAlchemy chuyển từ domain sang đây
│   │       ├── outbox_model.py                                   # [NEW] ORM Model OutboxEventModel ánh xạ bảng outbox_events
│   │       ├── outbox_repository.py                              # [NEW] AsyncOutboxRepository (add_events, claim_pending_batch SKIP LOCKED, mark_completed, mark_retry_or_dead_letter, replay_dead_letter)
│   │       ├── unit_of_work.py                                   # [NEW] SqlAlchemyAsyncUnitOfWork (track, stage_event, atomic commit + outbox insert, rollback)
│   │       └── notification/
│   │           └── async_dispatcher.py                           # [NEW] AsyncNotificationDispatcher chạy bất đồng bộ trên Worker với AsyncSession độc lập
│   └── worker/
│       ├── __init__.py                                           # [NEW] Package tiến trình nền độc lập
│       ├── registry.py                                           # [NEW] OutboxEventHandler Protocol & OutboxHandlerRegistry
│       ├── outbox_relay.py                                       # [NEW] OutboxRelayRunner (run_once, run_forever, Dishka per-event Scope.REQUEST)
│       ├── cron_runner.py                                        # [NEW] WorkerCronCoordinator (bọc RedisSchedulerCoordinator đảm bảo chỉ 1 Worker chạy Cron)
│       ├── main.py                                               # [NEW] Entrypoint `python -m app.worker.main` với graceful SIGINT/SIGTERM shutdown
│       └── replay_cli.py                                         # [NEW] CLI `python -m app.worker.replay_cli` phát lại DEAD_LETTER
└── tests/
    ├── architecture/
    │   └── test_architecture_fitness.py                          # [MOD] Thêm kiểm tra cấm các tệp legacy tái xuất hiện & purity của shared/domain/query_support.py
    └── integration/
        └── phase2/
            ├── __init__.py                                       # [NEW]
            ├── test_async_uow_and_outbox.py                      # [NEW] Kiểm thử Atomic Commit, Rollback, Multi-Worker SKIP LOCKED, Backoff -> DEAD_LETTER -> Replay trên PostgreSQL thật
            └── test_worker_cron_and_gateway.py                   # [NEW] Kiểm thử 1-Worker Cron Leader Lock, AsyncNotificationDispatcher & FastAPI Gateway v2
```

**Structure Decision**: Tạo mới gói `backend/app/worker/` làm tiến trình nền thứ hai chia sẻ cùng `backend/app/` codebase với Web API (`backend/app/main.py`). Không thêm dependency broker bên ngoài; tận dụng 100% PostgreSQL + Redis + Dishka + `psycopg` v3 async đã có trong `pyproject.toml`.

## Complexity Tracking

Không có vi phạm Hiến pháp dự án. Mọi thành phần đều tinh gọn, đơn trách nhiệm và tuân thủ tuyệt đối ranh giới Clean Architecture.
