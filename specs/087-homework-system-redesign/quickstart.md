# Quickstart Validation Guide: Homework System Redesign

**Feature**: `087-homework-system-redesign` | **Date**: 2026-12-20

## 1. Prerequisites
- PostgreSQL & Redis running (`docker compose up -d db redis`).
- Backend virtualenv ready at `backend/.venv`.
- Frontend dependencies installed in `frontend/node_modules`.
- `QUIZ_API_URL` and `QUIZ_WEBHOOK_SECRET` configured in `.env`.

## 2. Database Migration Validation
```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/alembic current  # Expect: 055_hw_redesign_deadlines_mode (head)
```
Verify:
- `homeworks.deadline` is `NOT NULL` and backfilled for existing rows.
- `homeworks.selection_mode` defaults to `'ALL'` for legacy rows and `'SELECTED'` for new selective assignments.
- `homework_submissions.is_passed` has `server_default = false`.

## 3. Automated Verification Suite
```bash
# Backend static, architecture & unit tests
cd backend
.venv/bin/ruff check app/homework tests/unit/homework
.venv/bin/ty check app/homework
.venv/bin/pytest -q tests/architecture tests/unit/homework

# Backend real-DB integration tests (dual deadlines, is_passed policy, RBAC, report N+1)
.venv/bin/pytest -q tests/integration/homework

# OpenAPI contract sync & Frontend build/lint
cd ../frontend
npm run generate:api
npm run lint
npx tsc -b && npm run build
```

## 4. End-to-End Validation Scenarios
1. **Selective Lesson Creation (FR-001, FR-002, FR-003):**
   - Admin opens Create Homework modal → searches Quiz Lesson → checks 3 out of 5 coding exercises + Game → sets common deadline → saves.
   - Verify `homework_exercises` contains only 3 active exercises, `homeworks.deadline` equals common deadline, and `homework_assignees.deadline` equals common deadline.
   - Verify attempting to create with `requires_coding=True` and empty selection fails fast with HTTP 422/400.
2. **Manage-Computed `is_passed` (FR-004, FR-005, FR-006):**
   - Send webhook Coding payloads without `is_passed`: `(PENDING, None)` → `is_passed=False`; `(GRADED, 6.9)` → `is_passed=False`; `(GRADED, 7.0)` → `is_passed=True`.
   - Send webhook Game payloads without `is_passed`: `(is_completed=True, answered=10/10, is_game_over=True)` → `is_passed=False`; `(is_completed=True, answered=10/10, is_game_over=False, remaining_lives=1)` → `is_passed=True`.
3. **3-Layer Sync & Safe Catalog Update (FR-007, FR-008):**
   - Run Worker pre-overdue reconciliation before `CheckOverdueHomeworkCommandHandler` and verify missed webhook submissions are pulled before violation evaluation.
   - Simulate Quiz removing 1 exercise → verify soft-delete (`is_active=False`) while preserving historical submissions and keeping `requires_coding`/`requires_game` untouched.
4. **Admin Matrix, Dual Deadlines & RBAC (FR-009, FR-010, FR-011):**
   - Extend deadline for 1 student via permission request → open Admin Tracking matrix → verify student shows **Đã gia hạn** tag and modal timeline evaluates on-time/late against the student's personal deadline.
   - Verify Report tab labels users with `assigned_count == 0` as **Chưa được giao bài**.
   - Call admin endpoints with a non-manager (`HomeworkPermission.READ` only) JWT → verify HTTP `403 Forbidden`.
