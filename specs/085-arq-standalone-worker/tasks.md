# Danh sách Tác vụ (Tasks): Tách Dedicated Worker dùng `arq` (`worker/`) kèm `Dockerfile` riêng

**Input**: Design documents from `/specs/085-arq-standalone-worker/`
**Prerequisites**: [plan.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/085-arq-standalone-worker/plan.md), [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/085-arq-standalone-worker/spec.md), [research.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/085-arq-standalone-worker/research.md), [data-model.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/085-arq-standalone-worker/data-model.md), [worker-contracts.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/085-arq-standalone-worker/contracts/worker-contracts.md)

**Format**: `[ID] [P?] [Story] Description`
- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn thành)
- **[Story]**: Ánh xạ tới User Story trong `spec.md` (`US1` = Standalone Worker & Docker, `US2` = Outbox & Direct Redis Jobs, `US3` = Leader Cron Jobs)

---

## Phase 1: Setup & Cấu hình Dependency

**Purpose**: Khởi tạo `worker/pyproject.toml` và bổ sung `arq` + cấu hình `pythonpath` cho `backend/pyproject.toml`.

- [X] T001 [P] Thêm `arq>=0.26.1` vào dependencies và `pythonpath = [".", "../worker"]` vào `[tool.pytest.ini_options]` trong `backend/pyproject.toml`, sau đó cài đặt vào `backend/.venv`
- [X] T002 [P] Khởi tạo `worker/pyproject.toml` (khai báo package `worker_app`, dependency `arq>=0.26.1` và local package `backend` tại `../backend`) cùng `worker/worker_app/__init__.py`

---

## Phase 2: Backend Producer Port (`JobQueuePort`)

**Purpose**: Cung cấp cổng đẩy Direct Redis Jobs từ `backend/` sang `worker/` qua `arq` mà không để `arq` lọt vào tầng `domain/` hay `application/`.

- [X] T003 [US2] Tạo `JobQueuePort(Protocol)` thuần domain (0 import `arq`) tại `backend/app/shared/domain/job_queue.py` và bổ sung `"app/shared/domain/job_queue.py"` vào `strict_enforced_paths` trong `backend/tach.toml`
- [X] T004 [US2] Triển khai `ArqJobQueueAdapter` (`arq.create_pool(RedisSettings(...))`, hỗ trợ `enqueue`, `defer_by`, `job_id`, và `aclose`) tại `backend/app/shared/infrastructure/arq_job_queue.py`
- [X] T005 [US2] Đăng ký `JobQueuePort` (`Scope.APP`, tự đóng pool khi shutdown) vào `InfrastructureProvider` trong `backend/app/shared/providers.py`

---

## Phase 3: Standalone `worker/` Package (`worker/worker_app/`) 🎯 MVP

**Goal**: Di chuyển toàn bộ nhân Worker từ `backend/app/worker/` sang `worker/worker_app/` và cấu hình 3 luồng chạy trên `arq` (`functions` Direct Redis Jobs, `OutboxRelayRunner` trong `on_startup`/`on_shutdown`, và 6 `arq.cron` Jobs kèm khóa Leader Redis).

**Independent Test**: Khởi động `WorkerSettings` (`on_startup`/`on_shutdown`), gọi trực tiếp Direct Redis Jobs + Outbox Relay + 6 Cron Jobs có Leader lock mà không cần FastAPI Web process.

- [X] T006 [P] [US1] Tạo `worker/worker_app/container.py` (`build_container()` nối `InfrastructureProvider` + toàn bộ 16 module providers) và di chuyển `OutboxHandlerRegistry` + `build_registry()` sang `worker/worker_app/registry.py`
- [X] T007 [P] [US2] Di chuyển `OutboxRelayRunner` sang `worker/worker_app/outbox_relay.py` và `replay_cli` sang `worker/worker_app/replay_cli.py` (cập nhật import sang `worker_app.*`, đảm bảo 0 `# noqa`/`hasattr`/`getattr`)
- [X] T008 [P] [US3] Di chuyển `WorkerCronCoordinator` sang `worker/worker_app/cron_runner.py` (hỗ trợ kiểm tra/giữ khóa Leader Redis cho các cron tasks)
- [X] T009 [P] [US2] Triển khai các Direct Redis Job functions (`sync_homework_job`, `rescan_all_homeworks_job`, `send_web_push_job`, `trigger_reminder_scan_job`, `replay_dead_letter_job`) giải quyết handler từ Dishka `AsyncContainer` trong `worker/worker_app/jobs.py`
- [X] T010 [P] [US3] Triển khai 6 `arq.cron` job functions bọc khóa đơn Leader Redis (`cron_meeting_attendance_end_of_day`, `cron_meeting_evaluation_overdue`, `cron_homework_overdue_scan`, `cron_duty_overdue_scan`, `cron_reminder_scan_and_send`, `cron_reminder_housekeeping`) trong `worker/worker_app/cron_jobs.py`
- [X] T011 [US1] Triển khai `WorkerSettings` (`redis_settings`, `functions`, `cron_jobs`, `on_startup` khởi chạy `AsyncContainer` + `OutboxRelayRunner` task + Leader lock, `on_shutdown` dừng gọn & đóng container) trong `worker/worker_app/settings.py`

