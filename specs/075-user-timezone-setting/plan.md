# Implementation Plan: Cài đặt Múi giờ Người dùng (User Timezone Setting)

**Branch**: `075-user-timezone-setting` | **Date**: 2026-12-03 | **Spec**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/075-user-timezone-setting/spec.md)

**Input**: Feature specification from `/specs/075-user-timezone-setting/spec.md`

## Summary

Cho phép người dùng thiết lập múi giờ cá nhân (chuẩn IANA Time Zone) trong trang Cài đặt (`PUT /users/me/settings` và UI `SettingsPage`), với giá trị mặc định `'Asia/Ho_Chi_Minh'` (+7) được thiết lập ở tầng Database Migration (`NOT NULL` + `server_default`) và DTO tạo mới (`UserCreate`), giữ tầng Domain (`UserEntity`) chặt chẽ với `timezone: str` bắt buộc không fallback. Đồng thời tái cấu trúc các hàm xử lý thời gian dùng chung (`datetime_types.py`) và luồng định dạng thông báo/nhắc nhở cá nhân (`ReminderDispatcher`, `AuthPrincipal`, các bộ lọc theo ngày cá nhân) để quy đổi chính xác từ UTC sang múi giờ của từng người dùng.

## Technical Context

**Language/Version**: Python >= 3.12 (`backend/`), TypeScript / React 19 (`frontend/`)
**Primary Dependencies**: FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, Dishka DI, `zoneinfo` (stdlib) | Ant Design, TanStack Query, Day.js (`frontend/`)
**Storage**: PostgreSQL (SQLAlchemy + AsyncPG/Psycopg, Alembic migrations)
**Testing**: `pytest` + `pytest-asyncio` (`backend/`), `ruff` (linting incl. `DTZ` rule)
**Target Platform**: Linux server (Docker/Uvicorn) + Modern Web Browser
**Project Type**: Web application (`backend/` + `frontend/`)
**Performance Goals**: Không phát sinh thêm DB query trên mỗi request (nạp `timezone` sẵn vào `AuthPrincipal` trong middleware/auth dependency).
**Constraints**: Tuân thủ Ruff `DTZ` (zero naive datetime), DB lưu trữ `DateTime(timezone=True)` UTC, cột `users.timezone` không `NULL`, `UserEntity.timezone` không có default fallback.
**Scale/Scope**: Toàn bộ người dùng hệ thống; ảnh hưởng module `user`, `auth/core`, `shared/domain/datetime_types`, `reminder`, và `frontend/src/features/settings`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Clean Architecture & Practical DDD | PASS | `UserEntity` thuần Pydantic, `UserModel` map `to_entity()`/`from_entity()` rõ ràng. |
| II. Dependency Injection with Dishka | PASS | Không thay đổi cơ chế DI; dùng `FromDishka` hiện có. |
| III. Enterprise UTC Storage & Display Integrity | PASS | DB & Domain tiếp tục lưu/so sánh UTC-aware; chỉ quy đổi sang `ZoneInfo(user.timezone)` ở lớp hiển thị/thông báo/diễn giải input cá nhân. |
| V. API Backward Compatibility | PASS | Mở rộng `UserSettingsUpdate` và `UserResponse` tương thích ngược (`UserResponse.timezone` non-null). |
| VII. Single-Responsibility Use Cases | PASS | Dùng `UpdateUserUseCase` hiện có cho `PUT /users/me/settings`. |
| X. Zero Redundant Backward Compatibility | PASS | Không tạo wrapper/fallback dư thừa; sửa trực tiếp `ReminderDispatcher` và helper trong `datetime_types.py`. |
| XIV. No Fake Optionals & Fail-Fast | PASS | `UserEntity.timezone: str` bắt buộc (không `None`, không dummy default); DB migration đặt `NOT NULL` + `server_default='Asia/Ho_Chi_Minh'`. |
| XVI. SSOT API Contracts & Type Sync | PASS | Cập nhật OpenAPI types cho `frontend/` sau khi sửa DTO backend. |

*Post-Phase 1 Re-check*: Tất cả gate đều PASS, không có vi phạm cần giải trình trong Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/075-user-timezone-setting/
├── plan.md              # Kế hoạch triển khai (file này)
├── research.md          # Nghiên cứu kỹ thuật & quyết định kiến trúc
├── data-model.md        # Thiết kế DB, Domain Entity, DTOs, Validation
├── quickstart.md        # Hướng dẫn migrate & kiểm thử E2E
├── contracts/
│   └── user-timezone-api.md  # Hợp đồng REST API
└── checklists/
    └── requirements.md  # Checklist chất lượng spec
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── xxxx_add_timezone_to_users.py          # Migration NOT NULL + server_default='Asia/Ho_Chi_Minh'
├── app/
│   ├── core/
│   │   └── principal.py                       # Thêm timezone vào AuthPrincipal
│   ├── shared/domain/
│   │   └── datetime_types.py                  # Thêm IanaTimezone validator, to_user_time, parse_to_utc_for_timezone
│   ├── user/
│   │   ├── domain/entity.py                   # Thêm timezone: str (strict, no default)
│   │   ├── infrastructure/model.py            # Thêm cột timezone + cập nhật to_entity/from_entity
│   │   ├── application/dtos.py                # Cập nhật UserBase, UserUpdate, UserSettingsUpdate
│   │   └── controller.py                      # Validate & trả về timezone trong /users/me/settings
│   ├── auth/                                  # Nạp timezone vào AuthPrincipal & UserResponse khi login/me
│   └── reminder/application/
│       └── reminder_dispatcher.py             # Quy đổi deadline sang ZoneInfo(user.timezone) khi format
└── tests/                                     # Unit & integration tests cho user timezone & reminder formatting

frontend/
└── src/
    ├── features/settings/components/
    │   └── GeneralContent.tsx                 # UI chọn múi giờ (Select IANA timezone) trong Settings
    └── shared/api/                            # Đồng bộ OpenAPI generated types
```

**Structure Decision**: Sử dụng cấu trúc Web Application (`backend/` + `frontend/`) hiện có của dự án, tuân thủ phân lớp Clean Architecture từng domain (`domain/`, `application/`, `infrastructure/`, `controller.py`).

## Complexity Tracking

> Không có vi phạm Constitution nào cần giải trình.
