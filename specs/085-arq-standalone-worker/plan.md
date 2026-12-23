# Kế hoạch Triển khai: Tách Dedicated Worker dùng `arq` (`worker/`) kèm `Dockerfile` riêng

**Branch**: `085-arq-standalone-worker` | **Date**: 2026-12-19 | **Spec**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/085-arq-standalone-worker/spec.md)

**Input**: Feature specification from `/specs/085-arq-standalone-worker/spec.md`

## Summary

Tách tiến trình Worker ra khỏi `backend/app/worker/` thành thư mục độc lập `worker/` (package `worker_app/`) nằm cùng cấp với `backend/` và `frontend/`, vận hành trên framework **`arq`** (Redis) kèm `worker/Dockerfile` riêng (Monorepo build context `.`, cài `backend` làm local package) và service `worker` trong `docker-compose.yml`. Hệ thống vận hành 3 luồng rõ ràng: (1) Direct Redis Jobs đẩy từ `backend/` qua `JobQueuePort`, (2) `OutboxRelayRunner` chạy song song trong `on_startup`/`on_shutdown` giữ PostgreSQL `outbox_events` là nguồn chân lý duy nhất, và (3) 6 Cron Jobs qua `arq.cron` kết hợp khóa Leader Redis.

## Technical Context

**Language/Version**: Python 3.12+  
**Primary Dependencies**: `arq>=0.26.1`, `redis>=5.0.0`, `dishka>=1.9.1`, `sqlalchemy>=2.0` (`psycopg` v3 async), `uv` (Docker multi-stage build)  
**Storage**: PostgreSQL (`outbox_events` + 16 business modules) + Redis (`arq` queue + Leader lock)  
**Testing**: `pytest`, `pytest-asyncio`, PostgreSQL thật (`127.0.0.1:5444`), `ruff`, `ty`, `docker build -f worker/Dockerfile .`  
**Target Platform**: Linux container (`python:3.12-slim` + `libpq5`)  
**Project Type**: Standalone Worker service trong Monorepo (`backend/`, `worker/`, `frontend/`)  
**Performance Goals**: Scale ngang N replicas cho Direct Redis Jobs & Outbox (`FOR UPDATE SKIP LOCKED`), chỉ 1 Leader chạy Cron Jobs.  
**Constraints**: Tuân thủ tuyệt đối Hiến pháp v2.0.0 (`0` `# noqa`, `0` `hasattr`/`getattr`, `0` `# type: ignore`, `0` `class Config:`, 100% UTC `DTZ`, không tồn tại 2 worker song song).  
**Scale/Scope**: Thư mục mới `worker/` (`pyproject.toml`, `Dockerfile`, `worker_app/*`), `JobQueuePort` + `ArqJobQueueAdapter` trong `backend/app/shared/`, cập nhật `docker-compose.yml`, xóa `backend/app/worker/`, cập nhật imports trong `backend/tests/integration/phase2..7/`, và thêm bộ test `backend/tests/integration/worker/`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I & II (Modular Monolith & Dishka)**: Đạt — `JobQueuePort` thuần domain ở `app/shared/domain/job_queue.py` (0 import `arq`); `worker_app` chỉ dùng Dishka providers & handlers công khai.
- **IV (100% Native Async, Outbox & Single-Leader Cron)**: Đạt — `arq` thuần async, `OutboxRelayRunner` chạy trong `on_startup`, 6 cron jobs chạy qua `arq.cron` có khóa Leader Redis.
- **X (Zero Redundant Backward Compatibility)**: Đạt — Xóa sạch `backend/app/worker/` cũ và cập nhật trực tiếp toàn bộ test call sites sang `worker_app`.
- **XIII, XIV, XX (Type Safety, Zero `# noqa`)**: Đạt — Tuyệt đối 0 `# noqa`, 0 `hasattr`/`getattr`, 0 `# type: ignore`.

*Post-Design Re-check*: Đạt 100% Hiến pháp v2.0.0.

## Project Structure

### Documentation (this feature)

```text
specs/085-arq-standalone-worker/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── worker-contracts.md
└── tasks.md             # Sinh bởi /speckit-tasks
```

### Source Code (repository root)

```text
docker-compose.yml                           # Thêm service worker (context: ., dockerfile: worker/Dockerfile)

backend/
├── pyproject.toml                           # Thêm arq>=0.26.1 & pythonpath = [".", "../worker"] cho pytest
├── app/
│   ├── shared/
│   │   ├── domain/job_queue.py              # JobQueuePort (Protocol thuần, 0 import arq)
│   │   ├── infrastructure/arq_job_queue.py  # ArqJobQueueAdapter (create_pool + enqueue_job)
│   │   └── providers.py                     # Đăng ký JobQueuePort (Scope.APP)
│   └── worker/                              # XÓA SẠCH sau khi di chuyển sang worker/worker_app/
└── tests/
    └── integration/
        ├── phase2..7/                       # Cập nhật import từ app.worker.* -> worker_app.*
        └── worker/                          # Bộ test mới cho arq WorkerSettings, Direct Redis Jobs, Crons, Replay CLI

worker/                                      # Thư mục mới cùng cấp với backend/ & frontend/
├── Dockerfile                               # Multi-stage python:3.12-slim + uv (context: .)
├── pyproject.toml                           # Dependencies (arq + local package backend)
└── worker_app/
    ├── __init__.py
    ├── container.py                         # build_container() (InfrastructureProvider + 16 module providers)
    ├── registry.py                          # OutboxHandlerRegistry + build_registry()
    ├── outbox_relay.py                      # OutboxRelayRunner (FOR UPDATE SKIP LOCKED + backoff + DLQ)
    ├── cron_runner.py                       # WorkerCronCoordinator (Redis Leader election)
    ├── jobs.py                              # Direct Redis Job functions (sync_homework, rescan, web_push, reminder, replay)
    ├── cron_jobs.py                         # 6 arq.cron job functions bọc Leader lock
    ├── settings.py                          # WorkerSettings (on_startup, on_shutdown, functions, cron_jobs, redis_settings)
    └── replay_cli.py                        # CLI replay sự kiện DEAD_LETTER
```

**Structure Decision**: Tách hoàn toàn runtime Worker sang thư mục `worker/` (package `worker_app/`) ngang hàng với `backend/`, dùng Monorepo Docker context `.` trong `worker/Dockerfile` để chia sẻ 100% code nghiệp vụ từ `backend/` mà không trùng lặp, và xóa bỏ `backend/app/worker/` cũ.

## Complexity Tracking

Không có vi phạm Hiến pháp nào cần giải trình.
