# Data Model: Cài đặt Múi giờ Người dùng (User Timezone Setting)

**Feature**: `075-user-timezone-setting` | **Date**: 2026-12-03

## 1. Database Schema (`users` table)

Cập nhật bảng `users` trong PostgreSQL thông qua Alembic migration:

| Column | Type | Nullable | Server Default | Description |
|--------|------|----------|----------------|-------------|
| `timezone` | `VARCHAR(64)` | `False` (`NOT NULL`) | `'Asia/Ho_Chi_Minh'` | Định danh múi giờ IANA chuẩn của người dùng |

- **Migration behavior**:
  - `upgrade()`: Thêm cột `timezone` với `nullable=False` và `server_default=sa.text("'Asia/Ho_Chi_Minh'")`. Toàn bộ bản ghi user hiện có tự động nhận `'Asia/Ho_Chi_Minh'`.
  - `downgrade()`: Drop cột `timezone`.

## 2. Domain Entity (`UserEntity`)

File: `backend/app/user/domain/entity.py`

- **Thêm field**:
  - `timezone: str` — **Bắt buộc, không có `None`, không có giá trị default** (tuân thủ Nguyên tắc XIV: No Fake Optionals & No Dummy Fallback Defaults).
- **Mapping ORM ↔ Domain (`UserModel`)**:
  - `UserModel.to_entity()`: Truyền `timezone=self.timezone`.
  - `UserModel.from_entity()`: Truyền `timezone=entity.timezone`.

## 3. Application DTOs & AuthPrincipal

### `backend/app/user/application/dtos.py`
- **`UserBase`**: Thêm `timezone: ValidatedTimezone = "Asia/Ho_Chi_Minh"` (hoặc `timezone: str = "Asia/Ho_Chi_Minh"` có `@field_validator` kiểm tra IANA) → tự động kế thừa cho `UserCreate` và `UserResponse`.
- **`UserUpdate`**: Thêm `timezone: ValidatedTimezone | None = None` (cho phép admin cập nhật nếu cần).
- **`UserSettingsUpdate`**: Thêm `timezone: ValidatedTimezone | None = None` (cho phép user tự cập nhật trong `/users/me/settings`).
- **`UserResponse`**: Kế thừa `timezone: str` từ `UserBase`, luôn trả về chuỗi IANA hợp lệ (không null).

### `backend/app/core/principal.py`
- **`AuthPrincipal`**: Thêm `timezone: str = "Asia/Ho_Chi_Minh"` (được nạp từ `UserModel.timezone` khi xác thực JWT user; API Key principal dùng giá trị chuẩn hệ thống `"Asia/Ho_Chi_Minh"`).

## 4. Validation Rules (Value Object / Annotated Type)

- **`IanaTimezone`** (đặt tại `backend/app/shared/domain/datetime_types.py`):
  - Kiểu `Annotated[str, AfterValidator(validate_iana_timezone)]`.
  - Quy tắc kiểm tra:
    1. Strip khoảng trắng đầu/cuối; từ chối chuỗi rỗng.
    2. Kiểm tra `value in available_timezones()` và khởi tạo thành công `ZoneInfo(value)`.
    3. Nếu không hợp lệ → raise `ValueError(f"Múi giờ không hợp lệ: {value}")` (FastAPI trả về HTTP 422).
