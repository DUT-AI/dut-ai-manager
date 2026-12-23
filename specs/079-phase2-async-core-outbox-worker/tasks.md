---

description: "Danh sách tác vụ triển khai cho Pha 2 — Xây mới Tầng Lõi Bất Đồng Bộ, Đơn Vị Giao Dịch & Tiến Trình Nền Độc Lập"
---

# Tasks: Pha 2 — Xây Mới Tầng Lõi Bất Đồng Bộ, Đơn Vị Giao Dịch & Tiến Trình Nền Độc Lập

**Input**: Design documents from `/specs/079-phase2-async-core-outbox-worker/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/core-runtime-contracts.md`, `quickstart.md`

**Tests**: Có bao gồm bộ integration tests trên PostgreSQL thật (`tests/integration/phase2/`), mở rộng Architecture Fitness Suite (`tests/architecture/test_architecture_fitness.py`), `ruff check` (gồm `DTZ` + `ASYNC`) và `ty check` theo cổng khóa bắt buộc của Pha 2.

**Organization**: Tác vụ được nhóm theo từng User Story trong `spec.md` (`US1`, `US2`, `US3`) để triển khai và kiểm chứng rõ ràng theo thứ tự phụ thuộc.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác tệp, không phụ thuộc tác vụ chưa hoàn thành)
- **[Story]**: Nhãn User Story tương ứng (`[US1]`, `[US2]`, `[US3]`)
- Tất cả tác vụ đều nêu rõ đường dẫn tệp cụ thể.

---

## Phase 1: Setup (Cấu hình Linting, DB Pool & Khung Thư mục Worker)

**Purpose**: Bổ sung cấu hình bể kết nối Async DB + Outbox Worker, kích hoạt kiểm tra `ASYNC` trong `ruff`, và khởi tạo gói `app/worker/` cùng `tests/integration/phase2/`.

- [X] T001 [P] Bổ sung các biến cấu hình bể kết nối và Outbox Worker (`DB_POOL_SIZE: int = 10`, `DB_MAX_OVERFLOW: int = 20`, `DB_POOL_RECYCLE: int = 1800`, `OUTBOX_POLL_INTERVAL_SECONDS: float = 1.0`, `OUTBOX_BATCH_SIZE: int = 20`, `OUTBOX_BASE_RETRY_SECONDS: int = 15`, `OUTBOX_MAX_RETRIES: int = 5`, `OUTBOX_MAX_BACKOFF_SECONDS: int = 3600`) vào `Settings` trong `backend/app/core/config.py`
- [X] T002 [P] Bật rule `"ASYNC"` trong `[tool.ruff.lint] select` tại `backend/pyproject.toml`
- [X] T003 [P] Khởi tạo package tiến trình nền và thư mục kiểm thử tích hợp Pha 2 tại `backend/app/worker/__init__.py` và `backend/tests/integration/phase2/__init__.py`

---

## Phase 2: Foundational (Hạt nhân Domain Thuần khiết cho UoW, Aggregate & Outbox)

**Purpose**: Xây dựng toàn bộ các lớp/giao thức Domain thuần Python (0 phụ thuộc `fastapi`/`starlette`/`sqlalchemy`) làm nền tảng chung cho cả `US1`, `US2` và `US3`.

**⚠️ CRITICAL**: Phải hoàn tất Phase 2 trước khi bắt đầu các User Story.

- [X] T004 [P] Tạo lớp cơ sở `AggregateRoot[TId]` kế thừa `BaseGenericEntity[TId]` bổ sung `version: int = 1`, `_pending_events: list[DomainEvent] = PrivateAttr(default_factory=list)` và các phương thức `record_event(event)`, `pull_events() -> list[DomainEvent]`, `bump_version()` (dùng `datetime.now(UTC)`) trong `backend/app/shared/domain/aggregate.py`
- [X] T005 [P] Tạo `OutboxStatus(StrEnum)` (`PENDING`, `PROCESSING`, `COMPLETED`, `DEAD_LETTER`) và Value Object bất biến `OutboxEventRecord(BaseModel)` (`ConfigDict(frozen=True)`) ánh xạ đầy đủ 12 cột của bảng `outbox_events` trong `backend/app/shared/domain/outbox.py`
- [X] T006 Tạo giao thức `AsyncUnitOfWork(Protocol)` (`__aenter__`, `__aexit__`, `track(aggregate, *, aggregate_type)`, `stage_event(event, *, aggregate_type, aggregate_id, available_at=None)`, `flush()`, `commit()`, `rollback()`) trong `backend/app/shared/domain/unit_of_work.py`
- [X] T007 [P] Tách toàn bộ phần biên dịch SQLAlchemy (`apply_query_support`, `apply_filters_only`, imports `sqlalchemy`) ra khỏi `backend/app/shared/domain/query_support.py` sang `backend/app/shared/infrastructure/sqlalchemy_query_builder.py`, giữ lại chỉ các pure Value Objects trong `backend/app/shared/domain/query_support.py`

