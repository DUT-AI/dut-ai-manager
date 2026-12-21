# Implementation Plan: Nghiệp vụ Thống kê Hoạt động Tháng & Tính toán Danh hiệu Thành viên

**Branch**: `088-monthly-title-calculation` | **Date**: 2026-12-21 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/088-monthly-title-calculation/spec.md`

## Summary

Chuẩn hóa toàn diện nghiệp vụ thống kê hoạt động tháng và tính toán danh hiệu thành viên trên hệ thống DUT AI Manager theo mô hình SSOT:

1. **Domain Scoring SSOT (FR-003..FR-006)**: Tạo policy tính điểm phạt cho **mọi** vi phạm `CHARGE` chưa bị gỡ (`WAIVER`) theo bảng trọng số chuẩn (`MEETING_ABSENCE: -5`, `HOMEWORK_OVERDUE: -3`, `DUTY_OVERDUE: -3`, `MEETING_LATE: -2`, `MEETING_EVAL_OVERDUE: -2`, `MANUAL` / `LEGACY_IMPORT` / khác: `-2`) và chỉ đọc điểm thưởng ròng hiện có từ sổ cái `bonus_points` (không tự quy đổi giờ sinh hoạt).
2. **Persistence & Read Models (FR-007, FR-009, FR-010)**: Bổ sung cột `violation_penalty_points` vào `monthly_user_stats` (Alembic migration `056`), đồng bộ công thức trừ phạt giữa `SqlMonthlyStatsRecalculator`, `ParticipationReadModel`, `TitleReadModel`, và `MonthlyUserStats.calculate_title()`.
3. **Worker Cron & Thông báo đầu tháng (FR-008)**: Thêm command handler `FinalizePreviousMonthTitlesCommandHandler` và arq cron job `cron_monthly_title_finalize` chạy hàng ngày lúc `17:05 UTC` (`00:05 Asia/Ho_Chi_Minh`) với guard `now_vn.day == 1` + khóa leader Redis, thực hiện chốt thống kê tháng liền trước, gửi thông báo cá nhân cho từng thành viên `ACTIVE` qua `AsyncNotificationDispatcher.dispatch` và gửi bản tổng kết phân bổ danh hiệu lên kênh Discord CLB (`DISCORD_TITLE_ROOM_ID`) qua `dispatch_room`.
4. **Frontend Sync (FR-011)**: Cập nhật `ActivityParticipationPage.tsx` hiển thị tổng điểm phạt `violation_penalty_points` thay vì tự nhân `2 * late_count + 5 * absent_count` ở client, giữ đồng bộ 100% với backend trên cả 3 tab của `/dashboard/activity-reports`.

## Technical Context

**Language/Version**: Python 3.12 (Backend + Standalone arq Worker), TypeScript 5.x + React 19 (Frontend)

**Primary Dependencies**: FastAPI, Dishka (DI), SQLAlchemy Async + asyncpg, Alembic, Pydantic v2, `arq` + Redis (`redis.asyncio`), `AsyncNotificationDispatcher` (In-App + Discord + Web Push), Ant Design 5 + Dayjs (Frontend)

**Storage**: PostgreSQL (bảng `monthly_user_stats`, `meeting_participants`, `meetings`, `bonus_points`, `violations`, `users`) + Redis (leader lock & arq queue)

**Testing**: `pytest` + `pytest-asyncio` (unit tests + `tests/architecture/test_architecture_fitness.py`), `ruff check`, `npx tsc --noEmit`

**Target Platform**: Linux Docker containers (API + Standalone Worker + PostgreSQL + Redis) & Web SPA (`manage.dutai.io.vn`)

**Project Type**: Web application (`backend/` + `worker/` + `frontend/`)

**Performance Goals**: Thao tác `POST /api/v1/reports/recalculate-monthly-stats` hoàn tất `< 500ms` (mục tiêu spec `< 5s`) bằng 1 truy vấn SQL CTE tổng hợp + 1 batch `INSERT ... ON CONFLICT DO UPDATE`; cron đầu tháng xử lý xong toàn bộ thành viên và phát thông báo trong `< 30s`.

**Constraints**:
- Tuân thủ tuyệt đối `backend/tach.toml` (Tier 9 `app.report`, zero framework leaks trong `domain/` và `application/`).
- Mọi phép tách `month`/`year` dùng `timezone('Asia/Ho_Chi_Minh', ...)`; timestamp lưu DB ở UTC (`TIMESTAMPTZ`).
- Idempotent cho cả nút tính lại thủ công và cron đầu tháng (Redis leader lock + UPSERT nguyên tử).

**Scale/Scope**: ~50–300 thành viên `ACTIVE`, ~10–20 buổi sinh hoạt/tháng, 1 màn hình báo cáo 3 tab + 1 cron job đầu tháng.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Gate | Requirement | Status | Notes |
| --- | --- | --- | --- |
| **G1 — Tach Module Boundaries** | `app.report` là Tier 9; không vi phạm DAG; không import tầng `infrastructure` từ `domain`/`application` | PASS | Policy tính điểm phạt & danh hiệu đặt ở `app/report/domain/title_scoring.py` (pure Python, 0 framework import). |
| **G2 — Pure Domain & Application** | `app/report/domain/` và `app/report/application/` không import `fastapi`, `sqlalchemy`, `starlette` | PASS | `FinalizePreviousMonthTitlesCommandHandler` và `RecalculateMonthlyStatsCommandHandler` chỉ dùng `Protocol` ports + DTOs. |
| **G3 — UTC Storage / VN Bucketing** | Lưu `TIMESTAMPTZ` UTC; lọc tháng/năm theo `Asia/Ho_Chi_Minh` | PASS | Toàn bộ SQL CTE dùng `timezone('Asia/Ho_Chi_Minh', ...)` và cron kiểm tra `datetime.now(UTC).astimezone(_VN_TZ).day == 1`. |
| **G4 — RBAC Permission Catalog** | Không kiểm tra role name cứng; dùng `ReportPermission.READ_ALL` | PASS | Giữ nguyên `require_manager(principal)` kiểm tra `ReportPermission.READ_ALL`; cron chạy bằng system `AuthPrincipal(actor_type=API_KEY, is_superuser=True)`. |
| **G5 — Multi-Worker Idempotency** | Cron job có Redis leader lock chống chạy trùng nhiều replica | PASS | Dùng `run_leader_cron` với lock key theo chu kỳ tháng (`YYYY-MM`) + `UPSERT ON CONFLICT (user_id, month, year)`. |
| **G6 — Architecture Fitness Suite** | `pytest tests/architecture/test_architecture_fitness.py` pass 100% | PASS | Sẽ chạy xác minh sau mỗi bước triển khai. |

## Project Structure

### Documentation (this feature)

```text
specs/088-monthly-title-calculation/
├── spec.md                              # Đặc tả nghiệp vụ đã chốt
├── plan.md                              # File kế hoạch kỹ thuật này
├── research.md                          # Quyết định kỹ thuật & phân tích nguồn dữ liệu
├── data-model.md                        # Thay đổi schema DB, domain entities & DTOs
├── quickstart.md                        # Hướng dẫn kiểm thử & vận hành
├── contracts/
│   └── monthly-title-api.md             # Hợp đồng API & payload thông báo
└── checklists/
    └── requirements.md                  # Checklist chất lượng đặc tả
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 056_add_violation_penalty_points_to_monthly_stats.py
├── app/
│   ├── core/
│   │   └── config.py                                         # Thêm DISCORD_TITLE_ROOM_ID
│   ├── user/
│   │   ├── domain/monthly_stats.py                           # Thêm violation_penalty_points vào MonthlyUserStats
│   │   └── infrastructure/monthly_stats_model.py             # Map cột violation_penalty_points
│   └── report/
│       ├── domain/
│       │   ├── __init__.py
│       │   └── title_scoring.py                              # SSOT: VIOLATION_PENALTY_WEIGHTS + calculate_monthly_title
│       ├── application/
│       │   ├── dtos.py                                       # Thêm violation_penalty_points vào ParticipationReportDto & RecalculateMonthlyStatsResultDto
│       │   ├── ports.py                                      # Mở rộng ReportWritePort / thêm MonthlyTitleNotificationPort
│       │   └── commands/
│       │       ├── __init__.py
│       │       ├── recalculate_monthly_stats.py              # Cập nhật dùng SSOT
│       │       └── finalize_previous_month_titles.py         # Command cho worker cron đầu tháng
│       ├── infrastructure/
│       │   ├── monthly_stats_recalculator.py                 # SQL CASE tính violation_penalty_points + UPSERT
│       │   ├── title_notification_adapter.py                 # Adapter gửi thông báo user + Discord room
│       │   └── read_models/
│       │       ├── participation.py                          # Trả violation_penalty_points & total_points theo SSOT
│       │       └── titles.py                                 # Đọc total_bonus_points - violation_penalty_points
│       ├── providers.py                                      # Đăng ký DI cho command & notification adapter
│       └── controller.py                                     # POST /reports/recalculate-monthly-stats
└── tests/
    └── unit/report/
        ├── test_recalculate_monthly_stats.py                 # Cập nhật & mở rộng test trọng số phạt mọi loại vi phạm
        └── test_finalize_previous_month_titles.py            # Test cron chốt tháng + gửi thông báo + guard ngày 1

