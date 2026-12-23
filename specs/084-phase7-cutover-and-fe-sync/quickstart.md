# Hướng dẫn Kiểm định Cutover Gate (Quickstart): PHA 7

**Feature**: `084-phase7-cutover-and-fe-sync` | **Date**: 2026-12-19

## 1. Kiểm định Tĩnh & Hiến pháp v1.15.0 trên Toàn bộ Backend
```bash
cd backend
.venv/bin/ruff check app/ tests/integration/phase7
.venv/bin/ty check app/core app/shared/infrastructure/unit_of_work.py app/shared/providers.py app/user app/rbac app/team app/auth app/meeting app/homework app/duty app/permission_request app/violation app/bonus_point app/zalo app/billing app/expense app/reminder app/report app/chatbot app/worker
grep -rnE "(# noqa|hasattr\(|getattr\(|type: ignore|class Config:)" app/ --exclude-dir=__pycache__ || echo "ALL_APP_CLEAN"
```

## 2. Chạy Toàn bộ Bộ Kiểm thử Pha 1–7 (gồm Concurrency, Resilience & E2E Smoke)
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
  tests/integration/phase7/ -v
```

## 3. Đồng bộ OpenAPI & Kiểm định Production Build trên Web Frontend
```bash
# Xuất openapi.json từ FastAPI Gateway mới (hoặc chạy uvicorn trên cổng 8001)
cd frontend
npm run generate:api
npx tsc -b && npm run build
```