**Checkpoint**: Tầng `shared/domain/` hoàn toàn thuần khiết — sẵn sàng xây dựng Async UoW (`US1`), Dedicated Worker (`US2`) và dọn dẹp tầng lõi (`US3`).

---

## Phase 3: User Story 1 - Vận hành giao dịch dữ liệu bất đồng bộ toàn phần và lưu sự kiện nguyên tử (Priority: P1) 🎯 MVP

**Goal**: Xây dựng `AsyncEngine` (`psycopg` v3 async có pool/pre-ping/recycle), `async_sessionmaker[AsyncSession]` (`expire_on_commit=False`, không auto-commit), `OutboxEventModel`, `AsyncOutboxRepository`, `SqlAlchemyAsyncUnitOfWork` ghi nguyên tử thực thể + `outbox_events` trong 1 transaction, và chứng minh trên PostgreSQL thật.

**Independent Test**: Chạy `pytest backend/tests/integration/phase2/test_async_uow_and_outbox.py -k "atomic or rollback" -v` xác nhận trên PostgreSQL thật: (1) commit lưu đồng thời dữ liệu + `outbox_events`, (2) exception giữa chừng rollback cả hai (0 sự kiện ma).

### Implementation for User Story 1

- [X] T008 [P] [US1] Tạo ORM Model `OutboxEventModel` ánh xạ 1-1 bảng `outbox_events` (12 cột + phương thức `to_record() -> OutboxEventRecord` và `from_record(record)`) trong `backend/app/shared/infrastructure/outbox_model.py`
- [X] T009 [US1] Triển khai `AsyncOutboxRepository` trên `AsyncSession` với các phương thức: `add_events`, `claim_pending_batch(batch_size)` dùng `SELECT ... WHERE status = 'PENDING' AND available_at <= :now ORDER BY available_at ASC, created_at ASC LIMIT :batch_size FOR UPDATE SKIP LOCKED` và cập nhật `status = 'PROCESSING'`, `mark_completed(event_id)`, `mark_retry_or_dead_letter(event_id, error_message, base_delay_seconds, max_backoff_seconds)` (tính `min(max_backoff, base * 2**(new_retry - 1))`, chuyển `DEAD_LETTER` khi `new_retry >= max_retries`), `replay_dead_letter(event_id)` (ném `EntityNotFoundError` nếu không thấy, `InvalidStateTransitionError` nếu khác `DEAD_LETTER`, đặt lại `PENDING` + `retry_count = 0` + `available_at = now_utc` + `last_error = None`), và `replay_all_dead_letters(event_type=None)` trong `backend/app/shared/infrastructure/outbox_repository.py`
- [X] T010 [US1] Triển khai `SqlAlchemyAsyncUnitOfWork` (tuân thủ `AsyncUnitOfWork` Protocol) nhận `async_sessionmaker[AsyncSession]`, tự động `pull_events()` từ mọi `AggregateRoot` đã `track(...)` cùng `stage_event(...)`, ghi vào `outbox_events` qua `AsyncOutboxRepository.add_events(...)` trên cùng `AsyncSession` rồi `await session.commit()`, và tự động `await session.rollback()` khi thoát context có lỗi hoặc chưa commit trong `backend/app/shared/infrastructure/unit_of_work.py`
- [X] T011 [US1] Viết lại `InfrastructureProvider` cung cấp `AsyncEngine` (`create_async_engine` với `pool_size`, `max_overflow`, `pool_pre_ping=True`, `pool_recycle`, đóng gọn bằng `await engine.dispose()` ở teardown `Scope.APP`), `async_sessionmaker[AsyncSession]` (`expire_on_commit=False`), `AsyncSession` (`Scope.REQUEST`, không auto-commit), `AsyncOutboxRepository` (`Scope.REQUEST`), `AsyncUnitOfWork` (`Scope.REQUEST`), `Redis` (`Scope.APP`), và các client hạ tầng (`EmailService`, `MinioService`, `DiscordService`, `TTSService`) trong `backend/app/shared/providers.py`

### Tests for User Story 1

