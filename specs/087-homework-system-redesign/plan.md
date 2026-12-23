# Implementation Plan: Homework System Redesign (Quiz ↔ Manage)

**Branch**: `087-homework-system-redesign` | **Date**: 2026-12-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/087-homework-system-redesign/spec.md`

## Summary

Thiết kế lại toàn diện hệ thống quản lý, nộp và theo dõi bài tập giữa **Quiz** và **Manage** theo mô hình trách nhiệm rõ ràng: **Quiz** là SSOT nội dung học thuật và dữ liệu chấm thô (không gửi `is_passed`), còn **Manage** là SSOT giao bài (tìm kiếm Lesson & chỉ định tập con bài tập Coding), quản lý 2 tầng deadline (**hạn nộp chung** `homeworks.deadline` & **hạn nộp cá nhân** `homework_assignees.deadline`), tự tính `is_passed` fail-closed tại Domain Policy (`Coding: chấm xong & score >= 7.0`, `Game: hết câu & không thua mạng`), vận hành đồng bộ 3 lớp (Webhook realtime + Worker đối soát trước quét quá hạn + Đồng bộ thủ công luôn mở), hiển thị Admin Tracking dạng **1 bảng ma trận học viên tổng hợp**, tối ưu Báo cáo không N+1 (tách nhóm *Chưa được giao bài*), và khóa chặt RBAC trên toàn bộ router `app/homework/controller.py`.

## Technical Context

**Language/Version**: Python 3.12 (Backend & Worker), TypeScript 5.x + React 19 (Frontend)

**Primary Dependencies**: FastAPI, Dishka DI, SQLAlchemy 2.0 Async (`psycopg` v3), Pydantic V2, Alembic, `httpx.AsyncClient`, ARQ Worker; Ant Design 5, TanStack Query, `openapi-typescript`, Tailwind CSS

**Storage**: PostgreSQL (schema head `054_rbac_role_flags` → migration mới `055_hw_redesign_deadlines_mode`), Redis (ARQ Worker & Leader Cron Lock)

**Testing**: `pytest` (`tests/architecture`, `tests/unit/homework`, `tests/integration/homework`), `ruff`, `ty`; Frontend `eslint`, `tsc -b`, `vite build`

**Target Platform**: Linux Docker containers (`backend`, `worker`, `frontend`)

**Project Type**: Web application (Modular Monolith Backend + Standalone ARQ Worker + React SPA Frontend)

**Performance Goals**: Báo cáo chưa nộp (`GET /api/v1/homeworks/report/unsubmitted`) chạy $\le 5$ SQL queries cố định (loại bỏ hoàn toàn N+1); Admin Tracking matrix tải `< 300ms` p95 cho 200 học viên

**Constraints**: Tuân thủ 20 Core Principles của Constitution v2.0.1 (10-tier `tach.toml` DAG, 100% UTC storage, zero `# noqa` / `# type: ignore`, zero raw dict columns, OpenAPI SSOT type generation, Alembic revision ID $\le 32$ ký tự)

**Scale/Scope**: Module `backend/app/homework`, cron job trên `worker/`, và feature `frontend/src/features/homework` (~200–500 thành viên CLB, ~50–200 bài tập)

## Constitution Check

*GATE: Checked pre-Phase 0 and re-verified post-Phase 1 design.*

| Principle | Status | Verification Notes |
|---|---|---|
| I. 10-Tier DAG & Layer Purity | PASS | Toàn bộ thay đổi nằm trong `app.homework` (Tier 4), chỉ gọi `app.user.contracts` (Tier 1) và `QuizApiClient` qua `infrastructure/`. Domain rules thuần túy không import SQLAlchemy/FastAPI. |
| II. Dishka DI & Explicit `AuthPrincipal` | PASS | Mọi endpoint quản trị/cross-user kiểm tra `HomeworkPermission.MANAGE` hoặc `current_user.user_id == user_id` qua `AuthPrincipal`. |
| III. Enterprise UTC Storage | PASS | Cả `homeworks.deadline` và `homework_assignees.deadline` lưu `TIMESTAMPTZ` UTC; `CheckOverdueHomework` quy đổi sang `Asia/Ho_Chi_Minh`. |
| IV. Native Async, `AsyncUnitOfWork` & Worker Cron | PASS | `QuizApiClient` dùng `httpx.AsyncClient`; cron đối soát chạy trên Leader Worker. |
| V. `DomainError` & Frozen DTOs | PASS | Fail-fast tạo bài rỗng raise `ValidationDomainError`; toàn bộ DTO mới dùng `ConfigDict(frozen=True)`. |
| VI. Idempotency & Append-Only | PASS | Webhook & Sync upsert idempotent theo `external_submission_id`, tính lại `is_passed` khi chuyển `PENDING -> GRADED`. |
| VII. Pragmatic CQRS | PASS | Tách riêng từng Command/Query handler; báo cáo dùng batch SQL queries, không N+1. |
| VIII. Frontend Component Modularity | PASS | Tách `HomeworkStudentMatrixTable` và `QuizLessonSelector` thành subcomponents riêng trong `features/homework/components/`. |
| X. Zero Redundant Aliases | PASS | Xóa route alias lỗi `GET /users/{user_id}/submissions` và endpoint mở `POST /{homework_id}/submissions`. |
| XIII & XVII. Typed Storage (No Raw Dicts) | PASS | Mở rộng `CodingSubmissionDetails` và `GameSubmissionDetails` với field cụ thể (`grading_status`, `is_completed`, `answered_count`, `is_game_over`, `remaining_lives`). |
| XIV & XIX. No Fake Optionals / SSOT Zero Fallback | PASS | Bỏ hoàn toàn `is_passed: bool = True` và bỏ nhánh fallback `1/1` trong `evaluate_coding_part`. |
| XVI. OpenAPI SSOT Type Sync | PASS | Chạy `npm run generate:api` sau khi cập nhật Backend DTOs, không viết tay type trùng lặp. |
| XX. Zero `# noqa` / `# type: ignore` | PASS | Tuân thủ nghiêm ngặt trên toàn bộ file mới và sửa đổi. |

