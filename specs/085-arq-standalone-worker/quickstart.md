# Hướng dẫn Kiểm định Nhanh (Quickstart): Standalone `arq` Worker (`worker/`)

**Feature**: `085-arq-standalone-worker` | **Date**: 2026-12-19

## 1. Kiểm tra Tĩnh & Hiến pháp v2.0.0
```bash
cd backend
.venv/bin/ruff check app/ ../worker/worker_app tests/integration/
.venv/bin/ty check app/shared/domain/job_queue.py app/shared/infrastructure/arq_job_queue.py app/shared/providers.py ../worker/worker_app
grep -rnE "(# noqa|hasattr\(|getattr\(|type: ignore|class Config:)" ../worker/worker_app app/shared/domain/job_queue.py app/shared/infrastructure/arq_job_queue.py --exclude-dir=__pycache__ || echo "CLEAN"
```

## 2. Kiểm định Tích hợp (Arq Worker + Outbox + Cron Leader + Hồi quy Pha 1–7)
```bash
cd backend
POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest \
  tests/architecture/ \
  tests/unit/architecture/ \
  tests/integration/phase2/ \
  tests/integration/phase3/ \
  tests/integration/phase4/ \
  tests/integration/phase5/ \
  tests/integration/phase6/ \
  tests/integration/phase7/ \
  tests/integration/worker/ -v
```

## 3. Kiểm định Build `worker/Dockerfile`
```bash
docker build -f worker/Dockerfile -t dut-ai-worker:local .
```