worker/
└── worker_app/
    ├── cron_jobs.py                                          # Thêm cron_monthly_title_finalize
    └── settings.py                                           # Đăng ký lịch cron 17:05 UTC (00:05 VN)

frontend/
└── src/
    └── features/
        ├── academic-report/
        │   ├── types/report.types.ts                         # Bổ sung violation_penalty_points
        │   └── services/report.service.ts                    # recalculateMonthlyStats
        └── activity/
            └── pages/
                ├── ActivityReportPage.tsx                    # DatePicker tháng + nút Thống kê & Tính lại danh hiệu
                ├── ActivityParticipationPage.tsx             # Hiển thị -violation_penalty_points thay vì tính cứng ở FE
                ├── ActivityTitlesPage.tsx                    # Hiển thị giờ hoạt động + điểm tổng ròng chuẩn
                └── ActivityTrendPage.tsx                     # Nhận month, year, refreshKey
```

**Structure Decision**: Giữ nguyên kiến trúc 3 thành phần (`backend/`, `worker/`, `frontend/`) của repo. Mọi logic tính điểm phạt và phân bậc danh hiệu tập trung vào `backend/app/report/domain/title_scoring.py` để cả API thủ công, các read model và worker cron dùng chung một nguồn chân lý duy nhất.

## Complexity Tracking

Không có vi phạm Constitution nào cần ngoại lệ.
