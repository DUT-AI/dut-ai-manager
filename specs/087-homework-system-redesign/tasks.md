# Tasks: Homework System Redesign (Quiz ↔ Manage)

**Input**: Design documents from `/specs/087-homework-system-redesign/`
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/quiz-integration.md`, `contracts/manage-api.md`, `quickstart.md`

**Tests**: Unit and real-DB integration tests are included per `plan.md` and `quickstart.md` to verify fail-closed `is_passed` evaluation, dual deadlines, safe sync, RBAC `403`, and report SQL query counts.

**Organization**: Tasks are grouped by user story (US1–US4) to enable independent implementation, testing, and incremental delivery.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (`[US1]`, `[US2]`, `[US3]`, `[US4]`)
- Exact repository file paths are included in every task description.

## Path Conventions

- **Backend**: `backend/app/homework/`, `backend/alembic/versions/`, `backend/tests/`
- **Worker**: `worker/worker_app/`
- **Frontend**: `frontend/src/features/homework/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify baseline environment, schema head, and test harness before modifying database or domain logic.

- [X] T001 Verify Alembic head is `054_rbac_role_flags` and baseline architecture tests pass via `backend/.venv/bin/alembic heads` and `backend/.venv/bin/pytest -q tests/architecture` in `backend/`
- [X] T002 [P] Audit existing homework unit and integration test suites in `backend/tests/unit/homework/` and `backend/tests/integration/homework/` to identify fixtures affected by removing `is_passed` default `True`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core database schema, domain entities, typed value objects, SSOT `is_passed` evaluation policies, and RBAC route hardening that MUST be complete before ANY user story can be implemented.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 Create Alembic migration `backend/alembic/versions/055_hw_redesign_deadlines_mode.py` (`revision = "055_hw_redesign_deadlines_mode"`, `down_revision = "054_rbac_role_flags"`) adding `homeworks.deadline` (`TIMESTAMPTZ NOT NULL`, backfilled from `MIN(homework_assignees.deadline)` or `created_at`), `homeworks.selection_mode` (`String(20) NOT NULL`, `'ALL'` for legacy rows, `'SELECTED'` app default), and altering `homework_submissions.is_passed` to `server_default="false"`
- [X] T004 [P] Update SQLAlchemy ORM models in `backend/app/homework/infrastructure/model.py` to add `HomeworkModel.deadline` (`TIMESTAMPTZ NOT NULL`), `HomeworkModel.selection_mode` (`String(20) NOT NULL`, default `'SELECTED'`), and set `HomeworkSubmissionModel.is_passed` to `default=False, server_default="false"`
- [X] T005 [P] Extend frozen Pydantic V2 value objects (`ConfigDict(frozen=True)`) in `backend/app/homework/domain/value_objects.py`: add `grading_status: str | None = None`, `status: str | None = None`, `score_details: str | None = None`, `source: str = "webhook"` to `CodingSubmissionDetails`, and add `is_completed: bool = False`, `answered_count: int = 0`, `total_questions: int = 0`, `correct_count: int = 0`, `is_game_over: bool = False`, `remaining_lives: int | None = None`, `source: str = "webhook"` to `GameSubmissionDetails`
- [X] T006 [P] Update domain entities in `backend/app/homework/domain/homework.py` (add `deadline: datetime`, `selection_mode: str = "SELECTED"`, and invariant disallowing `requires_coding=False` and `requires_game=False`) and `backend/app/homework/domain/submission.py` (change `is_passed: bool = False`)
- [X] T007 Implement SSOT fail-closed evaluation policies in `backend/app/homework/domain/evaluation_rules.py`: add `evaluate_coding_submission_passed` (`grading_status.upper() in {"GRADED", "COMPLETED", "EVALUATED", "PASSED", "ACCEPTED"}` AND `score is not None and score >= 7.0`), add `evaluate_game_submission_passed` (`is_completed is True` AND `total_questions > 0` AND `answered_count >= total_questions` AND `is_game_over is False` AND `(remaining_lives is None or remaining_lives > 0)`), and remove the `1/1` fallback branch in `evaluate_coding_part` when `active_exercises` is empty
- [X] T008 Update repository mappers in `backend/app/homework/infrastructure/homework_repository.py` and `backend/app/homework/infrastructure/homework_submission_repository.py` to persist and hydrate `homeworks.deadline`, `homeworks.selection_mode`, and `is_passed=False` default
- [X] T009 Harden RBAC and remove legacy/unsafe routes in `backend/app/homework/controller.py`: delete `POST /api/v1/homeworks/{homework_id}/submissions` and broken alias `GET /api/v1/homeworks/users/{user_id}/submissions`, and enforce `HomeworkPermission.MANAGE` (or `current_user.user_id == user_id` / assignee ownership) across all admin and cross-user routes per `contracts/manage-api.md`