- [X] T012 [US1] Viết integration tests trên PostgreSQL thật kiểm chứng `AggregateRoot -> SqlAlchemyAsyncUnitOfWork -> outbox_events` cho kịch bản atomic commit (dữ liệu + sự kiện cùng lưu bền vững) và rollback khi gặp `DomainError` / `RuntimeError` (0 bản ghi sót lại) trong `backend/tests/integration/phase2/test_async_uow_and_outbox.py`

**Checkpoint**: User Story 1 hoàn tất — nền tảng Full Async DB + Explicit `AsyncUnitOfWork` + Outbox nguyên tử hoạt động chuẩn xác trên PostgreSQL thật.

---

## Phase 4: User Story 2 - Tách biệt tiến trình nền độc lập xử lý Outbox, thông báo đa kênh và lịch định thời (Priority: P1)

**Goal**: Xây dựng tiến trình Worker độc lập (`backend/app/worker/`): hỗ trợ chạy song song nhiều Worker cho Outbox Relay (`FOR UPDATE SKIP LOCKED`, Dishka `Scope.REQUEST` riêng cho mỗi event, exponential backoff -> `DEAD_LETTER` + CLI Replay), đảm bảo Cron chỉ chạy trên **1 Worker duy nhất** qua `RedisSchedulerCoordinator`, và cung cấp `AsyncNotificationDispatcher` chạy hoàn toàn bất đồng bộ trên Worker.

**Independent Test**: Chạy `pytest backend/tests/integration/phase2/ -v` xác nhận: (1) 2 `OutboxRelayRunner` chạy đồng thời xử lý 10 sự kiện không trùng lặp, (2) lỗi liên tục -> backoff -> `DEAD_LETTER` -> Replay thành công, (3) 2 `WorkerCronCoordinator` tranh khóa Redis -> đúng 1 Leader chạy Cron và failover khi Leader dừng, (4) `AsyncNotificationDispatcher` lưu In-App bằng `AsyncSession` riêng và fault-isolate các kênh ngoại vi.

### Implementation for User Story 2

- [X] T013 [P] [US2] Tạo `OutboxEventHandler(Protocol)` (`async def handle(self, event: OutboxEventRecord) -> None`) và `OutboxHandlerRegistry` (`register(event_type, handler_cls)`, `get_handlers(event_type)`) trong `backend/app/worker/registry.py`
- [X] T014 [US2] Tạo `OutboxRelayRunner` triển khai `run_once(batch_size)` (claim batch qua `AsyncOutboxRepository`, mở `async with self.container() as scope:` Dishka `Scope.REQUEST` riêng cho từng sự kiện, chạy lần lượt các handlers đã đăng ký, đánh dấu `COMPLETED` hoặc `mark_retry_or_dead_letter`) và `run_forever(stop_event)` trong `backend/app/worker/outbox_relay.py`
- [X] T015 [P] [US2] Tạo `WorkerCronCoordinator` bọc `RedisSchedulerCoordinator` (khóa phân tán Redis `dut_ai:worker:cron_leader_lock`) đảm bảo chỉ duy nhất 1 Worker giữ Leader Lock thực thi các cron jobs đã đăng ký và giải phóng khóa gọn gàng khi dừng trong `backend/app/worker/cron_runner.py`
- [X] T016 [P] [US2] Xây dựng `AsyncNotificationDispatcher` chạy 100% bất đồng bộ trên Worker (lưu In-App Notification bằng `AsyncSession` riêng của Worker qua `AsyncInAppNotificationStore`, sau đó phát tán song song tới các kênh ngoại vi bằng `asyncio.gather(..., return_exceptions=True)` với fault isolation, không dùng `asyncio.create_task` mượn session request) trong `backend/app/shared/infrastructure/notification/async_dispatcher.py`
- [X] T017 [US2] Tạo entrypoint tiến trình nền độc lập `python -m app.worker.main` khởi tạo Dishka `AsyncContainer`, chạy song song `OutboxRelayRunner.run_forever(stop_event)` và `WorkerCronCoordinator`, xử lý tín hiệu `SIGINT`/`SIGTERM` đóng gọn khóa Redis và bể kết nối DB trong `backend/app/worker/main.py`
- [X] T018 [P] [US2] Tạo lệnh CLI nội bộ `python -m app.worker.replay_cli` hỗ trợ phát lại 1 sự kiện (`<event_uuid>`) hoặc hàng loạt (`--all [--event-type <type>]`) các sự kiện `DEAD_LETTER` qua `AsyncOutboxRepository` trong `backend/app/worker/replay_cli.py`

