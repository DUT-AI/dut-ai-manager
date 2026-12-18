# Hợp Đồng Giao Thức Tầng Lõi, Worker & Thông Báo Bất Đồng Bộ (Pha 2)

**Feature**: `079-phase2-async-core-outbox-worker` | **Date**: 2026-12-16

---

## 1. Giao Thức `AsyncUnitOfWork` (`backend/app/shared/domain/unit_of_work.py`)

```python
class AsyncUnitOfWork(Protocol):
    async def __aenter__(self) -> AsyncUnitOfWork: ...
    async def __aexit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: object) -> None: ...
    def track(self, aggregate: AggregateRoot[Any], *, aggregate_type: str) -> None: ...
    def stage_event(
        self,
        event: DomainEvent,
        *,
        aggregate_type: str,
        aggregate_id: str,
        available_at: datetime | None = None,
    ) -> None: ...
    async def flush(self) -> None: ...
    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...
```

- Khi thoát `async with uow:` mà có ngoại lệ hoặc chưa gọi `await uow.commit()` -> tự động gọi `await uow.rollback()`.
- Khi `await uow.commit()`: tự động `pull_events()` từ mọi `AggregateRoot` đã `track(...)` + mọi sự kiện `stage_event(...)`, chèn vào `outbox_events` trong cùng giao dịch rồi `await session.commit()`.

---

## 2. Giao Thức Outbox Handler & Registry (`backend/app/worker/registry.py`)

```python
class OutboxEventHandler(Protocol):
    async def handle(self, event: OutboxEventRecord) -> None: ...
```

- `OutboxHandlerRegistry`:
  - `register(event_type: str, handler_cls: type[OutboxEventHandler]) -> None`
  - `get_handlers(event_type: str) -> tuple[type[OutboxEventHandler], ...]`
- Với mỗi sự kiện đã claim từ `outbox_events`, `OutboxRelayRunner` mở một `async with self.container() as request_container:` mới (Dishka `Scope.REQUEST` độc lập cho từng sự kiện), resolve từng `handler_cls` từ `request_container` và `await handler.handle(record)`.

---

## 3. Giao Thức Tiến Trình Worker & Cron (`backend/app/worker/`)

1. **`OutboxRelayRunner` (`outbox_relay.py`)**:
   - `async def run_once(self, batch_size: int = 20) -> int`: Nhặt tối đa `batch_size` bản ghi `PENDING` có `available_at <= now_utc` bằng `FOR UPDATE SKIP LOCKED`, xử lý toàn bộ, cập nhật `COMPLETED` / retry / `DEAD_LETTER`, trả về số bản ghi đã xử lý.
   - `async def run_forever(self, stop_event: asyncio.Event) -> None`: Vòng lặp polling nhẹ (mặc định `poll_interval_seconds = 1.0`) dừng êm ái khi `stop_event.is_set()`.
2. **`WorkerCronCoordinator` (`cron_runner.py`)**:
   - Quản lý các job định thời (Cron) bằng `RedisSchedulerCoordinator` (khóa phân tán Redis `dut_ai:worker:cron_leader_lock`).
   - Đảm bảo **tuyệt đối chỉ 1 Worker duy nhất** giữ Leader Lock thực thi Cron jobs; khi nhận tín hiệu dừng (`SIGTERM`/`SIGINT`), giải phóng ngay lock qua Lua script để Worker dự phòng (nếu có) tiếp quản tức thời.
3. **Entrypoint Worker (`backend/app/worker/main.py`)**:
   - Chạy bằng `python -m app.worker.main`: khởi tạo Dishka `AsyncContainer`, khởi chạy đồng thời `OutboxRelayRunner` (mọi Worker đều chạy) + `WorkerCronCoordinator` (chỉ 1 Leader chạy Cron), bắt `SIGINT`/`SIGTERM` để graceful shutdown.
4. **Lệnh Replay `DEAD_LETTER` (`backend/app/worker/replay_cli.py`)**:
   - `python -m app.worker.replay_cli <event_uuid>` — phát lại 1 sự kiện `DEAD_LETTER`.
   - `python -m app.worker.replay_cli --all [--event-type <type>]` — phát lại hàng loạt các sự kiện `DEAD_LETTER` phù hợp.

---

## 4. Hợp Đồng `AsyncNotificationDispatcher` (`backend/app/shared/infrastructure/notification/async_dispatcher.py`)

- Chạy hoàn toàn bằng `async/await` trên Worker (không bao giờ gọi `asyncio.create_task` mượn `Session` của HTTP request).
- Nhận `in_app_channel` (ghi bất đồng bộ bằng `AsyncSession` của Worker) + các kênh ngoại vi (`discord_channel`, `zalo_channel`, `web_push_channel`, `email_channel`).
- Trình tự thực thi trong 1 lần `await dispatcher.dispatch(recipient, payload)`:
  1. Lưu In-App Notification vào DB qua `AsyncSession` riêng của Worker.
  2. Gửi song song các kênh ngoại vi bằng `asyncio.gather(..., return_exceptions=True)` với fault isolation (1 kênh lỗi không chặn các kênh khác; nếu tất cả kênh bắt buộc thất bại sẽ raise để Outbox Relay tự động retry theo exponential backoff).
