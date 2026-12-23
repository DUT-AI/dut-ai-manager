# Implementation Plan: Tái cấu trúc Quản lý Trạng thái Tham dự, Đơn phép Buổi họp và Check-in

**Branch**: `076-meeting-attendance-refactor` | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/076-meeting-attendance-refactor/spec.md`

## Summary

Tái cấu trúc toàn diện quản lý trạng thái thành viên buổi họp (`MeetingParticipant`), đơn xin phép liên quan buổi họp (`ABSENCE`, `LATE`, `CHANGE_MEETING`) và luồng điểm danh (`check-in` / `check-out`) theo nguyên tắc **Single Source of Truth**:

1. **Mô hình dữ liệu 2 chiều + phương thức điểm danh**: Thay thế hoàn toàn cột `status` (7 giá trị hỗn hợp) bằng `attendance_status` (`NOT_CHECKED_IN`, `CHECKED_IN`, `CHECKED_OUT`, `ABSENT` — `NOT NULL`), `punctuality_status` (`PENDING`, `ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED`, `ABSENT_EXCUSED`, `ABSENT_UNEXCUSED` — `NOT NULL DEFAULT 'PENDING'`), `check_in_method` (`ADMIN`, `CARD`, `FACE`), `is_manual_override`, và tách riêng hai khóa chống trùng lặp `check_in_event_id` / `check_out_event_id` kèm ràng buộc duy nhất `(meeting_id, user_id)`.
2. **Domain Policy tập trung (`AttendancePolicy`)**: Thống nhất toàn hệ thống ngưỡng ân hạn đi trễ **5 phút**, cửa sổ check-in `[start_time - 30m, end_time]`, ma trận tổ hợp trạng thái hợp lệ, ưu tiên chỉnh tay Admin hơn job 23:59, và loại bỏ việc `PermissionRequestRepository` sửa thẳng bảng `meeting_participants`.
3. **Chuẩn hóa Đơn phép & Đối soát 23:59**: Chặn nộp đơn sau `start_time`, chặn ngoài danh sách / đã check-in / xung đột đơn, bảo toàn vai trò khi đổi ca, xử lý xóa/khôi phục nhất quán; lọc ngày tác vụ 23:59 và `CapacityMonitor` theo ngày lịch tổ chức (`Asia/Ho_Chi_Minh`), đồng thời hiển thị mốc giờ trong lý do vi phạm theo múi giờ cá nhân thành viên (`user.timezone`) kèm nhãn offset (ví dụ `16:30 UTC+9`).
4. **Lộ trình triển khai tuần tự**: Hoàn thiện trọn gói **Backend + Migration + Automated Tests** trước, sau đó đồng bộ OpenAPI types và cập nhật **Frontend** (`Meeting` UI + `PermissionRequest` UI).

## Technical Context

**Language/Version**: Python 3.12 (Backend), TypeScript 5 / React 19 (Frontend)  
**Primary Dependencies**: FastAPI, SQLAlchemy 2.0, Pydantic V2, Dishka DI, Alembic (Backend); Ant Design, TanStack React Query, Vite, `openapi-typescript` (Frontend)  
**Storage**: PostgreSQL (SQLAlchemy ORM + Alembic migrations; revision ID giới hạn ≤ 32 ký tự)  
**Testing**: `pytest` (unit + integration + API tests), `ruff` (bao gồm `DTZ`), `mypy` (Backend); `npm run build` / TypeScript compiler (Frontend)  
**Target Platform**: Linux server (Docker / FastAPI) & Web Browser (SPA)  
**Project Type**: Full-stack web application (`backend/` + `frontend/`)  
**Performance Goals**: Thao tác điểm danh hàng loạt hoàn tất trong 1 request duy nhất dưới 2 giây; truy vấn chi tiết buổi họp kèm thông tin đơn phép chờ không phát sinh N+1 query  
**Constraints**: Tuân thủ 100% UTC Storage & Vietnam/User Timezone integrity (Constitution III), Single Source of Truth & Zero Fallback Logic (Constitution XIX), không giữ cột legacy `status` (Constitution X), không định nghĩa tay OpenAPI DTO trên Frontend (Constitution XVI)  
**Scale/Scope**: 5 domain backend chịu ảnh hưởng (`meeting`, `permission_request`, `violation`, `reminder`, `duty`), 1 Alembic migration (`048_refactor_meeting_attendance`), 2 feature frontend (`meeting`, `rbac/permissions` & `users/PermissionRequestModal`)

## Constitution Check

*GATE: Đánh giá cả trước Phase 0 và sau khi hoàn tất thiết kế Phase 1.*

| Nguyên tắc Constitution | Trạng thái | Ghi chú kiểm định |
|---|---|---|
| **I. Clean Architecture & DDD Boundaries** | PASS | `AttendancePolicy` và quy tắc chuyển trạng thái nằm hoàn toàn ở `meeting/domain/`; xóa bỏ thao tác chéo ORM `MeetingParticipant` trong `permission_request/infrastructure/repository.py`. |
| **II. Dependency Injection with Dishka** | PASS | Mọi dependency mới (`ParticipantRepository` vào `AbsenceStrategy`/`LateStrategy`, `PermissionRequestRepository` vào `CheckInUseCase`/`CheckInWithCardUseCase`/`GetMeetingsUseCase`, `UserRepository` vào `AutomatedViolationHandler`, `BatchCheckInParticipantsUseCase`) đều đăng ký qua Dishka providers. |
| **III. Enterprise UTC Storage & Timezone Integrity** | PASS | Toàn bộ mốc giờ lưu `TIMESTAMPTZ` UTC; lọc ngày job 23:59 & `CapacityMonitor` dùng khoảng UTC từ `Asia/Ho_Chi_Minh`; lý do vi phạm & thông báo cá nhân dùng `format_user_time_with_offset(dt, user.timezone)`. Zero naive datetime (`ruff DTZ`). |
| **IV. Event-Driven Decoupling** | PASS | Giữ nguyên EventBus bất đồng bộ cho thông báo điểm danh, đổi ca và xử lý vi phạm. |
| **V. API Envelope & Non-Null Contracts** | PASS | Toàn bộ endpoint giữ envelope `ApiResponse[T]`; `attendance_status`, `punctuality_status` và `is_manual_override` luôn non-null trên `ParticipantResponse`. |
| **VI. Idempotency & Network Resilience** | PASS | Tách riêng `check_in_event_id` và `check_out_event_id`, kiểm tra trùng lặp ở cả `FACE`/`CARD`/`CHECK_OUT` và `AutomatedViolationHandler`. |
| **VII. Single-Responsibility Use Cases** | PASS | Tạo file riêng `batch_check_in_participants_use_case.py` với duy nhất 1 phương thức `execute(...)` và export qua `application/__init__.py`. |
| **VIII. Frontend Component Modularity** | PASS | Tách rõ `AttendanceStatusTag`, `PunctualityStatusTag`, `CheckInMethodBadge`, `EditParticipantStatusModal`, `MeetingBatchCheckInBanner` trong `components/` và export qua `index.ts`. |
| **IX. Pure Composition & Domain Services** | PASS | Dùng `AttendancePolicy` là domain service không trạng thái; không tạo Base Use Case kế thừa. |
| **X. Zero Redundant Backward Compatibility** | PASS | Xóa bỏ hoàn toàn cột `status` và `client_event_id` cũ sau backfill trong migration `048_refactor_meeting_attendance`; refactor trực tiếp toàn bộ call site (không tạo wrapper/alias cũ). |
| **XI. Plain Text Notifications** | PASS | Mọi thông báo check-in và lý do vi phạm tuân thủ plain text sạch, không dùng raw markdown. |
| **XIII & XIV. Strict Types & No Fake Optionals** | PASS | Không dùng `dict[str, Any]`, không dùng `Type | None = None` cho dependency bắt buộc (ví dụ `user_repo: UserRepository` bắt buộc trong `AutomatedViolationHandler`). |
| **XVI. SSOT API Contracts & Codegen** | PASS | Frontend sinh kiểu tự động qua `npm run generate:api` sau khi hoàn thiện Backend, loại bỏ các enum/interface viết tay bị trùng. |
| **XIX. SSOT & Zero Fallback Logic** | PASS | Mọi quyết định đi trễ/vắng/đối soát đều đi qua `AttendancePolicy` & `MeetingParticipant`; không có nhánh fallback hai đường. |
| **Security & Migration Gates** | PASS | Khôi phục `hasPermission(MeetingPermission.CHECK_IN)` trên `/check-in` và `/check-out`; Alembic revision `048_refactor_meeting_attendance` dài 31 ký tự (≤ 32 ký tự), có đủ `upgrade()` và `downgrade()`. |

**Kết luận Gate**: **PASS (0 vi phạm)** — sẵn sàng chuyển sang lập danh sách tác vụ chi tiết (`/speckit-tasks`).

## Project Structure

### Documentation (this feature)

```text
specs/076-meeting-attendance-refactor/
├── spec.md                                 # Feature specification
├── checklists/
│   └── requirements.md                     # Spec quality validation checklist
├── plan.md                                 # This file (/speckit-plan output)
├── research.md                             # Phase 0 architectural decisions
├── data-model.md                           # Phase 1 entities, state matrix & migration rules
├── quickstart.md                           # Phase 1 end-to-end validation guide
├── contracts/
│   └── meeting-attendance-api.md           # Phase 1 REST & DTO contracts
└── tasks.md                                # Phase 2 output (/speckit-tasks - chưa tạo ở bước này)
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 048_refactor_meeting_attendance.py                  # NEW: migration + backfill + unique constraint
├── app/
│   ├── shared/domain/
│   │   └── datetime_types.py                               # UPDATE: thêm format_user_time_with_offset()
│   ├── meeting/
│   │   ├── domain/
│   │   │   ├── value_objects.py                            # UPDATE: AttendanceStatus, PunctualityStatus, CheckInMethod, AttendanceFinalizationResult
│   │   │   ├── attendance_policy.py                        # NEW: SSOT Domain Service (grace 5m, window, matrix, evaluation)
│   │   │   ├── participant.py                              # UPDATE: 2-dim status, record_check_in/out, apply_manual_override, finalize_attendance
│   │   │   ├── meeting.py                                  # UPDATE: delegate is_late() -> AttendancePolicy
│   │   │   └── entity.py                                   # UPDATE: re-export new enums & policy
│   │   ├── infrastructure/
│   │   │   ├── model.py                                    # UPDATE: cột mới & UniqueConstraint(meeting_id, user_id)
│   │   │   └── repositories/
│   │   │       ├── meeting_repository.py                   # UPDATE: get_by_date theo ngày VN, get_present_participants_count theo CHECKED_IN + ngày VN
│   │   │       └── participant_repository.py               # UPDATE: cửa sổ check-in đóng tại end_time, save/check_out/update dùng cột mới
│   │   ├── application/
│   │   │   ├── checkin_use_case.py                         # UPDATE: method=FACE, đối soát LATE, check_in_event_id
│   │   │   ├── checkin_with_card_use_case.py               # UPDATE: method=CARD, đối soát LATE, idempotent mọi CHECKED_IN/CHECKED_OUT
│   │   │   ├── checkout_use_case.py                        # UPDATE: window theo check_out_dt, check_out_event_id, giữ punctuality
│   │   │   ├── update_participant_status_use_case.py       # UPDATE: 2-dim status + is_manual_override + method=ADMIN
│   │   │   ├── batch_check_in_participants_use_case.py     # NEW: 1-request Admin batch check-in (method=ADMIN, override=True)
│   │   │   ├── check_meeting_attendance_use_case.py        # UPDATE: delegate finalize_attendance, tôn trọng is_manual_override
│   │   │   ├── get_meetings_use_case.py                    # UPDATE: gắn pending_permission_category & expected_arrival_time vào detail
│   │   │   ├── check_evaluation_deadline_job_use_case.py   # UPDATE: chỉ tính CHECKED_IN / CHECKED_OUT
│   │   │   └── __init__.py                                 # UPDATE: export BatchCheckInParticipantsUseCase
│   │   ├── schemas/
│   │   │   ├── participant_schemas.py                      # UPDATE: ParticipantResponse, UpdateParticipantStatusRequest, BatchCheckInParticipantsRequest
│   │   │   └── meeting_schemas.py                          # UPDATE: truyền permission lookup khi map MeetingDetailResponse
│   │   ├── controllers/
│   │   │   └── attendance_controller.py                    # UPDATE: bật lại hasPermission(CHECK_IN), thêm POST /participants/batch-check-in
│   │   └── providers.py                                    # UPDATE: Dishka bindings mới
│   ├── permission_request/
│   │   ├── infrastructure/
│   │   │   └── repository.py                               # UPDATE: bỏ mutate ORM participant, thêm query active meeting requests có ordering
│   │   ├── application/
│   │   │   ├── strategies/
│   │   │   │   ├── absence_strategy.py                     # UPDATE: validate start_time/member/not-checked-in/conflict; gọi ParticipantRepository
│   │   │   │   ├── late_strategy.py                        # UPDATE: validate start_time/member/not-checked-in/conflict; không đổi attendance_status
│   │   │   │   └── change_meeting_strategy.py              # UPDATE: chặn sau start_time cả 2 buổi, giữ role gốc, triển khai on_deleted
│   │   │   ├── delete_permission_request_use_case.py       # UPDATE: bỏ nuốt lỗi thầm lặng, đồng bộ đúng thứ tự
│   │   │   └── restore_permission_request_use_case.py      # UPDATE: validate & áp dụng lại strategy khi khôi phục
│   │   └── providers.py                                    # UPDATE: inject ParticipantRepository & PermissionStrategyRegistry
│   ├── violation/
│   │   ├── application/
│   │   │   └── event_handlers.py                           # UPDATE: format giờ vi phạm theo user.timezone + offset, idempotency chống trùng
│   │   └── providers.py                                    # UPDATE: inject UserRepository & ViolationRepository nếu cần
│   ├── reminder/application/scanners/
│   │   ├── upcoming_meeting_scanner.py                     # UPDATE: dùng attendance_status & punctuality_status
│   │   └── meeting_evaluation_scanner.py                   # UPDATE: chỉ nhắc học viên CHECKED_IN / CHECKED_OUT
│   └── duty/
│       ├── notification_handler.py                         # UPDATE: loại trừ ABSENT / ABSENT_EXCUSED
│       ├── application/check_overdue_duties_use_case.py    # UPDATE: loại trừ ABSENT / ABSENT_EXCUSED
│       └── application/submit_duty_evidence_use_case.py    # UPDATE: loại trừ ABSENT / ABSENT_EXCUSED
└── tests/
    ├── unit/meeting/                                       # UPDATE + NEW: test AttendancePolicy, participant, check-in/out, 23:59 job, capacity
    ├── api/meeting/                                        # UPDATE: test API check-in/out auth, status update, batch-check-in, change_meeting
    └── unit/permission_request/                            # NEW/UPDATE: test validate/delete/restore ABSENCE, LATE, CHANGE_MEETING