### Tests for User Story 2

- [X] T019 [US2] Bổ sung integration tests cho multi-worker `FOR UPDATE SKIP LOCKED` (2 Worker chạy song song xử lý 10 sự kiện -> đúng 10 lần xử lý, 0 trùng lặp) và luồng `Exponential Backoff -> DEAD_LETTER -> Replay` (kèm guard từ chối Replay bản ghi đã `COMPLETED`) vào `backend/tests/integration/phase2/test_async_uow_and_outbox.py`
- [X] T020 [P] [US2] Viết tests cho `WorkerCronCoordinator` (2 Worker tranh khóa -> chỉ 1 Leader chạy Cron, Standby tiếp quản khi Leader stop) và `AsyncNotificationDispatcher` (lưu In-App bằng AsyncSession độc lập + fault isolation khi 1 kênh ngoại vi lỗi) trong `backend/tests/integration/phase2/test_worker_cron_and_gateway.py`

**Checkpoint**: User Story 2 hoàn tất — Worker độc lập vận hành tin cậy cho Outbox đa Worker, Replay `DEAD_LETTER`, Cron 1-Worker và Async Notification.

---

## Phase 5: User Story 3 - Làm sạch nền tảng lõi, bảo mật cổng giao tiếp và kích hoạt hàng rào kiểm soát tự động (Priority: P2)

**Goal**: Xóa bỏ dứt điểm 8 tệp legacy lõi cũ, dọn sạch `app/main.py` thành FastAPI Gateway v2 tinh khiết (không còn APScheduler, `request_container_middleware`, `set_user_context`, hay các provider cũ chưa di cư), và nâng cấp `tach.toml` + `test_architecture_fitness.py` chặn vĩnh viễn tệp legacy tái xuất hiện.

**Independent Test**: Chạy `pytest backend/tests/architecture/test_architecture_fitness.py backend/tests/integration/phase2/test_worker_cron_and_gateway.py -v` xác nhận 0 tệp legacy tồn tại, `shared/domain/` 100% không import `sqlalchemy`/`fastapi`, và Gateway v2 khởi động sạch + xử lý `DomainError` + che dấu log nhạy cảm chính xác.

### Implementation for User Story 3

- [X] T021 [US3] Xóa bỏ dứt điểm 8 tệp lõi cũ đã khai tử: `backend/app/core/context.py`, `backend/app/core/database.py`, `backend/app/core/events.py`, `backend/app/middleware/auth.py`, `backend/app/shared/domain/event_bus.py`, `backend/app/shared/infrastructure/database.py`, `backend/app/shared/infrastructure/base_repository.py`, và `backend/app/shared/infrastructure/request_context.py`
- [X] T022 [US3] Dọn sạch `backend/app/main.py` thành FastAPI Gateway v2: gỡ bỏ `bootstrap_events`, `RedisSchedulerCoordinator`, `request_container_middleware`, `set_user_context`, chỉ đăng ký `InfrastructureProvider` (sẵn sàng mount lại từng module provider/router khi di cư xong ở Pha 3–6), giữ `/health`, `/static/assets` và đầy đủ 4 global exception handlers (`RequestValidationError`, `BadRequestException`, `DomainError`, `StarletteHTTPException`, `Exception`) có `redact_sensitive_data` trong `backend/app/main.py`
- [X] T023 [P] [US3] Cập nhật `strict_enforced_paths` bổ sung `app/shared/domain/aggregate.py`, `app/shared/domain/outbox.py`, `app/shared/domain/unit_of_work.py`, `app/shared/domain/query_support.py` và khai báo `forbidden_legacy_files` cho 8 tệp đã xóa trong `backend/tach.toml`
- [X] T024 [US3] Mở rộng `backend/tests/architecture/test_architecture_fitness.py` thêm kiểm tra: (1) không một tệp nào trong `forbidden_legacy_files` được phép tồn tại, (2) toàn bộ tệp trong `app/shared/domain/` không import `fastapi`/`starlette`/`sqlalchemy`/`.infrastructure.` trong `backend/tests/architecture/test_architecture_fitness.py`

### Tests for User Story 3

- [X] T025 [US3] Bổ sung tests kiểm chứng FastAPI Gateway v2 (`create_app()` khởi động sạch không gắn scheduler, `/health` trả `200`, `DomainError` trả đúng HTTP status & envelope, request body lỗi chứa `password`/`token` bị che dấu thành `***REDACTED***`) vào `backend/tests/integration/phase2/test_worker_cron_and_gateway.py`

