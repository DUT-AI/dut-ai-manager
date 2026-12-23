# Mô hình Dữ liệu & Trạng thái (Phase 1): Standalone `arq` Worker (`worker/`)

**Feature**: `085-arq-standalone-worker` | **Date**: 2026-12-19

> Không có thay đổi lược đồ PostgreSQL (Alembic head giữ nguyên tại `053_violation_bonus_ledgers`).

## 1. Dữ liệu Lưu trữ trên PostgreSQL (Transactional Outbox)
- Bảng `outbox_events` tiếp tục là nguồn chân lý duy nhất cho mọi sự kiện tích hợp từ 16 phân hệ (`PENDING` $\rightarrow$ `COMPLETED` | `DEAD_LETTER`), được đọc bởi `worker_app.outbox_relay.OutboxRelayRunner` với `FOR UPDATE SKIP LOCKED`.

## 2. Dữ liệu Hàng đợi & Khóa trên Redis (`arq` + Leader Lock)
- **`arq` Queue Keys**: Lưu các Direct Redis Jobs do `backend/` đẩy qua `JobQueuePort.enqueue(...)` (ví dụ `sync_homework_job`, `rescan_all_homeworks_job`, `send_web_push_job`, `trigger_reminder_scan_job`, `replay_dead_letter_job`) và kết quả/healthcheck key của `arq`.
- **Leader Lock Keys (`RedisSchedulerCoordinator` / Cron Execution Lock)**: Khóa phân tán Redis với TTL đảm bảo mỗi chu kỳ cron chỉ chạy trên 1 Worker replica duy nhất.
