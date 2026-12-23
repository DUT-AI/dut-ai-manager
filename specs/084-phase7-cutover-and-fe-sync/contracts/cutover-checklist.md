# Tiêu chí Nghiệm thu Cổng Cutover (Phase 1): PHA 7

**Feature**: `084-phase7-cutover-and-fe-sync` | **Date**: 2026-12-19

## Cổng 1 — Backend Static, Architecture & Constitution v1.15.0
- [X] `pytest tests/architecture/ tests/unit/architecture/ -v` $\rightarrow$ 100% PASSED (16/16 modules enforced)
- [X] `ruff check app/ tests/` $\rightarrow$ `All checks passed!`
- [X] `ty check app/core app/shared/infrastructure/unit_of_work.py app/shared/providers.py app/user app/rbac app/team app/auth app/meeting app/homework app/duty app/permission_request app/violation app/bonus_point app/zalo app/billing app/expense app/reminder app/report app/chatbot app/worker` $\rightarrow$ `All checks passed!`
- [X] `grep -rnE "(# noqa|hasattr\(|getattr\(|type: ignore|class Config:)" backend/app --exclude-dir=__pycache__` $\rightarrow$ **0 kết quả** (hoặc chỉ giữ nguyên trường hợp hạ tầng bất khả kháng nếu được chứng minh; mục tiêu là **0**)

## Cổng 2 — Concurrency, Resilience & Full Regression Suite
- [X] `POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/integration/phase7/ -v` $\rightarrow$ 100% PASSED (`0 skipped`):
  - 25 concurrent `JOIN_MEETING` tranh 1 ghế cuối $\rightarrow$ đúng 1 thắng, 24 `CapacityExceededError`, ghế = 0.
  - 20 concurrent `CHANGE_MEETING` tranh 1 ghế cuối $\rightarrow$ đúng 1 chuyển, 19 giữ nguyên ghế cũ.
  - Outbox Discord outage recovery $\rightarrow$ retry backoff + gửi bù 100%, 0 trùng lặp.
  - Redis Leader failover $\rightarrow$ standby worker tiếp quản cron sạch.
  - E2E Smoke Test đầu-cuối qua Gateway HTTP + Worker + PostgreSQL.
- [X] Toàn bộ bộ kiểm thử `phase2` + `phase3` + `phase4` + `phase5` + `phase6` + `phase7` đạt `0 failed, 0 skipped`.

## Cổng 3 — OpenAPI & Web Frontend Build
- [X] Sinh mới `frontend/src/types/api.generated.d.ts` từ `openapi.json` của Backend 16/16 modules.
- [X] Cập nhật toàn bộ Frontend services/hooks/UI theo REST API v2.
- [X] `cd frontend && npx tsc -b && npm run build` $\rightarrow$ **0 lỗi TypeScript, build thành công**.