**Checkpoint**: Foundation ready — database schema, domain SSOT policies, and RBAC boundaries are locked. User story implementation can now begin.

---

## Phase 3: User Story 1 - Tạo & Sửa bài tập từ Lesson trên Quiz với bài con chỉ định và 2 mức Deadline (Priority: P1) 🎯 MVP

### Tests for User Story 1

- [X] T010 [P] [US1] Write unit tests for selective exercise creation, fail-fast `ValidationDomainError` when `requires_coding=True` with empty selection/Quiz error, and dual-deadline preservation on update in `backend/tests/unit/homework/test_create_update_homework.py`
- [ ] T011 [P] [US1] Write real-DB integration tests verifying `homeworks.deadline`, `selection_mode`, 3/5 `homework_exercises`, and extended `homework_assignees.deadline` preservation in `backend/tests/integration/homework/test_homework_dual_deadlines.py` *(requires remote Postgres network access)*

### Implementation for User Story 1

- [X] T012 [P] [US1] Add `search_lessons(search, page, page_size)` and lesson catalog fetch methods using `httpx.AsyncClient` to `backend/app/homework/infrastructure/quiz_api.py` per `contracts/quiz-integration.md`
- [X] T013 [P] [US1] Update frozen DTOs in `backend/app/homework/application/dtos/homework_dtos.py` to add `QuizLessonDto`, `QuizLessonListResponse`, `QuizLessonCatalogDto`, and extend `HomeworkCreate` / `HomeworkUpdate` / `HomeworkResponse` with `deadline`, `selection_mode`, `selected_exercise_ids`, and `force_override_deadlines: bool = False`
- [X] T014 [US1] Implement `SearchQuizLessonsQueryHandler` and `GetQuizLessonCatalogQueryHandler` in `backend/app/homework/application/queries/search_quiz_lessons.py` and register them in `backend/app/homework/providers.py`
- [X] T015 [US1] Update `CreateHomeworkCommandHandler` in `backend/app/homework/application/commands/create_homework.py` to validate fail-fast against Quiz catalog when `requires_coding=True`, persist only `selected_exercise_ids` (or all if `selection_mode="ALL"`), store `homeworks.deadline`, and initialize `homework_assignees.deadline = homeworks.deadline`
- [X] T016 [US1] Update `UpdateHomeworkCommandHandler` in `backend/app/homework/application/commands/update_homework.py` and selective deadline update helper in `backend/app/homework/infrastructure/homework_assignee_repository.py` to soft-delete deselected exercises (`is_active=False`) and preserve extended personal deadlines (`assignee.deadline > old_homework.deadline`) unless `force_override_deadlines=True`
- [X] T017 [US1] Expose `GET /api/v1/homeworks/quiz/lessons` and `GET /api/v1/homeworks/quiz/lessons/{slug}/catalog` guarded by `HomeworkPermission.CREATE` or `UPDATE` in `backend/app/homework/controller.py`
- [X] T018 [P] [US1] Add Quiz Lesson search and catalog API hooks in `frontend/src/features/homework/services/` and `frontend/src/features/homework/hooks/`
- [X] T019 [US1] Build modular `QuizLessonSelector.tsx` component (debounced Lesson search dropdown + Coding/Game metadata summary + checkbox list for `selected_exercise_ids`) in `frontend/src/features/homework/components/QuizLessonSelector.tsx`
- [X] T020 [US1] Integrate `QuizLessonSelector`, common deadline picker, and `force_override_deadlines` toggle (on edit) into `frontend/src/features/homework/components/HomeworkFormModal.tsx`

