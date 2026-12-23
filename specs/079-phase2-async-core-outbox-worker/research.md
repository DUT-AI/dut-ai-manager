# Nghiên cứu kỹ thuật: Pha 2 — Tầng Lõi Bất Đồng Bộ, Đơn Vị Giao Dịch & Tiến Trình Nền Độc Lập

**Feature**: `079-phase2-async-core-outbox-worker` | **Date**: 2026-12-16

---

## 1. Driver PostgreSQL Bất Đồng Bộ & Cấu Hình Bể Kết Nối

- **Decision**: Sử dụng `sqlalchemy.ext.asyncio.create_async_engine` kết hợp driver **`psycopg` v3 async** (`postgresql+psycopg://...`) đã được cấu hình sẵn trong `Settings.SQLALCHEMY_DATABASE_URI` (`psycopg>=3.3.2` trong `pyproject.toml`), kèm tham số bể kết nối tường minh: `pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`, `pool_recycle=1800`, `expire_on_commit=False` trên `async_sessionmaker[AsyncSession]`.
- **Rationale**:
  - Giữ nguyên chuỗi kết nối `postgresql+psycopg://` cho cả Runtime Async và Alembic CLI (không phải duy trì 2 URI khác nhau giữa `asyncpg` và `psycopg2`).
  - `pool_pre_ping=True` và `pool_recycle=1800` loại bỏ lỗi đứt kết nối ngầm khi PostgreSQL đóng idle connection.
  - `expire_on_commit=False` bắt buộc trên `AsyncSession` để tránh lỗi `MissingGreenlet` khi truy cập thuộc tính sau `await session.commit()`.
- **Alternatives considered**:
  - Chuyển sang `asyncpg`: **Loại bỏ** vì đòi hỏi đổi scheme sang `postgresql+asyncpg://` và cấu hình riêng URI sync cho Alembic trong khi `psycopg` v3 đã cài sẵn và hỗ trợ native async.

---

## 2. Thiết Kế Explicit `AsyncUnitOfWork` & `AggregateRoot`

- **Decision**:
  - Định nghĩa `AggregateRoot[TId]` tại `backend/app/shared/domain/aggregate.py` với `version: int = 1` và `_pending_events: list[DomainEvent]` (dùng Pydantic `PrivateAttr`), cung cấp các phương thức `record_event(event)`, `pull_events()` và `bump_version()`.
  - Định nghĩa giao thức `AsyncUnitOfWork` (`Protocol`) tại `backend/app/shared/domain/unit_of_work.py` và cài đặt `SqlAlchemyAsyncUnitOfWork` tại `backend/app/shared/infrastructure/unit_of_work.py`.
  - **Không auto-commit ở Dishka `get_session`**: `AsyncSession` mặc định chỉ phục vụ đường Đọc (Queries) hoặc được đóng gói trong `AsyncUnitOfWork` cho đường Ghi (Commands). Khi `await uow.commit()` được gọi:
    1. Thu thập toàn bộ sự kiện từ các `AggregateRoot` đã đăng ký (`uow.track(aggregate)`) cùng các sự kiện trực tiếp (`uow.stage_event(...)`).
    2. Ghi toàn bộ sự kiện xuống bảng `outbox_events` thông qua `AsyncOutboxRepository.add_events(...)` trên **chính `AsyncSession` hiện tại**.
    3. Gọi `await self.session.commit()` nguyên tử. Nếu bất kỳ bước nào ném lỗi -> `await self.session.rollback()` hủy cả thay đổi dữ liệu lẫn sự kiện Outbox.
- **Rationale**: Tuân thủ 100% nguyên tắc CQRS thực dụng (Read không mở write transaction) và đảm bảo At-Least-Once Outbox không bao giờ phát sinh Ghost Notification.
- **Alternatives considered**:
  - Giữ auto-commit ở cuối Dishka `Scope.REQUEST` generator: **Loại bỏ** vì mọi GET request đều tạo giao dịch thừa và không thể kiểm soát chính xác thời điểm ghi Outbox trước commit.

---

## 3. Kiến Trúc Tiến Trình Worker Độc Lập: Outbox Relay Đa Worker + Cron 1 Worker

