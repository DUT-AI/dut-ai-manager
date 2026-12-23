# Implementation Plan: Pha 1 — Chốt Thiết Kế Đích Toàn Cục, Hợp Đồng Ranh Giới 16 Modules & Lược Đồ Dữ Liệu Thế Hệ Mới

**Branch**: `078-phase1-backend-architecture-contracts` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/078-phase1-backend-architecture-contracts/spec.md`

## Summary

Thực thi **Pha 1 (Design & Schema Freeze)** của kế hoạch đại tu kiến trúc Backend theo mô hình thác nước (Feature Freeze — Touch-Once, Zero Rework):
1. **Khóa ranh giới 16 Modules theo DAG 10 Bậc (0 vòng lặp)**: Tạo trọn bộ 16 tệp hợp đồng công khai `backend/app/<module>/contracts.py` (chứa Immutable Read DTOs, Async `Protocol` Ports mang `AuthPrincipal`, và Integration Events) kèm cấu hình `backend/tach.toml` và bộ kiểm thử kiến trúc AST tự động.
2. **Chuẩn hóa Hệ thống Lỗi Nghiệp vụ & Che dấu Nhật ký**: Xây dựng cây phân cấp `DomainError` thuần Python (`app/shared/domain/exceptions.py`), bộ che dấu dữ liệu nhạy cảm (`app/shared/domain/redaction.py`), và làm sạch `AuthPrincipal` (`app/core/principal.py`) khỏi mọi phụ thuộc FastAPI.
3. **Chuỗi 4 Alembic Migrations lên Lược đồ Đích (`050` $\rightarrow$ `053`)**: Xây dựng bảng `outbox_events`, nâng cấp `meetings`/`meeting_participants` tự chủ ghế ngồi & phép vắng/trễ, nâng cấp `permission_requests` sang State Machine, và chuyển `violations` cùng `bonus_points` sang 2 Sổ cái Bất biến độc lập với cơ chế Zero-Loss Backfill + dọn sạch dữ liệu xóa mềm cũ (bảo toàn khóa tham chiếu `invoice_items`).

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: Pydantic v2 (`ConfigDict(frozen=True)`), Alembic 1.17+, SQLAlchemy 2.0 (DDL/Migrations), Python `typing.Protocol` & `tomllib`/`ast` (Architecture Fitness Verification)

**Storage**: PostgreSQL (chuỗi migrations nối tiếp từ head `049_reconcile_legacy_attendance` lên `053_violation_bonus_ledgers`)

**Testing**: `pytest` (Architecture AST Fitness Tests, DomainError/Principal Unit Tests, và Migration/Backfill Reconciliation Tests) + `ruff` (`DTZ`, `UP`, `B`, `I`)

**Target Platform**: Linux/macOS Backend Server

**Project Type**: Modular Monolith Backend (`backend/`)

**Performance Goals**: Bộ kiểm thử kiến trúc AST chạy < 0.2 giây; các partial indexes trên `outbox_events`, `meeting_participants`, `violations`, `bonus_points` đảm bảo truy vấn O(log N) cho Worker polling và tổng hợp Sổ cái

**Constraints**: Mọi Alembic `revision` ID bắt buộc `<= 32` ký tự; 100% `TIMESTAMPTZ` (UTC-aware); 0 phụ thuộc `fastapi`/`sqlalchemy`/`.infrastructure.` trong `contracts.py` và `shared/domain/`

**Scale/Scope**: 16 tệp `contracts.py`, 1 cấu hình `tach.toml`, 3 tệp Core/Shared Domain (`exceptions.py`, `redaction.py`, `principal.py`), 4 tệp Alembic migrations (`050`–`053`), và 3 bộ kiểm thử tự động (~27 tệp)

## Constitution Check

*GATE: Evaluated before Phase 0 and re-checked after Phase 1 design — ALL PASSED.*

| Nguyên tắc Hiến pháp | Trạng thái | Đối chiếu thiết kế Pha 1 |
|----------------------|------------|--------------------------|
| **I. Clean Architecture & Practical DDD** | PASS | Củng cố ranh giới DDD lên mức cao nhất: mỗi module chỉ giao tiếp qua `contracts.py` thuần kiểu tĩnh, cấm hoàn toàn cross-module ORM/Repository imports. |
| **III. Enterprise UTC Storage** | PASS | Mọi cột thời gian mới (`outbox_events.*`, `excused_late_until`, `decided_at`, `cancelled_at`) và cột `bonus_points.date` cũ đều chuẩn hóa sang `TIMESTAMPTZ` (UTC). |
| **IV. Event-Driven Decoupling** | PASS | Bảng `outbox_events` và các `*Event` bất biến trong `contracts.py` đặt nền móng cho Transactional Outbox tin cậy ở Pha 2. |
| **V & XVI. API Contracts & OpenAPI SSOT** | PASS (v2 Approved) | Người dùng đã phê duyệt nâng cấp chuẩn REST API Contract v2 (thay xóa mềm bằng các hành động nghiệp vụ tường minh `cancel`, `waive`, `reverse`) và đồng bộ tự động lại Web Frontend qua OpenAPI ở Pha 7. |
| **X. Contextual Field Ownership & Immediate Legacy Cleanup** | PASS | Đưa `has_excused_absence` & `excused_late_until` về đúng `meeting_participants` (nơi sở hữu nghiệp vụ điểm danh/ghế trống); dọn sạch dữ liệu xóa mềm cũ và bỏ cột `is_deleted` trên `permission_requests`, `violations`, `bonus_points` kèm backfill đầy đủ. |
| **XIII, XIV & XVII. Strict Static Typing & Zero Raw Dicts** | PASS | Toàn bộ DTOs và Events trong 16 `contracts.py` dùng Pydantic `ConfigDict(frozen=True)`, không dùng `Any` hay `dict` trôi nổi; không dùng fake optionals. |
| **Migration Integrity (Revision <= 32 chars)** | PASS | 4 mã revision có độ dài từ 24 đến 28 ký tự (`050_create_outbox_events` [24], `051_meeting_self_roster_v2` [26], `052_permission_state_machine` [28], `053_violation_bonus_ledgers` [27]), có đầy đủ `upgrade()` và `downgrade()`. |

> **Lưu ý vận hành trong nhánh đại tu Thác nước**: Vì `052` và `053` xóa cột `is_deleted` trên `permission_requests`, `violations`, `bonus_points` để đạt thẳng Schema đích (Touch-Once), trong Pha 1 bộ kiểm thử của `050`–`053` chạy trên database kiểm thử cô lập (không áp trực tiếp lên DB chạy ORM cũ cho tới khi ORM mới của các module tương ứng hoàn tất ở Pha 5, hoặc toàn bộ nhánh đại tu hoàn tất ở Pha 7). Nhờ vậy 100% unit tests hiện hành vẫn xanh trong suốt Pha 1.

## Project Structure

### Documentation (this feature)

```text
specs/078-phase1-backend-architecture-contracts/
├── spec.md                                    # Đặc tả Pha 1 đã làm rõ 4 quyết định cốt lõi
├── plan.md                                    # Kế hoạch triển khai Pha 1 (/speckit-plan)
├── research.md                                # Phân tích AST 16 modules & quyết định kỹ thuật (Phase 0)
├── data-model.md                              # Lược đồ DDL đích & quy tắc Zero-Loss Backfill (Phase 1)
├── quickstart.md                              # Hướng dẫn kiểm định cổng khóa Pha 1 (Phase 1)
├── checklists/
│   └── requirements.md                        # Bảng kiểm chất lượng đặc tả (16/16 pass)
└── contracts/
    ├── module-contracts.md                    # Biểu đồ DAG 10 bậc & chữ ký 16 tệp contracts.py
    └── domain-errors-and-rest-v2.md           # Cây phân cấp DomainError, Redactor & REST v2
