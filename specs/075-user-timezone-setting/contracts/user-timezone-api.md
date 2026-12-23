# API Contracts: Cài đặt Múi giờ Người dùng

**Feature**: `075-user-timezone-setting` | **Base Path**: `/api/v1`

## 1. Cập nhật Cài đặt Cá nhân (Mở rộng endpoint hiện có)

### `PUT /users/me/settings`

Cập nhật thông tin cài đặt cá nhân của người dùng đang đăng nhập, bổ sung trường `timezone`.

- **Auth**: Required (`CurrentUser` - JWT)
- **Request Body (`UserSettingsUpdate`)**:

```json
{
  "avatar_url": "string | null (optional)",
  "discord_id": "string | null (optional)",
  "check_in_card_code": "string | null (optional)",
  "timezone": "Asia/Tokyo (optional, IANA timezone string)"
}
```

- **Validation**:
  - Nếu `timezone` được gửi lên (`exclude_unset=True`): phải là mã IANA hợp lệ (ví dụ `"Asia/Ho_Chi_Minh"`, `"Asia/Tokyo"`, `"America/New_York"`).
  - Nếu `timezone` là `null` hoặc chuỗi rỗng / không hợp lệ → trả về `422 Unprocessable Entity` (không ghi đè thành `NULL` xuống DB).

- **Response `200 OK` (`ApiResponse[UserResponse]`)**:

```json
{
  "is_success": true,
  "status_code": 200,
  "message": "Settings updated successfully",
  "data": {
    "id": 1,
    "name": "Nguyen Van A",
    "email": "a@example.com",
    "phone_number": null,
    "status": "ACTIVE",
    "role_ids": [2],
    "discord_id": null,
    "avatar_url": null,
    "zalo_bot_id": null,
    "role_names": ["member"],
    "permissions": [],
    "check_in_card_code_configured": false,
    "timezone": "Asia/Tokyo"
  }
}
```

## 2. Đọc Thông tin Người dùng / Phiên hiện tại

Các endpoint trả về `UserResponse` (`GET /users`, `GET /users/{id}`, `POST /users`, `PUT /users/{id}`, `GET /auth/me` hoặc tương đương) đều bao gồm trường bắt buộc:

- `timezone: string` — Mặc định `"Asia/Ho_Chi_Minh"` cho mọi tài khoản chưa từng thay đổi.

## 3. Tạo Người dùng (`POST /users` - Admin)

- **Request Body (`UserCreate`)**:
  - `timezone`: optional, mặc định `"Asia/Ho_Chi_Minh"` nếu không truyền. Nếu truyền, phải là IANA timezone hợp lệ.
