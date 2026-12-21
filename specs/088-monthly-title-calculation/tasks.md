---

description: "Task list for 088-monthly-title-calculation (Thống kê hoạt động tháng & tính toán danh hiệu thành viên)"
---

# Tasks: Nghiệp vụ Thống kê Hoạt động Tháng & Tính toán Danh hiệu Thành viên

**Input**: Design documents from `/specs/088-monthly-title-calculation/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/monthly-title-api.md](./contracts/monthly-title-api.md)

**Organization**: Tasks are grouped by phase and user story (`US1`–`US5`) so each slice is independently implementable and testable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể thực hiện song song (khác file, không phụ thuộc trực tiếp)
- **[Story]**: Ánh xạ tới User Story trong `spec.md` (`US1`, `US2`, `US3`, `US4`, `US5`)

---

## Phase 1: Setup (Configuration & Environment)

**Purpose**: Chuẩn bị biến cấu hình kênh Discord cho thông báo tổng kết danh hiệu tháng.

- [x] T001 [P] Thêm biến `DISCORD_TITLE_ROOM_ID: str = ""` vào `backend/app/core/config.py`
- [x] T002 [P] Bổ sung mẫu cấu hình `DISCORD_TITLE_ROOM_ID=` vào `.env.template`

---

## Phase 2: Foundational (SSOT Domain Scoring & Database Migration)

**Purpose**: Thiết lập nguồn chân lý duy nhất (SSOT) cho bảng trọng số phạt vi phạm + quy tắc tính danh hiệu, và bổ sung cột `violation_penalty_points` vào DB. Mọi User Story đều phụ thuộc vào phase này.

**⚠️ CRITICAL**: Hoàn tất toàn bộ Phase 2 trước khi chỉnh sửa Read Models, Recalculator, Worker Cron hay Frontend.

- [x] T003 [P] Tạo module thuần Domain (0 framework import) `backend/app/report/domain/title_scoring.py` và `backend/app/report/domain/__init__.py` chứa `VIOLATION_PENALTY_WEIGHTS` (`MEETING_ABSENCE: 5`, `HOMEWORK_OVERDUE: 3`, `DUTY_OVERDUE: 3`, `MEETING_LATE: 2`, `MEETING_EVAL_OVERDUE: 2`, mặc định `CHARGE` khác: `2`), hàm `get_violation_penalty(source_type)`, `calculate_total_score(total_bonus_points, violation_penalty_points)` và `calculate_monthly_title(...)`
- [x] T004 [P] Tạo Alembic migration `backend/alembic/versions/056_add_violation_penalty_points_to_monthly_stats.py` thêm cột `violation_penalty_points INTEGER NOT NULL DEFAULT 0` vào bảng `monthly_user_stats` và backfill giá trị khởi tạo `2 * late_count + 5 * absent_count` cho các bản ghi lịch sử
- [x] T005 [P] Cập nhật `backend/app/user/domain/monthly_stats.py` thêm trường `violation_penalty_points: int = 0` và cập nhật `MonthlyUserStats.calculate_title()` sử dụng `violation_penalty_points` (fallback `2 * late_count + 5 * absent_count` chỉ khi caller legacy không truyền)
- [x] T006 Cập nhật ORM `backend/app/user/infrastructure/monthly_stats_model.py` map cột `violation_penalty_points` trong `to_entity()` và `from_entity()` (phụ thuộc T004, T005)
- [ ] T007 Chạy `alembic upgrade head` trên môi trường local và xác minh schema bảng `monthly_user_stats` (phụ thuộc T004) — *Đã xác minh `alembic heads` trả về đúng 1 head `056_add_violation_penalty_points_to_monthly_stats`; cần chạy `.venv/bin/alembic upgrade head` trực tiếp từ terminal có quyền kết nối PostgreSQL.*

**Checkpoint**: SSOT domain policy và cột `violation_penalty_points` đã sẵn sàng — có thể triển khai song song các User Stories.

---

## Phase 3: User Story 1 - Tính toán lại thống kê tháng & gán danh hiệu cho toàn bộ thành viên (Priority: P1) 🎯 MVP

**Goal**: Nút **Thống kê & Tính lại danh hiệu** (`POST /api/v1/reports/recalculate-monthly-stats`) tổng hợp đúng 100% từ sổ cái `bonus_points` (không tự quy đổi giờ sinh hoạt), trừ phạt mọi vi phạm `CHARGE` chưa gỡ (`WAIVER`) theo `VIOLATION_PENALTY_WEIGHTS`, và UPSERT đầy đủ vào `monthly_user_stats`.

**Independent Test**: Gọi `RecalculateMonthlyStatsCommandHandler` với đủ 4 nhóm user + các vi phạm `MEETING_ABSENCE`, `HOMEWORK_OVERDUE`, `DUTY_OVERDUE`, `MEETING_LATE`, `MEETING_EVAL_OVERDUE`, `MANUAL`, xác minh `violation_penalty_points`, `total_score`, `assigned_title`, tính idempotent và chặn `403` khi thiếu `report:read_all`.

- [x] T008 [US1] Cập nhật `backend/app/report/application/dtos.py`: bổ sung `RecalculateMonthlyStatsUserResultDto` (phục vụ cả cron thông báo) và `violation_penalty_points: int = 0` cho `ParticipationReportDto`
- [x] T009 [US1] Cập nhật `backend/app/report/infrastructure/monthly_stats_recalculator.py`: tính `violation_penalty_points` trong SQL CTE từ mọi vi phạm `CHARGE` chưa có `WAIVER` theo bảng trọng số SSOT (`CASE v.source_type ...`), gọi `calculate_monthly_title(...)` từ `app.report.domain.title_scoring`, và lưu `violation_penalty_points` trong câu `INSERT ... ON CONFLICT (user_id, month, year) DO UPDATE` (phụ thuộc T003, T006, T008)
- [x] T010 [US1] Bổ sung hàm/method trả về chi tiết danh sách `RecalculateMonthlyStatsUserResultDto` trên `SqlMonthlyStatsRecalculator` (và `ReportWritePort` trong `backend/app/report/application/ports.py`) để dùng chung cho worker cron mà không lặp truy vấn SQL (phụ thuộc T009)
- [x] T011 [P] [US1] Cập nhật & mở rộng unit test trong `backend/tests/unit/report/test_recalculate_monthly_stats.py` kiểm thử toàn bộ bảng trọng số phạt (`MEETING_ABSENCE`, `HOMEWORK_OVERDUE`, `DUTY_OVERDUE`, `MEETING_LATE`, `MEETING_EVAL_OVERDUE`, `MANUAL`), vi phạm đã gỡ `WAIVER`, biên điểm `30`/`31`, biên `3` vi phạm và phân quyền `403` (phụ thuộc T009)

**Checkpoint**: US1 hoàn tất và pass toàn bộ unit tests.

---

## Phase 4: User Story 2 - Bảng Chi tiết tham gia hoạt động đồng nhất với sổ cái thực tế (Priority: P1)

**Goal**: Tab **Chi tiết** (`/reports/participation` & `ActivityParticipationPage.tsx`) hiển thị đúng `total_bonus_points` từ sổ cái, `violation_penalty_points` từ toàn bộ vi phạm `CHARGE` chưa gỡ, `total_points = total_bonus_points - violation_penalty_points`, `weekly_frequency` theo số tuần ISO thực tế và `on_time_rate >= 0`.

**Independent Test**: Gọi `ParticipationReadModel` với user có 2 `MEETING_LATE` (`-4`) + 1 `HOMEWORK_OVERDUE` (`-3`); xác minh `violation_count == 3`, `violation_penalty_points == 7`, `total_points == bonus - 7`, và UI hiển thị `-7` ở cột Vi phạm.

- [x] T012 [US2] Cập nhật `backend/app/report/infrastructure/read_models/participation.py`: tính `violation_penalty_points` bằng `get_violation_penalty(source_type)` cho mọi dòng vi phạm `CHARGE` chưa gỡ `WAIVER`, trả `violation_penalty_points` trong `ParticipationReportDto` và tính `total_points = bonus_points - violation_penalty_points` (phụ thuộc T003, T008)
- [x] T013 [P] [US2] Cập nhật `frontend/src/features/academic-report/types/report.types.ts` (hoặc tái tạo type OpenAPI nếu cần) để `ParticipationStats` có trường `violation_penalty_points?: number`
- [x] T014 [US2] Cập nhật `frontend/src/features/activity/pages/ActivityParticipationPage.tsx`: cột **Vi phạm** hiển thị `-item.violation_penalty_points` từ API (fallback chỉ khi undefined) thay vì tự tính `(late_count * 2 + absent_count * 5)` ở frontend (phụ thuộc T013)
- [x] T015 [P] [US2] Cập nhật unit test trong `backend/tests/unit/report/test_recalculate_monthly_stats.py` cho `_compute_participation_stats` kiểm tra `violation_penalty_points` và `total_points` với vi phạm ngoài điểm danh (`HOMEWORK_OVERDUE`, `DUTY_OVERDUE`, `MANUAL`) (phụ thuộc T012)

**Checkpoint**: Tab Chi tiết khớp 100% với công thức SSOT cả backend lẫn frontend.

---

## Phase 5: User Story 3 - Bảng xếp hạng Danh hiệu tháng & huy hiệu danh hiệu hiện tại (Priority: P2)

**Goal**: Tab **Danh hiệu** (`GET /reports/titles` & `ActivityTitlesPage.tsx`) tính `total_points = total_bonus_points - violation_penalty_points`, hiển thị đầy đủ 4 bậc danh hiệu theo đúng thứ tự và khớp 100% với tab Chi tiết.

**Independent Test**: Chốt tháng có user bị phạt `HOMEWORK_OVERDUE` và `MEETING_ABSENCE`; so sánh `total_points`, `violation_count`, `hours` giữa `GET /reports/titles` và `GET /reports/participation` đảm bảo sai lệch 0%.

- [x] T016 [US3] Cập nhật `backend/app/report/infrastructure/read_models/titles.py`: đọc `s.violation_penalty_points` từ `monthly_user_stats` và tính `net_score = int(row[8]) - int(row[11])` cho `TitleReportItemDto.total_points` (phụ thuộc T004, T009)
- [x] T017 [P] [US3] Bổ sung unit test cho `TitleReadModel.get_titles_report()` trong `backend/tests/unit/report/test_recalculate_monthly_stats.py` xác minh tính `total_points` từ `violation_penalty_points` và thứ tự sắp xếp 4 bậc danh hiệu + tie-break điểm tổng/tên (phụ thuộc T016)

**Checkpoint**: Tab Danh hiệu và Tab Chi tiết khớp số liệu 100%.

---

## Phase 6: User Story 4 - Tự động chốt danh hiệu đầu tháng & gửi thông báo (Priority: P2)

**Goal**: Worker cron chạy tự động lúc `00:05` ngày `1` hàng tháng (`Asia/Ho_Chi_Minh`, `17:05 UTC`), chốt danh hiệu tháng liền trước bằng khóa leader Redis idempotent, gửi thông báo cá nhân cho từng thành viên `ACTIVE` và gửi bản tổng kết lên kênh Discord `DISCORD_TITLE_ROOM_ID`.

**Independent Test**: Chạy `FinalizePreviousMonthTitlesCommandHandler` trong unit test với các kịch bản: (1) ngày khác ngày 1 → skip, (2) ngày 1 tháng 1 → chốt tháng 12 năm trước, gọi recalculator, phát thông báo cho từng user và gửi 1 bản tổng kết Discord, (3) lỗi gửi thông báo cho 1 user không chặn các user khác, (4) thiếu `DISCORD_TITLE_ROOM_ID` → vẫn hoàn tất gọn gàng.

- [x] T018 [P] [US4] Định nghĩa `MonthlyTitleNotificationPort(Protocol)` trong `backend/app/report/application/ports.py` với 2 phương thức `notify_user_monthly_title(...)` và `notify_club_monthly_summary(...)`
- [x] T019 [US4] Tạo command handler `backend/app/report/application/commands/finalize_previous_month_titles.py` (export trong `backend/app/report/application/commands/__init__.py`): kiểm tra `now_vn.day == 1`, tính `(prev_month, prev_year)`, chạy chốt thống kê bằng system `AuthPrincipal(actor_type=API_KEY, is_superuser=True)`, sau đó phát thông báo cá nhân + tổng kết Discord với error isolation cho từng thông báo (phụ thuộc T010, T018)
- [x] T020 [US4] Tạo adapter `backend/app/report/infrastructure/title_notification_adapter.py` triển khai `MonthlyTitleNotificationPort` dùng `AsyncNotificationDispatcher.dispatch` (gửi cá nhân, chọn `NotificationCategory` phù hợp theo bậc danh hiệu để nhận custom emoji) và `AsyncNotificationDispatcher.dispatch_room` (gửi tổng kết tới `settings.DISCORD_TITLE_ROOM_ID`, bỏ qua có log warning nếu chưa cấu hình) (phụ thuộc T001, T018)
- [x] T021 [US4] Đăng ký `MonthlyTitleNotificationAdapter` → `MonthlyTitleNotificationPort` và `FinalizePreviousMonthTitlesCommandHandler` trong `backend/app/report/providers.py` (phụ thuộc T019, T020)
- [x] T022 [US4] Thêm hàm `cron_monthly_title_finalize` vào `worker/worker_app/cron_jobs.py` (dùng Redis lock key theo chu kỳ tháng `dut_ai:worker:cron:monthly_title_finalize:{prev_year}-{prev_month:02d}` với TTL 48h) và đăng ký lịch `cron(cron_monthly_title_finalize, hour=17, minute=5, second=0, run_at_startup=False)` trong `worker/worker_app/settings.py` (phụ thuộc T021)
- [x] T023 [P] [US4] Tạo file unit test `backend/tests/unit/report/test_finalize_previous_month_titles.py` kiểm thử guard ngày 1, tính đúng tháng 12 năm trước vào 01/01, phát thông báo cá nhân + Discord room, và cô lập lỗi khi 1 thông báo thất bại (phụ thuộc T019, T020)

**Checkpoint**: Worker cron đầu tháng hoạt động tự động, idempotent, gửi thông báo cá nhân và Discord đầy đủ.

---

## Phase 7: User Story 5 - Đồng bộ Tháng/Năm trên toàn trang `/dashboard/activity-reports` (Priority: P2)

**Goal**: Xác minh bộ chọn Tháng/Năm và nút **Thống kê & Tính lại danh hiệu** đồng bộ mượt mà trên cả 3 tab (`ActivityParticipationPage`, `ActivityTitlesPage`, `ActivityTrendPage`).

- [x] T024 [US5] Rà soát `frontend/src/features/activity/pages/ActivityReportPage.tsx`, `ActivityParticipationPage.tsx`, `ActivityTitlesPage.tsx`, `ActivityTrendPage.tsx` xác nhận đổi tháng và bấm tính lại đều cập nhật đúng cả 3 tab, không còn logic tính phạt lệch với backend (phụ thuộc T014)

---

## Phase 8: Polish & Verification

**Purpose**: Kiểm tra kiến trúc, lint, type-check và toàn bộ test suite theo `quickstart.md`.

- [x] T025 [P] Chạy `backend/.venv/bin/pytest tests/unit/report/ tests/architecture/test_architecture_fitness.py -v` và xác minh 100% pass (0 lỗi Tach/purity)
- [x] T026 [P] Chạy `backend/.venv/bin/ruff check app/report app/user tests/unit/report/ ../worker/worker_app/` và sửa mọi cảnh báo lint nếu có
- [x] T027 [P] Chạy `npx tsc --noEmit` trong `frontend/` xác minh 0 lỗi TypeScript

---

## Dependencies & Execution Order

- **Phase 1 (Setup)** → chạy độc lập, có thể làm song song với **Phase 2**.
- **Phase 2 (Foundational: T003–T007)** → **chặn** Phase 3, 4, 5, 6.
- Sau Phase 2:
  - **Phase 3 (US1)** là MVP lõi, cần hoàn tất T008–T010 trước khi chạy T016 (US3) và T019 (US4).
  - **Phase 4 (US2)** có thể chạy song song ngay sau T003 + T008.
  - **Phase 6 (US4)** có thể thiết kế port/adapter (T018, T020) song song với US1/US2, rồi ghép handler + worker cron (T019, T021, T022).
- **Phase 8 (Verification)** chạy cuối cùng sau khi toàn bộ code đã hoàn tất.