```

### Source Code (repository root)

```text
backend/
├── tach.toml                                                  # [NEW] Khai báo DAG 10 bậc cho 16 modules & danh sách strict paths
├── alembic/
│   └── versions/
│       ├── 050_create_outbox_events.py                        # [NEW] Bảng outbox_events + partial indexes
│       ├── 051_meeting_self_roster_v2.py                      # [NEW] meetings.version + participants excused flags & backfill
│       ├── 052_permission_state_machine.py                    # [NEW] permission_requests status lifecycle & backfill
│       └── 053_violation_bonus_ledgers.py                     # [NEW] 2 Sổ cái bất biến violations & bonus_points + Option B cleanup/backfill
├── app/
│   ├── core/
│   │   ├── config.py                                          # [MOD] Bổ sung VIOLATION_CHECK_DELAY_DAYS chuẩn hóa cấu hình chung
│   │   └── principal.py                                       # [MOD] Chuyển AuthPrincipal sang frozen=True & dùng ForbiddenError thuần Domain
│   ├── shared/
│   │   └── domain/
│   │       ├── exceptions.py                                  # [NEW] Cây phân cấp DomainError thuần Python (10 lớp chuẩn)
│   │       └── redaction.py                                   # [NEW] Bộ che dấu các trường nhạy cảm (password/token/secret) cho logging
│   ├── user/contracts.py                                      # [NEW] Bậc 1: UserSummaryDto, UserContactDto, UserQueryPort, User*Event
│   ├── rbac/contracts.py                                      # [NEW] Bậc 2: ActorAuthorizationDto, RbacQueryPort, RbacAssignmentPort
│   ├── team/contracts.py                                      # [NEW] Bậc 2: TeamSummaryDto, TeamQueryPort
│   ├── auth/contracts.py                                      # [NEW] Bậc 3: AuthenticatedSessionDto, TokenVerifierPort, Account*Event
│   ├── meeting/contracts.py                                   # [NEW] Bậc 4: MeetingSummaryDto, MeetingQueryPort, MeetingEnrollmentPort, Events
│   ├── homework/contracts.py                                  # [NEW] Bậc 4: HomeworkSummaryDto, HomeworkQueryPort, HomeworkDeadlinePort, Events
│   ├── duty/contracts.py                                      # [NEW] Bậc 5: DutyScheduleSummaryDto, DutyQueryPort, Duty*Event
│   ├── permission_request/contracts.py                        # [NEW] Bậc 6: PermissionRequestSummaryDto, PermissionQueryPort, Events
│   ├── violation/contracts.py                                 # [NEW] Bậc 7: ViolationLedgerEntryDto, ViolationQueryPort, Events
│   ├── bonus_point/contracts.py                               # [NEW] Bậc 7: BonusLedgerEntryDto, BonusPointQueryPort, Events
│   ├── zalo/contracts.py                                      # [NEW] Bậc 8: ZaloDeliveryResultDto, ZaloMessagingPort
│   ├── billing/contracts.py                                   # [NEW] Bậc 8: InvoiceSummaryDto, BillingQueryPort, Invoice*Event
│   ├── expense/contracts.py                                   # [NEW] Bậc 8: ExpenseSummaryDto, ExpenseQueryPort
│   ├── reminder/contracts.py                                  # [NEW] Bậc 9: PlainTextNotificationDto, NotificationDispatchPort
│   ├── report/contracts.py                                    # [NEW] Bậc 9: MemberMonthlySummaryDto, ReportQueryPort
│   └── chatbot/contracts.py                                   # [NEW] Bậc 10: ChatSessionSummaryDto & biên giới đỉnh DAG
└── tests/
    ├── architecture/
    │   └── test_architecture_fitness.py                       # [NEW] Kiểm chứng DAG 0 cycles, strict purity của 16 contracts.py & core domain
    └── unit/
        └── architecture/
            ├── test_domain_errors_and_principal.py            # [NEW] Kiểm thử cây DomainError, Redactor & AuthPrincipal bất biến
            └── test_phase1_migrations_and_backfill.py         # [NEW] Kiểm thử upgrade/downgrade 050-053 & đối soát Zero-Loss Backfill
```

**Structure Decision**: Toàn bộ tài sản của Pha 1 là **phần mở rộng không phá vỡ code đang chạy** (các tệp `contracts.py`, `exceptions.py`, `redaction.py`, `tach.toml`, migrations `050`–`053` và bộ test kiến trúc), ngoại trừ việc làm sạch nhẹ `AuthPrincipal` (vẫn giữ tương thích 100% chữ ký `user_id` property thông qua kế thừa/handler tương thích tạm cho tới Pha 2). Nhờ đó ta khóa cứng hoàn toàn bản vẽ Pha 1 mà không làm gãy 1 bài test cũ nào.

## Complexity Tracking

Không có vi phạm Hiến pháp. Việc chia 4 tệp Alembic migrations riêng biệt (`050`–`053`) thay vì 1 tệp đơn lẻ là chủ đích kỹ thuật để cô lập rủi ro backfill của từng miền dữ liệu (Outbox, Meeting Roster, Permission Workflow, Point/Violation Ledgers) và đảm bảo kiểm chứng `downgrade()` rõ ràng.