- **Decision**:
  - Xây dựng gói tiến trình nền độc lập `backend/app/worker/` với entrypoint `python -m app.worker.main` (chạy tách biệt hoàn toàn với `uvicorn app.main:app`):
    1. **Outbox Relay (Hỗ trợ chạy song song nhiều Worker)**: Sử dụng `SELECT ... FROM outbox_events WHERE status = 'PENDING' AND available_at <= NOW() ORDER BY available_at ASC, created_at ASC LIMIT :batch_size FOR UPDATE SKIP LOCKED` để nhận lô sự kiện và chuyển trạng thái sang `PROCESSING` trong giao dịch nhận việc ngắn; mỗi sự kiện được xử lý trong một `Scope.REQUEST` Dishka mới (có `AsyncSession` độc lập).
    2. **Retry Exponential Backoff & `DEAD_LETTER` + Replay**: Khi handler ném lỗi, tăng `retry_count += 1`: nếu `retry_count >= max_retries` -> chuyển `status = 'DEAD_LETTER'`, ngược lại giữ `status = 'PENDING'` với `available_at = now_utc + timedelta(seconds=base_delay * (2 ** (retry_count - 1)))` (mặc định `base_delay = 15s`, cap tối đa `3600s`). Cung cấp hàm `AsyncOutboxRepository.replay_dead_letter(event_id)` và CLI `python -m app.worker.replay_cli` chỉ cho phép replay các bản ghi đang ở `DEAD_LETTER`.
    3. **Cron Jobs (Đảm bảo chỉ chạy trên 1 Worker duy nhất)**: Tái sử dụng `RedisSchedulerCoordinator` (atomic Lua lock trên Redis) gắn vào `WorkerCronCoordinator` trong tiến trình Worker (xóa hẳn khỏi `main.py` của Web API). Nhờ đó khi scale lên N Worker, cả N Worker cùng xử lý Outbox song song nhưng chỉ duy nhất 1 Worker giữ Leader Lock thực thi các lịch Cron.
- **Rationale**: Tận dụng tối đa PostgreSQL (`FOR UPDATE SKIP LOCKED`) + Redis (`RedisSchedulerCoordinator`) sẵn có của dự án mà không cần thêm broker phức tạp hay phụ thuộc nặng; có thể kiểm thử deterministic 100% bằng `await relay.run_once()`.
- **Alternatives considered**:
  - Đưa thêm Celery/RabbitMQ: **Loại bỏ** vì tăng chi phí hạ tầng không cần thiết cho quy mô dự án.

---

## 4. Làm Sạch Tầng Lõi & Hàng Rào Kiểm Soát Tự Động (Zero Legacy Core)

- **Decision**:
  - Xóa bỏ dứt điểm các tệp lõi cũ:
    - `backend/app/shared/infrastructure/database.py` (Sync Engine trùng lặp)
    - `backend/app/core/database.py` (Sync Session cũ)
    - `backend/app/shared/infrastructure/base_repository.py` (BaseRepository dùng `hasattr`/`session.merge`)
    - `backend/app/shared/domain/event_bus.py` (Static global EventBus import ngược infrastructure)
    - `backend/app/shared/infrastructure/request_context.py` (ContextVar Service Locator)
    - `backend/app/core/context.py` & `backend/app/middleware/auth.py` (ContextVar `get_current_user_id` ẩn)
    - `backend/app/core/events.py` (Đăng ký handler cũ trên static EventBus)
  - Tách phần SQLAlchemy ra khỏi `backend/app/shared/domain/query_support.py` sang `backend/app/shared/infrastructure/sqlalchemy_query_builder.py`.
  - Chuyển `UnifiedNotificationDispatcher` sang `AsyncNotificationDispatcher` hoạt động hoàn toàn bất đồng bộ với `AsyncSession` độc lập trên Worker (không còn `asyncio.create_task` mượn session request).
  - Bật thêm rule `ASYNC` trong `backend/pyproject.toml` (`ruff`), mở rộng `backend/tach.toml` (`strict_enforced_paths` bổ sung các tệp domain lõi mới + `forbidden_legacy_files` trong `test_architecture_fitness.py`) và kiểm tra kiểu tĩnh bằng `ty` (đã cài sẵn trong dev dependencies!).
- **Rationale**: Đúng nguyên tắc Thác nước của Pha 2 đã được người dùng xác nhận — khóa sạch 100% nền lõi trước khi xây lại 16 phân hệ từ Pha 3 đến Pha 6.