---

## Phase 4: Docker Packaging & Dọn sạch `backend/app/worker/` cũ

**Purpose**: Tạo `worker/Dockerfile` riêng, khai báo service `worker` trong `docker-compose.yml`, xóa `backend/app/worker/` (theo Hiến pháp X) và cập nhật toàn bộ import trong bộ kiểm thử hiện có.

- [X] T012 [P] [US1] Tạo `worker/Dockerfile` (multi-stage `python:3.12-slim` + `ghcr.io/astral-sh/uv:0.5.11` + `libpq5`, Monorepo build context `.`, cài `backend` làm local package, `CMD ["arq", "worker_app.settings.WorkerSettings"]`)
- [X] T013 [P] [US1] Thêm service `worker` (`container_name: dut-ai-worker`, `build: { context: ., dockerfile: worker/Dockerfile }`, `depends_on: postgres & redis healthy`, healthcheck `arq --check worker_app.settings.WorkerSettings`) vào `docker-compose.yml`
- [X] T014 [US1] Xóa thư mục `backend/app/worker/` cũ và cập nhật trực tiếp toàn bộ import `from app.worker.*` sang `from worker_app.*` trong `backend/tests/integration/phase2/`, `phase3/`, `phase4/`, `phase5/`, `phase6/`, `phase7/` (và cập nhật `backend/tach.toml` nếu cần)

---

## Phase 5: Kiểm thử Tích hợp `arq` Worker, Docker Build & Nghiệm thu

**Purpose**: Xác minh toàn bộ 3 luồng của `worker/` (`arq` Direct Jobs, Outbox Relay, Leader Crons), build Docker image `worker/Dockerfile` thành công, và giữ nguyên 100% xanh cho 159 tests Pha 1–7.

- [X] T015 [P] [US2] Viết bộ kiểm thử tích hợp cho `arq` worker tại `backend/tests/integration/worker/test_arq_worker_lifecycle_and_jobs.py` kiểm chứng: `on_startup`/`on_shutdown` khởi chạy & dừng `OutboxRelayRunner`, `JobQueuePort` (`ArqJobQueueAdapter`) enqueue job, thực thi Direct Redis Jobs (`trigger_reminder_scan_job`, `replay_dead_letter_job`), và 6 `arq.cron` jobs chỉ chạy trên 1 Leader Worker
- [X] T016 [US1] Kiểm định build Docker image: chạy `docker build -f worker/Dockerfile -t dut-ai-worker:local .` thành công
- [X] T017 Chạy toàn bộ cổng kiểm định cuối theo `quickstart.md`: `ruff check`, `ty check`, `0` `# noqa`/`hasattr`/`getattr`/`type: ignore`, và `POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/architecture/ tests/unit/architecture/ tests/integration/phase2/ tests/integration/phase3/ tests/integration/phase4/ tests/integration/phase5/ tests/integration/phase6/ tests/integration/phase7/ tests/integration/worker/ -v` (`0 failed, 0 skipped`)

---

## Dependencies & Execution Order

1. **Phase 1 (`T001`–`T002`)** $\rightarrow$ Chuẩn bị `arq` và `worker/pyproject.toml`.
2. **Phase 2 (`T003`–`T005`)** và **Phase 3 (`T006`–`T011`)** $\rightarrow$ Có thể chạy song song sau Phase 1.
3. **Phase 4 (`T012`–`T014`)** $\rightarrow$ Tạo `worker/Dockerfile`, cập nhật `docker-compose.yml`, xóa `backend/app/worker/` và đổi import tests.
4. **Phase 5 (`T015`–`T017`)** $\rightarrow$ Kiểm thử `arq` worker, build Docker image và chạy toàn bộ bộ hồi quy.
