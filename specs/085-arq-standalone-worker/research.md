# Nghiên cứu Kỹ thuật (Phase 0): Tách Dedicated Worker `arq` (`worker/`)

**Feature**: `085-arq-standalone-worker` | **Date**: 2026-12-19

## 1. Cấu trúc Thư mục `worker/` & Packaging Monorepo (`uv` + `worker/Dockerfile`)

- **Decision**:
  - Tạo thư mục `worker/` nằm cùng cấp với `backend/` và `frontend/`:
    - `worker/pyproject.toml` khai báo `arq>=0.26.1` và phụ thuộc local package `backend` (`[tool.uv.sources] backend = { path = "../backend" }`), package Python là `worker_app/`.
    - `worker/Dockerfile`: Multi-stage build giống `backend/Dockerfile` (`python:3.12-slim` + `ghcr.io/astral-sh/uv:0.5.11` + `libpq5`), dùng **build context là thư mục gốc repo (`.`)** để copy cả `backend/` và `worker/`, cài `uv sync`, đặt `PYTHONPATH=/app/backend:/app/worker`, và khởi chạy `CMD ["arq", "worker_app.settings.WorkerSettings"]`.
    - `docker-compose.yml`: Thêm service `worker` với `build: { context: ., dockerfile: worker/Dockerfile }`, `depends_on: [postgres, redis]`, và healthcheck gọi `arq --check worker_app.settings.WorkerSettings`.
- **Rationale**: Tái sử dụng 100% Dishka providers, `AsyncSession`, `AsyncUnitOfWork`, và 16 module handlers của `backend/` mà không sao chép bất kỳ dòng code nghiệp vụ nào.

## 2. Mô hình 3 Luồng trên `arq` (`WorkerSettings`)

- **Decision**:
  1. **Lifecycle (`on_startup` / `on_shutdown`)**:
     - `on_startup(ctx)`: Khởi tạo Dishka `AsyncContainer` (gồm `InfrastructureProvider` + 16 module providers), `OutboxHandlerRegistry`, `OutboxRelayRunner`, và chạy `relay_task = asyncio.create_task(relay.run_forever(stop_event))` song song bên trong event loop của `arq`; đồng thời khởi tạo `RedisSchedulerCoordinator` cho quyền Leader Cron.
     - `on_shutdown(ctx)`: Đặt `stop_event.set()`, chờ `relay_task` dừng gọn, giải phóng khóa Leader Redis, và đóng `container.close()`.
  2. **Direct Redis Jobs (`functions`)**:
     - Đăng ký các async job functions mà `backend/` có thể chủ động đẩy qua Redis bằng `JobQueuePort.enqueue(...)`:
       - `sync_homework_job(ctx, homework_id: int)`
       - `rescan_all_homeworks_job(ctx)`
       - `send_web_push_job(ctx, user_id: int, title: str, content: str, url: str | None = None)`
       - `trigger_reminder_scan_job(ctx)`
       - `replay_dead_letter_job(ctx, event_id: str)`
  3. **6 Scheduled Cron Jobs (`cron_jobs` via `arq.cron`)**:
     - Khai báo đủ 6 cron jobs chuẩn bằng `arq.cron(...)`:
       - `cron_meeting_attendance_end_of_day`
       - `cron_meeting_evaluation_overdue`
       - `cron_homework_overdue_scan`
       - `cron_duty_overdue_scan`
       - `cron_reminder_scan_and_send`
       - `cron_reminder_housekeeping`
     - Mỗi cron wrapper kiểm tra khóa phân tán Redis (`RedisSchedulerCoordinator` / distributed lock `SET NX EX`) trước khi thực thi handler trong một Dishka request scope mới $\rightarrow$ đảm bảo khi scale N worker replicas, chỉ duy nhất 1 Worker thực thi mỗi chu kỳ cron.
- **Rationale**: Giữ PostgreSQL `outbox_events` làm nguồn chân lý duy nhất cho Transactional Outbox (0 chồng chéo 2 tầng retry), đồng thời tận dụng trọn vẹn `arq` cho Direct Redis Jobs, `arq.cron`, `arq --check` healthcheck và graceful shutdown.

## 3. Cổng Đẩy Job từ Backend (`JobQueuePort`)

- **Decision**:
  - Định nghĩa `JobQueuePort(Protocol)` thuần domain tại `backend/app/shared/domain/job_queue.py` (`async def enqueue(self, job_name: str, *args: object, defer_by: timedelta | None = None, job_id: str | None = None, **kwargs: object) -> str | None`).
  - Triển khai `ArqJobQueueAdapter` tại `backend/app/shared/infrastructure/arq_job_queue.py` dùng `arq.create_pool(RedisSettings(...))`, đăng ký vào `InfrastructureProvider` (`Scope.APP`, tự đóng pool khi Gateway shutdown).
  - Thêm `arq>=0.26.1` vào `backend/pyproject.toml` để `backend` (và pytest) có sẵn `ArqRedis` client tạo job.
- **Rationale**: Giữ `domain/` và `application/` của `backend/` sạch 100% không import `arq` trực tiếp, dễ mock trong unit/integration tests.

## 4. Xóa bỏ `backend/app/worker/` cũ (Tuân thủ Hiến pháp X)

- **Decision**:
  - Di chuyển toàn bộ logic từ `backend/app/worker/` sang `worker/worker_app/` (`container.py`, `registry.py`, `outbox_relay.py`, `cron_runner.py`, `jobs.py`, `cron_jobs.py`, `settings.py`, `replay_cli.py`).
  - Xóa thư mục `backend/app/worker/` (không giữ wrapper alias trùng lặp theo Hiến pháp X).
  - Cập nhật `backend/pyproject.toml` (`[tool.pytest.ini_options] pythonpath = [".", "../worker"]`) và cập nhật trực tiếp toàn bộ import `from app.worker.*` trong `backend/tests/integration/phase2..7/` sang `from worker_app.*` để bảo toàn 100% bộ hồi quy 159 tests.
- **Rationale**: Không bao giờ tồn tại 2 worker song song trong repo.
