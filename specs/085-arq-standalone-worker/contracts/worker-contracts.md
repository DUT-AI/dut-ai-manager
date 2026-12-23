# Hợp đồng Giao diện & Cấu hình (Phase 1): Standalone `arq` Worker (`worker/`)

**Feature**: `085-arq-standalone-worker` | **Date**: 2026-12-19

---

## 1. Backend Producer Port (`backend/app/shared/domain/job_queue.py`)

```python
class JobQueuePort(Protocol):
    async def enqueue(
        self,
        job_name: str,
        *args: object,
        defer_by: timedelta | None = None,
        job_id: str | None = None,
        **kwargs: object,
    ) -> str | None: ...
```
- Implementation: `ArqJobQueueAdapter` (`backend/app/shared/infrastructure/arq_job_queue.py`), đăng ký trong `InfrastructureProvider` (`Scope.APP`).

---

## 2. `arq` Worker Settings (`worker/worker_app/settings.py`)

- **Command khởi chạy**: `arq worker_app.settings.WorkerSettings`
- **Healthcheck**: `arq --check worker_app.settings.WorkerSettings`
- **Lifecycle Hooks**:
  - `on_startup`: Build Dishka `AsyncContainer`, khởi chạy `OutboxRelayRunner` background task, khởi tạo Redis Leader lock coordinator.
  - `on_shutdown`: Dừng `OutboxRelayRunner`, nhả khóa Leader, đóng Dishka `AsyncContainer`.
- **Direct Redis Job Functions (`functions`)**:
  - `sync_homework_job(ctx, homework_id: int)`
  - `rescan_all_homeworks_job(ctx)`
  - `send_web_push_job(ctx, user_id: int, title: str, content: str, url: str | None = None)`
  - `trigger_reminder_scan_job(ctx)`
  - `replay_dead_letter_job(ctx, event_id: str)`
- **Scheduled Cron Jobs (`cron_jobs` via `arq.cron`)**:
  - `cron_meeting_attendance_end_of_day`
  - `cron_meeting_evaluation_overdue`
  - `cron_homework_overdue_scan`
  - `cron_duty_overdue_scan`
  - `cron_reminder_scan_and_send`
  - `cron_reminder_housekeeping`

---

## 3. CLI Replay Dead-Letter (`worker/worker_app/replay_cli.py`)
- Chạy bên trong container hoặc local: `python -m worker_app.replay_cli <event_id>` (hoặc `--all-dead-letter`).

---

## 4. Docker Service Contract (`docker-compose.yml`)
- Service name: `worker` (`container_name: dut-ai-worker`)
- Build: `context: .`, `dockerfile: worker/Dockerfile`
- Dependencies: `postgres` (healthy), `redis` (healthy)
- Healthcheck: `arq --check worker_app.settings.WorkerSettings`
