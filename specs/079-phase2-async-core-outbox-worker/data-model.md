# Mô Hình Thực Thể Lõi & Vòng Đời Outbox (Pha 2)

**Feature**: `079-phase2-async-core-outbox-worker` | **Date**: 2026-12-16

---

## 1. `AggregateRoot[TId]` (`backend/app/shared/domain/aggregate.py`)

Lớp cơ sở thuần Domain (0 phụ thuộc `fastapi`/`sqlalchemy`) kế thừa `BaseGenericEntity[TId]`:

| Thành phần | Kiểu dữ liệu | Mô tả |
|------------|--------------|-------|
| `version` | `int = 1` | Bộ đếm phiên bản chống ghi đè đồng thời (Optimistic Locking) |
| `_pending_events` | `PrivateAttr(default_factory=list)` (`list[DomainEvent]`) | Hàng đợi sự kiện nội tại chưa phát hành |
| `record_event(event: DomainEvent) -> None` | Method | Ghi nhận 1 sự kiện bất biến phát sinh từ thay đổi trạng thái của Aggregate |
| `pull_events() -> list[DomainEvent]` | Method | Trả về toàn bộ `_pending_events` và xóa sạch bộ đệm nội tại (chống phát trùng) |
| `bump_version() -> None` | Method | Tăng `version += 1` và cập nhật `updated_at = datetime.now(UTC)` |

---

## 2. Value Objects & ORM của Outbox (`outbox.py` & `outbox_model.py`)

### `OutboxStatus(StrEnum)` (`backend/app/shared/domain/outbox.py`)
- `PENDING = "PENDING"` — Sẵn sàng chờ Worker nhặt khi `available_at <= now_utc`
- `PROCESSING = "PROCESSING"` — Đã bị 1 Worker khóa và đang thực thi handler
- `COMPLETED = "COMPLETED"` — Đã xử lý xong thành công (`processed_at` được gán UTC)
- `DEAD_LETTER = "DEAD_LETTER"` — Thất bại chạm ngưỡng `retry_count >= max_retries`, chờ kiểm tra / Replay thủ công

### `OutboxEventRecord` (Pydantic `ConfigDict(frozen=True)`)
Ánh xạ 1-1 với bảng `outbox_events` (đã định nghĩa ở Migration `050_create_outbox_events` trong Pha 1):
- `id: UUID` (UUIDv7)
- `event_type: str` (tối đa 150 ký tự, định dạng `<module>.<event_name>.v1`)
- `aggregate_type: str` (tối đa 80 ký tự)
- `aggregate_id: str` (tối đa 64 ký tự)
- `payload: dict[str, object]` (JSONB đã serialize từ `DomainEvent.model_dump(mode="json")`)
- `status: OutboxStatus`
- `retry_count: int`
- `max_retries: int`
- `available_at: datetime` (UTC-aware)
- `processed_at: datetime | None` (UTC-aware)
- `last_error: str | None`
- `created_at: datetime` (UTC-aware)

---

## 3. Sơ Đồ Chuyển Trạng Thái Outbox

```mermaid
stateDiagram-v2
    [*] --> PENDING : AsyncUoW.commit() ghi sự kiện nguyên tử
    PENDING --> PROCESSING : Worker claim (FOR UPDATE SKIP LOCKED)
    PROCESSING --> COMPLETED : Handler thành công (set processed_at)
    PROCESSING --> PENDING : Handler lỗi & retry_count < max_retries (exponential backoff)
    PROCESSING --> DEAD_LETTER : Handler lỗi & retry_count >= max_retries
    DEAD_LETTER --> PENDING : Replay CLI / replay_dead_letter() (reset retry_count = 0)
```

### Quy tắc Exponential Backoff & Replay
- **Backoff**: `delay_seconds = min(3600, base_delay_seconds * (2 ** (new_retry_count - 1)))` (mặc định `base_delay_seconds = 15`: 15s $\rightarrow$ 30s $\rightarrow$ 60s $\rightarrow$ 120s $\rightarrow$ 240s).
- **Replay Guard**: `replay_dead_letter(event_id)` chỉ chấp nhận bản ghi có `status == OutboxStatus.DEAD_LETTER`; nếu không tìm thấy -> ném `EntityNotFoundError`, nếu không phải `DEAD_LETTER` -> ném `InvalidStateTransitionError`.
