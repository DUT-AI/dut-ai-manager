# Implementation Plan: Đơn Xin Phép Tham Gia Buổi Sinh Hoạt (`JOIN_MEETING`)

**Branch**: `077-join-meeting-permission-request` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/077-join-meeting-permission-request/spec.md`

## Summary

Bổ sung loại đơn xin phép mới `JOIN_MEETING` ("Xin tham gia buổi sinh hoạt") vào domain `permission_request` cho phép thành viên chưa có tên trong một buổi sinh hoạt sắp diễn ra đăng ký tham gia trực tiếp với cơ chế **Tự động duyệt ngay (Auto-Approve)** khi buổi sinh hoạt chưa bắt đầu và còn ghế trống (tính theo công thức ghế trống chuẩn `MAX_SEATS - (active_participants - excused_absence_participants)` kèm khóa hàng `SELECT ... FOR UPDATE`). Phạm vi triển khai bao gồm **Backend** (Domain Payload, Strategy Pattern, Domain Event & Plain-text Notification Handler, mở rộng `is_participating` trên DTO buổi sinh hoạt sắp tới) và **Web Frontend** (đồng bộ OpenAPI types, form tạo đơn, bộ lọc, bảng/danh sách, drawer chi tiết và trang thùng rác).

## Technical Context

**Language/Version**: Python 3.12+ (Backend), TypeScript 5.x + React 19 (Web Frontend)

**Primary Dependencies**: FastAPI, SQLAlchemy 2.0, Pydantic v2, Dishka DI, Loguru (Backend); Vite, Ant Design, TanStack React Query, Day.js, `openapi-typescript` (Frontend)

**Storage**: PostgreSQL (`permission_requests` sử dụng cột `category: VARCHAR(100)` và `payload: JSON` với `PydanticPayloadType`; `meeting_participants` — **không cần Alembic migration mới**)

**Testing**: `pytest` + `ruff` (Backend); `npx tsc -b` + `npm run build` (Frontend)

**Target Platform**: Linux/macOS server (Backend API) & trình duyệt Web hiện đại (Web Frontend)

**Project Type**: Web application (`backend/` + `frontend/`, Zalo Mini App ngoài phạm vi đợt này)

**Performance Goals**: Xử lý tạo đơn & tự động ghi danh nguyên tử trong < 500ms; người dùng hoàn tất thao tác trên Web trong < 15 giây (SC-001)

**Constraints**: Khóa giao dịch (`get_meeting_with_lock`) chống race condition ghế cuối (SC-002); 100% UTC-aware datetime (`ensure_utc`, Ruff `DTZ`); thông báo dạng plain text không chứa markdown thô

**Scale/Scope**: Mở rộng 1 strategy mới trong module `permission_request`, 1 field non-null trong `meeting`, và cập nhật các component `permission` trên Web Frontend (~15 tệp mã nguồn + test)

## Constitution Check

*GATE: Evaluated before Phase 0 and re-checked after Phase 1 design — ALL PASSED.*

| Nguyên tắc | Trạng thái | Đối chiếu thiết kế |
|------------|------------|--------------------|
| **I. Clean Architecture & Practical DDD** | PASS | Tách bạch Domain (`RequestCategory`, `JoinMeetingPayload`, `MeetingParticipantJoined`), Application (`JoinMeetingStrategy`, `CreatePermissionRequestUseCase`, `MeetingParticipantJoinedNotificationHandler`), Infrastructure (`PydanticPayloadType`, repositories). |
| **II. Dependency Injection with Dishka** | PASS | Đăng ký `JoinMeetingStrategy` trong `PermissionRequestModuleProvider.get_strategy_registry` và `MeetingParticipantJoinedNotificationHandler` trong `PermissionRequestModuleProvider`. Không khởi tạo ad-hoc trong controller. |
| **III. Enterprise UTC Storage & Vietnam Display** | PASS | Dùng `datetime.now(UTC)` và `ensure_utc(meeting.start_time)` trong `JoinMeetingStrategy`; hiển thị thông báo theo `to_user_time(meeting.start_time, user.timezone)`. Không dùng naive datetime. |
| **IV. Event-Driven Decoupling** | PASS | Side-effect thông báo Discord/Zalo/In-App chạy bất đồng bộ qua `EventBus` với `MeetingParticipantJoined` và `PermissionRequestCreated`. |
| **V. API Backward Compatibility & Non-Null DTOs** | PASS | Không phá vỡ endpoint hiện tại; `MeetingSeatAvailabilityDto.is_participating: bool` là trường non-null bổ sung tương thích ngược. |
| **VII. Strict Single-Responsibility Use Cases** | PASS | Tái sử dụng các Use Case đơn trách nhiệm hiện có (`CreatePermissionRequestUseCase`, `DeletePermissionRequestUseCase`, `RestorePermissionRequestUseCase`, `GetUpcomingMeetingsWithSeatsUseCase`). |
| **VIII. Frontend Component Modularity** | PASS | Chỉ cập nhật các subcomponent chuyên biệt (`constants.ts`, `PermissionFormModal.tsx`, `PermissionFilterBar.tsx`, `PermissionDetailDrawer.tsx`, `PermissionRequestModal.tsx`, `TrashPermissionRequestPage.tsx`). |
| **IX. Pure Composition Over Base Use Cases** | PASS | Dùng Strategy Pattern & composition (inject `permission_repo`, `meeting_repo`, `participant_repo`). |
| **XI. Plain Text Notifications** | PASS | Toàn bộ tiêu đề, nội dung và `fields` của `MeetingParticipantJoinedNotificationHandler` và `PermissionRequestNotificationHandler` dùng văn bản thuần + emoji, không có ký tự markdown thô. |
| **XII. Server-Driven Filtering** | PASS | Lọc `category=JOIN_MEETING` đi trực tiếp qua query parameter `GET /api/v1/permissions?category=JOIN_MEETING`. |
| **XIII & XVII. Structured Generic Payload & Type Safety** | PASS | `JoinMeetingPayload` là Pydantic frozen Value Object tham gia Discriminated Union `PermissionPayloadUnion` (`Field(discriminator="category")`), không dùng `dict[str, Any]` hay `getattr`. |
| **XIV. No Fake Optionals & Fail-Fast** | PASS | `JoinMeetingStrategy.__init__` và `MeetingParticipantJoinedNotificationHandler.__init__` khai báo các repository bắt buộc là non-nullable (riêng `duty_repo` truyền bắt buộc qua Dishka giống provider hiện tại). |
| **XVI. OpenAPI SSOT & Automated Type Sync** | PASS | Sinh lại `frontend/src/types/api.generated.d.ts` bằng `npm run generate:api`, không viết tay interface trùng lặp. |
| **XIX. Single Source of Truth & Zero Fallback** | PASS | Tính ghế trống ủy quyền 100% cho Aggregate Root `meeting.calculate_available_seats(...)`, không viết công thức trùng lặp hay fallback hai đường. |

## Project Structure

### Documentation (this feature)

```text
specs/077-join-meeting-permission-request/
├── spec.md                      # Đặc tả tính năng đã làm rõ
├── plan.md                      # Tài liệu này (/speckit-plan)
├── research.md                  # Kết quả nghiên cứu kỹ thuật (Phase 0)
├── data-model.md                # Mô hình thực thể, payload, event, DTO (Phase 1)
├── quickstart.md                # Hướng dẫn kiểm thử & xác thực (Phase 1)
├── checklists/
│   └── requirements.md          # Bảng kiểm chất lượng đặc tả
└── contracts/
    └── api-contract.md          # Hợp đồng REST API & DTO (Phase 1)
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── core/
│   │   └── events.py                                              # Đăng ký MeetingParticipantJoined -> Handler
│   ├── meeting/
│   │   ├── application/
│   │   │   └── get_upcoming_meetings_with_seats_use_case.py       # Nhận user_id, tính is_participating
│   │   ├── controller.py                                          # Truyền current_user.id vào endpoint upcoming-with-seats
│   │   └── schemas/
│   │       └── meeting_schemas.py                                 # Thêm is_participating: bool vào MeetingSeatAvailabilityDto
│   └── permission_request/
│       ├── providers.py                                           # Đăng ký JoinMeetingStrategy & Handler vào Dishka
│       ├── domain/
│       │   ├── value_objects.py                                   # Thêm RequestCategory.JOIN_MEETING
│       │   ├── payloads.py                                        # Thêm JoinMeetingPayload vào PermissionPayloadUnion
│       │   ├── entity.py                                          # Cập nhật property meeting_id hỗ trợ JoinMeetingPayload
│       │   └── events.py                                          # Thêm DomainEvent MeetingParticipantJoined
│       └── application/
│           ├── create_permission_request_use_case.py              # Thêm _build_join_meeting và nhánh JOIN_MEETING
│           ├── event_handlers.py                                  # Cập nhật label JOIN_MEETING + thêm MeetingParticipantJoinedNotificationHandler
│           └── strategies/
│               ├── __init__.py                                    # Export JoinMeetingStrategy
│               ├── registry.py                                    # Thêm PermissionStrategy[JoinMeetingPayload] vào StrategyInstance
│               └── join_meeting_strategy.py                       # [NEW] Strategy validate, on_created, on_deleted
└── tests/
    └── permission_request/
        └── test_join_meeting_strategy.py                          # [NEW] Unit tests cho JoinMeetingStrategy & use cases liên quan