---

## Phase 4: User Story 2 - Manage tự tính `is_passed` từ dữ liệu chấm thô & Đồng bộ 3 lớp (Priority: P1)

### Tests for User Story 2

- [X] T021 [P] [US2] Write unit tests for `evaluate_coding_submission_passed`, `evaluate_game_submission_passed`, removal of `1/1` fallback, and safe catalog sync (`SELECTED` vs `ALL`, soft-delete, Quiz network error resilience, immutable `requires_coding`/`requires_game`) in `backend/tests/unit/homework/test_evaluation_and_sync_policy.py`
- [ ] T022 [P] [US2] Write real-DB integration tests for idempotent webhook ingestion (`PENDING -> GRADED`), zero `is_passed` field in webhook schema, and pre-overdue reconciliation before `CheckOverdueHomeworkCommandHandler` in `backend/tests/integration/homework/test_webhook_and_reconcile.py` *(requires remote Postgres network access)*

### Implementation for User Story 2

- [X] T023 [P] [US2] Remove `is_passed` field from `HomeworkSubmissionWebhookIn` and add raw grading/game detail fields (`grading_status`, `score_details`, `details` with `is_completed`, `answered_count`, `total_questions`, `is_game_over`, `remaining_lives`) in `backend/app/homework/application/dtos/submission_dtos.py`
- [X] T024 [US2] Update `RecordHomeworkSubmissionCommandHandler` in `backend/app/homework/application/commands/record_submission.py` to compute `is_passed` strictly via `evaluate_coding_submission_passed` / `evaluate_game_submission_passed` and idempotently update existing records matched by `external_submission_id` (recomputing `is_passed` on `PENDING -> GRADED`)
- [X] T025 [US2] Refactor `SyncHomeworkFromQuizCommandHandler` in `backend/app/homework/application/commands/sync_homework.py` to compute `is_passed` via SSOT domain policy, soft-delete (`is_active=False`) Quiz-removed exercises while preserving submission history, respect `selection_mode` (`SELECTED` ignores newly added Quiz exercises; `ALL` adds them), keep existing catalog on Quiz network error, and NEVER overwrite `requires_coding` or `requires_game`
- [X] T026 [US2] Update `CheckOverdueHomeworkCommandHandler` in `backend/app/homework/application/commands/check_overdue_homework.py` to invoke pre-overdue Quiz reconciliation sync for candidate homeworks before evaluating violations and emitting `HomeworkOverdueDetectedEvent`
- [X] T027 [P] [US2] Add periodic active homework reconciliation cron task (`cron_homework_reconcile`, every 15m) on Leader Worker in `worker/worker_app/cron_jobs.py` & `worker/worker_app/settings.py`
- [X] T028 [P] [US2] Remove `isPassed` fallback `true` in `frontend/src/features/homework/utils/submissionUtils.ts` so frontend strictly trusts backend `is_passed` boolean (fail-closed `false` if missing)

---

## Phase 5: User Story 3 - Admin Tracking 1 bảng ma trận, Báo cáo chính xác & Khóa RBAC (Priority: P2)

### Tests for User Story 3

- [X] T029 [P] [US3] Write unit tests verifying Admin Tracking matrix DTO fields (`homework_deadline`, `deadline`, `is_deadline_extended`), Report `assigned_count` separation, and RBAC `ForbiddenError` in `backend/tests/unit/homework/test_tracking_report_and_rbac.py` *(real-DB integration test requires remote Postgres network access)*

### Implementation for User Story 3

