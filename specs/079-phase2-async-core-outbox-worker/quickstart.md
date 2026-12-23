# Hướng Dẫn Kiểm Định Cổng Khóa Pha 2 (`quickstart.md`)

**Feature**: `079-phase2-async-core-outbox-worker` | **Date**: 2026-12-16

Toàn bộ các bước kiểm chứng dưới đây **PHẢI PASS 100%** trên cơ sở dữ liệu PostgreSQL thật (kèm Redis hoặc fake Redis cho bài test đơn vị khóa Cron) trước khi chính thức đóng cổng Pha 2 và bước sang Pha 3.

---

## 1. Kiểm Định Ranh Giới Kiến Trúc, Tệp Khai Tử & Chất Lượng Tĩnh

```bash
cd backend
.venv/bin/pytest tests/architecture/test_architecture_fitness.py -v
.venv/bin/ruff check app/core app/shared app/worker app/main.py tests/architecture tests/unit/architecture tests/integration/phase2
.venv/bin/ty check app/shared/domain app/shared/infrastructure/unit_of_work.py app/shared/infrastructure/outbox_model.py app/shared/infrastructure/outbox_repository.py app/worker
```

**Kỳ vọng**:
- Không còn bất kỳ tệp legacy nào (`event_bus.py`, `base_repository.py`, `request_context.py`, `core/context.py`, `core/database.py`, `shared/infrastructure/database.py`, `core/events.py`, `middleware/auth.py`).
- `app/shared/domain/query_support.py` không import `sqlalchemy`.
- `ruff` (gồm `DTZ`, `ASYNC`, `UP`) và `ty` pass 0 lỗi.

---

## 2. Kiểm Định Luồng E2E Pha 2 Trên PostgreSQL Thật

```bash
cd backend
.venv/bin/pytest tests/integration/phase2/ -v
```

**5 kịch bản bắt buộc phải pass 100%**:
1. **Atomic Commit & Rollback**:
   - Command thành công -> thực thể + bản ghi `outbox_events` (`status = 'PENDING'`) cùng tồn tại trong PostgreSQL.
   - Command ném `DomainError` hoặc `RuntimeError` giữa chừng -> cả thực thể lẫn `outbox_events` đều rollback (0 bản ghi tồn tại).
2. **Multi-Worker `FOR UPDATE SKIP LOCKED`**:
   - Ghi 10 sự kiện `PENDING` vào `outbox_events`, kích hoạt đồng thời 2 `OutboxRelayRunner` chạy song song -> tổng số lần handler thực thi đúng bằng 10 (mỗi sự kiện xử lý đúng 1 lần, 0 trùng lặp).
3. **Exponential Backoff $\rightarrow$ `DEAD_LETTER` $\rightarrow$ Replay**:
   - Mô phỏng handler lỗi liên tiếp `max_retries` lần -> xác minh `retry_count` tăng dần, `available_at` giãn cách tăng dần, đến ngưỡng cuối chuyển sang `DEAD_LETTER` kèm `last_error`.
   - Gọi `replay_dead_letter(event_id)` -> sự kiện quay về `PENDING` (`retry_count = 0`), chạy lại Worker khi handler hết lỗi -> chuyển `COMPLETED` thành công.
   - Gọi `replay_dead_letter` trên sự kiện đã `COMPLETED` -> ném `InvalidStateTransitionError`.
4. **Cron 1-Worker Exclusive Execution**:
   - Hai thực thể `WorkerCronCoordinator` cùng tranh khóa Leader Lock -> chỉ đúng 1 thực thể trở thành `LEADER` chạy Cron, thực thể còn lại ở `STANDBY`; khi Leader shutdown giải phóng khóa -> Standby lập tức tiếp quản.
5. **Gateway Health, `DomainError` Envelope & Sensitive Redaction**:
   - FastAPI app mới (`create_app()`) khởi động không cần APScheduler, không cần `request_container_middleware`; `/health` trả `200`, `DomainError` ánh xạ đúng HTTP status & envelope, mật khẩu/token trong body lỗi bị che thành `***REDACTED***`.