frontend/
└── src/
    ├── types/
    │   └── api.generated.d.ts                              # REGENERATED via npm run generate:api
    └── features/
        ├── meeting/
        │   ├── types/meeting.types.ts                      # UPDATE: derive AttendanceStatus, PunctualityStatus, CheckInMethod từ OpenAPI
        │   ├── services/meeting.service.ts                 # UPDATE: thêm batchCheckInParticipants(), cập nhật payload status
        │   ├── hooks/useMeetings.ts                        # UPDATE: thêm useBatchCheckInParticipants()
        │   └── components/
        │       ├── ParticipantStatusTag.tsx                # UPDATE: tách hiển thị hiện diện + chuyên cần + đơn phép chờ + manual override
        │       ├── CheckInMethodBadge.tsx                  # NEW: badge ADMIN / CARD / FACE
        │       ├── EditParticipantStatusModal.tsx          # UPDATE: chọn 2 trường ràng buộc theo ma trận hợp lệ
        │       ├── ParticipantActionButtons.tsx            # UPDATE: dùng CHECKED_IN/ON_TIME + reset về NOT_CHECKED_IN
        │       ├── MeetingBatchCheckInBanner.tsx           # UPDATE: gọi 1 API batch-check-in, bao gồm cả người có đơn LATE chưa đến
        │       ├── MeetingStatsRow.tsx                     # UPDATE: đếm CHECKED_IN / CHECKED_OUT
        │       ├── MeetingParticipantsTab.tsx              # UPDATE: lọc theo attendance_status / ABSENT
        │       └── participants/
        │           ├── TraineeListTable.tsx                # UPDATE: hiển thị cột phương thức check-in & trạng thái 2 chiều
        │           ├── TrainerListTable.tsx                # UPDATE: hiển thị cột phương thức check-in & trạng thái 2 chiều
        │           └── ParticipantMobileList.tsx           # UPDATE: hiển thị mobile đồng bộ 2 chiều + method
        ├── rbac/components/permissions/
        │   └── PermissionFormModal.tsx                     # UPDATE: lọc buổi họp chưa bắt đầu (before start_time) & thông báo lỗi rõ ràng
        └── users/components/
            └── PermissionRequestModal.tsx                  # UPDATE: lọc buổi họp chưa bắt đầu (before start_time)