- [X] T030 [P] [US3] Enrich `HomeworkSubmissionStatusResponse`, `StudentHomeworkDetailDTO` (`homework_deadline`, `completion_status`, `timeliness_status`, `completed_at`, `deadline`, `is_deadline_extended`, `coding_submitted_at`), and `UserHomeworkSubmissionsResponse` in `backend/app/homework/application/dtos/submission_dtos.py`
- [X] T031 [P] [US3] Add `assigned_count: int` to `HomeworkReportResponse` in `backend/app/homework/application/dtos/report_dtos.py`
- [X] T032 [US3] Update `GetHomeworkSubmissionStatusQueryHandler` in `backend/app/homework/application/queries/get_homework_submission_status.py` to populate `homework_deadline`, personal `deadline`, `is_deadline_extended = assignee.deadline > homework.deadline`, `completion_status`, `timeliness_status`, `completed_at`, and `coding_submitted_at` using SSOT `evaluation_rules.py`
- [X] T033 [US3] Add batch query `get_all_assignees_grouped()` to `backend/app/homework/infrastructure/homework_assignee_repository.py` and refactor `GetUnsubmittedHomeworkReportQueryHandler` in `backend/app/homework/application/queries/get_unsubmitted_homework_report.py` to compute `assigned_count` and `unsubmitted_count` in `<= 5` SQL queries (zero N+1)
- [X] T034 [P] [US3] Create unified `HomeworkStudentMatrixTable.tsx` component (overall status, Coding `x/y`, Game status, personal deadline with *Đã gia hạn* badge vs common deadline, `completed_at`, and row click to open history modal) in `frontend/src/features/homework/components/HomeworkStudentMatrixTable.tsx`
- [X] T035 [US3] Update `frontend/src/features/homework/pages/HomeworkDetailPage.tsx` to replace split tracking views with `HomeworkStudentMatrixTable` and display common deadline clearly in the header
- [X] T036 [US3] Update `frontend/src/features/homework/components/SubmissionHistoryModal.tsx` to evaluate on-time/late status against the student's personal `deadline` (not common deadline) and display accurate Coding pass/fail tags
- [X] T037 [US3] Update `frontend/src/features/homework/components/HomeworkReportTab.tsx` to display *Chưa được giao bài* when `assigned_count === 0` separately from *Hoàn thành tất cả* (`assigned_count > 0 && unsubmitted_count === 0`)

---

## Phase 6: User Story 4 - My Homework chính xác & Đồng bộ thủ công luôn mở (Priority: P2)

### Implementation for User Story 4

- [X] T038 [P] [US4] Keep the manual **Đồng bộ từ Quiz** action always visible and enabled (even when `isCompleted === true`) in `frontend/src/features/homework/components/HomeworkCard.tsx`
- [X] T039 [P] [US4] Keep the manual **Đồng bộ từ Quiz** button always visible and enabled in `frontend/src/features/homework/pages/MyHomeworkDetailPage.tsx`
- [X] T040 [US4] Fix `UnifiedSubmissionTimeline.tsx` in `frontend/src/features/homework/components/UnifiedSubmissionTimeline.tsx` to anchor timeliness banners to `first_passed_at` (preventing false late red banners on post-deadline retries) and render distinct Game failed states (`is_game_over=True` / incomplete questions)

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T041 Regenerate Frontend TypeScript API types from Backend OpenAPI schema (`src/types/api.generated.d.ts`) via `openapi-typescript`
- [X] T042 Verify Alembic head `055_hw_redesign_deadlines_mode (head)` and zero `# noqa` / `# type: ignore` suppressions across `backend/app/homework/` and `worker/worker_app/cron_jobs.py` *(run `alembic upgrade head` against Postgres with DB network access)*
- [X] T043 Run backend static, architecture, and unit checks (`ruff check`, `ty check`, `pytest -q tests/architecture tests/unit/homework`) in `backend/` *(run `tests/integration/homework` with DB network access)*
- [X] T044 Run full frontend lint, typecheck, and production build (`npm run lint && npm run typecheck && npm run build`) in `frontend/`
