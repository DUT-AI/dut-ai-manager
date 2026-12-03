# Quickstart & Validation Guide: User Timezone Setting

**Feature**: `075-user-timezone-setting`

## 1. Prerequisites & Migration

1. Chạy Alembic migration để thêm cột `timezone` (`NOT NULL`, `server_default='Asia/Ho_Chi_Minh'`) vào bảng `users`:
   ```bash
   cd backend
   uv run alembic upgrade head
   ```
2. Kiểm tra dữ liệu cũ trong DB: mọi dòng trong bảng `users` phải có `timezone = 'Asia/Ho_Chi_Minh'`, không có giá trị `NULL`.

## 2. Backend Verification

1. **Unit & Integration Tests**:
   ```bash
   cd backend
   uv run pytest tests/
   ```
   Các kịch bản cần pass:
   - `UserEntity` yêu cầu `timezone` bắt buộc (fail-fast `ValidationError` nếu thiếu).
   - `PUT /api/v1/users/me/settings` với `{"timezone": "Asia/Tokyo"}` → 200 OK, lưu thành công.
   - `PUT /api/v1/users/me/settings` với `{"timezone": "Invalid/Zone"}` hoặc `{"timezone": null}` → 422 Unprocessable Entity.
   - `ReminderDispatcher` format `deadline` theo `ZoneInfo(user.timezone)` thay vì UTC hoặc hardcode `VN_TZ`.
2. **Lint & Type Check**:
   ```bash
   cd backend
   uv run ruff check .
   ```

## 3. OpenAPI Type Sync & Frontend Verification

1. Đồng bộ OpenAPI TypeScript types cho Frontend (theo Nguyên tắc XVI):
   - Chạy script sinh types từ OpenAPI schema của backend để `UserResponse` và `UserSettingsUpdate` có trường `timezone: string`.
2. Kiểm tra trên UI (`frontend/`):
   - Mở trang `/settings` → Tab **Tài khoản** ([GeneralContent.tsx](file:///Users/nguyenhuynh/Documents/dut-ai-manager/frontend/src/features/settings/components/GeneralContent.tsx)).
   - Xác nhận múi giờ mặc định hiển thị là `Asia/Ho_Chi_Minh` (UTC+7).
   - Đổi sang `Asia/Tokyo` (UTC+9), nhấn Lưu, reload trang → vẫn hiển thị `Asia/Tokyo`.