```

**Structure Decision**: Duy trì cấu trúc monorepo `backend/` + `frontend/` hiện hành với Clean Architecture / DDD theo từng domain backend và feature-based modularity trên frontend.

## Phased Delivery Order

> **Chiến lược triển khai & phát hành**: Xây dựng và kiểm thử tuần tự **Pha 1 (Backend)** → **Pha 2 (Frontend)**, **không giữ trường hay lớp tương thích ngược** giữa BE và FE, sau đó **deploy đồng thời cả hai pha trong 1 đợt phát hành duy nhất**. Riêng Alembic migration `048_refactor_meeting_attendance` vẫn nội suy dữ liệu lịch sử sang cấu trúc cột mới trước khi xóa cột `status` cũ.

1. **Pha 1 — Backend Core, Migration & Downstream Domains**:
   - Domain enums + `AttendancePolicy` + `MeetingParticipant` + `Meeting` + helper `format_user_time_with_offset`.
   - ORM model + Alembic migration `048_refactor_meeting_attendance` (kèm backfill & downgrade).
   - Repositories (`MeetingRepository`, `ParticipantRepository`, `PermissionRequestRepository`).
   - Meeting Check-in (`FACE`, `CARD`), Check-out, Manual Status Update, Batch Check-in (`ADMIN`), Meeting Detail DTO & Controller auth.
   - PermissionRequest Strategies (`ABSENCE`, `LATE`, `CHANGE_MEETING`), Delete & Restore Use Cases.
   - 23:59 Job (`CheckMeetingAttendanceUseCase`), `AutomatedViolationHandler`, `reminder` scanners, `duty` consumers.
   - Chạy toàn bộ `pytest`, `ruff`, `mypy` đạt 100% trước khi sang Pha 2.
2. **Pha 2 — OpenAPI Sync & Frontend UI**:
   - Chạy `npm run generate:api` đồng bộ schema mới sang `frontend/src/types/api.generated.d.ts`.
   - Cập nhật `meeting` feature (types, service, hooks, tags/badges, modals, tables, mobile list, batch check-in banner, stats).
   - Cập nhật `PermissionFormModal` và `PermissionRequestModal`.
   - Chạy `npm run build` đảm bảo 0 lỗi TypeScript và bundle sạch.

## Complexity Tracking

> Không có vi phạm Constitution nào cần giải trình. Toàn bộ thiết kế tuân thủ 100% Constitution v1.14.0.