## Project Structure

### Documentation (this feature)

```text
specs/087-homework-system-redesign/
├── spec.md                       # Feature specification (clarified 5/5)
├── plan.md                       # This file (/speckit-plan output)
├── research.md                   # Phase 0 architectural decisions
├── data-model.md                 # Phase 1 schema, dual deadlines & domain rules
├── quickstart.md                 # Phase 1 end-to-end validation guide
├── contracts/
│   ├── quiz-integration.md       # Quiz Pull + Webhook contracts (zero is_passed)
│   └── manage-api.md             # Manage REST API & RBAC matrix
└── tasks.md                      # Phase 2 output (/speckit-tasks - NOT created yet)
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 055_hw_redesign_deadlines_mode.py          # Add homeworks.deadline, selection_mode; is_passed default false
├── app/homework/
│   ├── domain/
│   │   ├── evaluation_rules.py                    # Add evaluate_coding/game_submission_passed; remove 1/1 fallback
│   │   ├── homework.py                            # Add deadline, selection_mode
│   │   ├── submission.py                          # Default is_passed=False
│   │   └── value_objects.py                       # Extend CodingSubmissionDetails & GameSubmissionDetails
│   ├── application/
│   │   ├── dtos/
│   │   │   ├── homework_dtos.py                   # selected_exercise_ids, selection_mode, QuizLessonDto
│   │   │   ├── submission_dtos.py                 # Remove is_passed from WebhookIn; enrich StudentHomeworkDetailDTO
│   │   │   └── report_dtos.py                     # Add assigned_count
│   │   ├── commands/
│   │   │   ├── create_homework.py                 # Fail-fast selective exercises + common deadline
│   │   │   ├── update_homework.py                 # Preserve extended deadlines unless force_override
│   │   │   ├── record_submission.py               # Compute is_passed via SSOT policy
│   │   │   ├── sync_homework.py                   # Safe catalog sync (no requires_* overwrite) + SSOT is_passed
│   │   │   └── check_overdue_homework.py          # Pre-overdue reconciliation sync before violation scan
│   │   └── queries/
│   │       ├── search_quiz_lessons.py             # New proxy query for Lesson picker & catalog
│   │       ├── get_homework_submission_status.py  # Enrich matrix fields + dual deadlines
│   │       └── get_unsubmitted_homework_report.py # Batch SQL (no N+1) + assigned_count
│   ├── infrastructure/
│   │   ├── model.py                               # HomeworkModel.deadline, selection_mode; is_passed default false
│   │   ├── quiz_api.py                            # Add search_lessons()
│   │   └── homework_assignee_repository.py        # Batch get_all_assignees_grouped + selective deadline update
│   ├── providers.py                               # Wire new handlers
│   └── controller.py                              # Proxy routes, RBAC hardening, remove unsafe/broken routes
└── tests/
    ├── unit/homework/                             # Policy, fail-fast, safe sync, dual deadline tests
    └── integration/homework/                      # Real-DB migration, RBAC 403, report query count tests

worker/
└── tasks/homework_reconcile.py                    # Periodic active homework reconciliation cron

frontend/src/features/homework/
├── components/
│   ├── QuizLessonSelector.tsx                     # Search Lesson + checkbox subset coding exercises
│   ├── HomeworkFormModal.tsx                      # Integrate QuizLessonSelector + common deadline
│   ├── HomeworkStudentMatrixTable.tsx             # Unified 1-table Admin Tracking matrix
│   ├── SubmissionHistoryModal.tsx                 # Use personal student deadline + accurate Coding tag
│   ├── UnifiedSubmissionTimeline.tsx              # Fix Game failed banner & first_passed_at timeliness
│   ├── HomeworkCard.tsx                           # Keep Sync button available even when completed
│   └── HomeworkReportTab.tsx                      # Separate "Chưa được giao bài" from "Hoàn thành tất cả"
├── pages/
│   ├── HomeworkDetailPage.tsx                     # Switch to HomeworkStudentMatrixTable
│   └── MyHomeworkDetailPage.tsx                   # Keep Sync button available
├── utils/
│   └── submissionUtils.ts                         # Remove isPassed fallback `true`
└── services/ & hooks/                             # Add quiz lesson search & catalog queries
```

**Structure Decision**: Bám sát cấu trúc Web Application Modular Monolith (`backend/` + `worker/` + `frontend/`), không tạo module mới để giữ nguyên 16/16 modules trong `backend/tach.toml`.

## Complexity Tracking

Không có vi phạm Constitution nào cần ngoại lệ. Toàn bộ thiết kế tuân thủ 100% 20 Core Principles.