**Checkpoint**: User Story 3 hoàn tất — tầng Core & Shared hoàn toàn tinh khiết 100%, không còn bóng dáng legacy sync/static/ContextVar.

---

## Phase 6: Polish & Cross-Cutting Concerns (Khóa Cổng Nghiệm Thu Pha 2)

**Purpose**: Chạy toàn bộ bộ kiểm định chất lượng tĩnh (`ruff`, `ty`) và bộ kiểm thử cổng khóa Pha 2 theo `quickstart.md`.

- [X] T026 Chạy kiểm tra lint (`ruff check` gồm `DTZ` và `ASYNC`) và kiểm tra kiểu tĩnh (`ty check`) trên toàn bộ mã nguồn tầng lõi và Worker mới (`backend/app/core`, `backend/app/shared`, `backend/app/worker`, `backend/app/main.py`, `backend/tests/architecture`, `backend/tests/integration/phase2`)
- [X] T027 [P] Chạy trọn bộ kiểm thử cổng khóa Pha 2 (`pytest backend/tests/architecture/ backend/tests/unit/architecture/ backend/tests/integration/phase2/ -v`) và đối chiếu 100% tiêu chí thành công trong `specs/079-phase2-async-core-outbox-worker/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Chạy ngay lập tức (`T001`, `T002`, `T003` chạy song song).
- **Foundational (Phase 2)**: Phụ thuộc Phase 1 — **CHẶN** toàn bộ User Stories (`T004`, `T005`, `T007` chạy song song; `T006` chạy sau `T004`).
- **User Story 1 (Phase 3 - P1 🎯 MVP)**: Phụ thuộc Phase 2 (`T008` -> `T009` -> `T010` -> `T011` -> `T012`).
- **User Story 2 (Phase 4 - P1)**: Phụ thuộc `T009` và `T011` của User Story 1 (`T013`, `T015`, `T016`, `T018` có thể chạy song song).
- **User Story 3 (Phase 5 - P2)**: Phụ thuộc `T011` và `T015` (sau khi `InfrastructureProvider` và `WorkerCronCoordinator` mới đã thay thế xong các thành phần cũ thì tiến hành xóa 8 tệp legacy ở `T021`, dọn `main.py` ở `T022`, khóa `tach.toml` ở `T023`–`T024`).
- **Polish (Phase 6)**: Phụ thuộc hoàn tất Phase 3, 4, 5.

### Parallel Opportunities

- **Phase 1**: `T001`, `T002`, `T003` chạy song song.
- **Phase 2**: `T004`, `T005`, `T007` chạy song song.
- **Phase 4 (US2)**: `T013` (`registry.py`), `T015` (`cron_runner.py`), `T016` (`async_dispatcher.py`), `T018` (`replay_cli.py`) chạy song song sau khi xong `T009`.
- **Phase 6**: `T026` (`ruff` + `ty`) và `T027` (`pytest`) chạy song song.

---

## Implementation Strategy

### Waterfall Phase-2 Lock Strategy (Đập & Xây Mới Dứt Điểm Tầng Lõi)

1. Hoàn thành **Phase 1 + Phase 2** (`T001`–`T007`): Khởi tạo cấu hình và toàn bộ Domain Primitives thuần Python (`AggregateRoot`, `OutboxStatus`, `AsyncUnitOfWork`, tách SQLAlchemy khỏi `query_support.py`).
2. Hoàn thành **Phase 3 — US1** (`T008`–`T012`): Xây `AsyncEngine`/`AsyncSession`/`AsyncOutboxRepository`/`SqlAlchemyAsyncUnitOfWork` và chứng minh atomic commit + rollback trên PostgreSQL thật.
3. Hoàn thành **Phase 4 — US2** (`T013`–`T020`): Xây gói `app/worker/` (Outbox Relay đa Worker, Cron 1-Worker Redis Leader Lock, `AsyncNotificationDispatcher`, Replay CLI) và kiểm chứng concurrency + backoff + `DEAD_LETTER` + Replay.
4. Hoàn thành **Phase 5 — US3** (`T021`–`T025`): Xóa dứt điểm 8 tệp legacy, làm sạch `main.py` và khóa cứng `tach.toml` + Fitness Suite.
5. Hoàn thành **Phase 6 — Gate Verification** (`T026`–`T027`): `ruff`, `ty` và toàn bộ bộ kiểm thử Pha 2 xanh 100% $\rightarrow$ **Chính thức đóng cổng Pha 2 và chuyển sang Pha 3 (Xây lại Tầng Đáy: `user`, `rbac`, `auth`, `team`)**.