frontend/
└── src/
    ├── types/
    │   └── api.generated.d.ts                                     # Sinh tự động qua `npm run generate:api`
    └── features/
        ├── rbac/components/permissions/
        │   ├── constants.ts                                       # Thêm màu & nhãn join_meeting
        │   ├── PermissionFormModal.tsx                            # Thêm tùy chọn JOIN_MEETING + lọc !is_participating + hiển thị ghế
        │   ├── PermissionFilterBar.tsx                            # Thêm tùy chọn lọc JOIN_MEETING (desktop & mobile)
        │   └── PermissionDetailDrawer.tsx                         # Hiển thị rõ thời gian buổi sinh hoạt đích cho JOIN_MEETING
        ├── users/components/
        │   └── PermissionRequestModal.tsx                         # Thêm tùy chọn JOIN_MEETING + lọc !is_participating + hiển thị ghế
        └── trash/pages/
            └── TrashPermissionRequestPage.tsx                     # Hiển thị thông tin buổi sinh hoạt cho đơn JOIN_MEETING đã xóa
```

**Structure Decision**: Sử dụng cấu trúc monorepo Web Application hiện có (`backend/` + `frontend/`), mở rộng trực tiếp theo đúng kiến trúc modular DDD & Strategy Pattern của dự án. Không tạo thêm dự án/package mới và không cần database migration.

## Complexity Tracking

Không có vi phạm nào so với Hiến pháp dự án (`constitution.md` v1.14.0). Mọi quyết định đều tái sử dụng đúng các pattern sẵn có (Strategy Pattern, Pydantic Discriminated Union, EventBus, OpenAPI type generation).
