# Quickstart & Validation Guide: Khắc phục Login Redirect & Tách môi trường Prod/Dev

**Feature**: `074-fix-login-redirect` | **Date**: 2026-11-29

## 1. Điều kiện tiên quyết
- Đã tạo `.env.dev` từ `.env.dev.example` cho môi trường phát triển cục bộ (`ENVIRONMENT=local`, `COOKIE_DOMAIN=` để trống, `VITE_API_URL=/api/v1`).
- Đã tạo `.env.prod` từ `.env.prod.example` cho môi trường sản phẩm (`ENVIRONMENT=production`, `COOKIE_DOMAIN=.dutai.io.vn`, `VITE_API_URL=/api/v1`).

## 2. Kịch bản kiểm chứng tự động

### A. Backend Unit & API Tests
Chạy kiểm thử phần cấu hình môi trường, cookie domain isolation và auth endpoints:
```bash
cd backend
uv run pytest tests/unit/auth tests/api/auth
uv run ruff check app/core/config.py app/auth/controller.py tests/
```
**Kỳ vọng**:
- Ở `ENVIRONMENT=local`, dù `COOKIE_DOMAIN` có giá trị thì `effective_cookie_domain` vẫn là `None` và `is_cookie_secure` là `False`.
- Ở `ENVIRONMENT=production`, `effective_cookie_domain` trả về giá trị cấu hình (`.dutai.io.vn`), `Set-Cookie` có `Domain=.dutai.io.vn`, `Secure`, `HttpOnly`, `SameSite=lax`, đồng thời xóa host-only cookie cũ.
- Khi `/auth/logout` trong `production`, xóa cả cookie domain lẫn cookie host-only.

### B. Frontend Typecheck, Lint & E2E Tests (Playwright)
```bash
cd frontend
npm run lint
npx tsc -b
npx playwright test
```
**Kỳ vọng**:
1. **Login thành công**: `POST /auth/login` 200 + `GET /auth/me` 200 -> hiển thị thông báo thành công và chuyển ngay sang `/dashboard`.
2. **Login nhưng `GET /auth/me` thất bại (401 hoặc lỗi mạng)**: KHÔNG hiển thị `"Login successful!"`, hiển thị thông báo lỗi xác minh phiên và giữ ở `/login`.
3. **Trang `/login` khi chưa đăng nhập**: Không gọi `/meetings/capacity/forecast` gây nhiễu 401.
4. **Không còn `/manage`**: Truy cập đường dẫn gốc `/login` và `/dashboard` hoạt động đầy đủ; `App.tsx`, `axiosInstance.ts`, `nginx.conf` không còn logic `/manage`.

## 3. Kịch bản kiểm chứng thủ công theo từng môi trường

### Môi trường `dev` (Local)
1. Khởi động database & redis (ví dụ qua compose dev), chạy backend với `.env.dev` (`APP_ENV=dev` hoặc `ENV_FILE=.env.dev`), chạy frontend với `npm run dev`.
2. Mở `http://localhost:5173/login`, đăng nhập bằng tài khoản hợp lệ.
3. Kiểm tra DevTools -> Application -> Cookies: cookie `access_token` và `refresh_token` được lưu cho `localhost` (không bị từ chối bởi `.dutai.io.vn` hay cờ `Secure`), giao diện tự chuyển ngay sang `/dashboard`.

### Môi trường `prod` (Docker / Domain chính thức)
1. Dựng stack prod bằng compose prod với `.env.prod`.
2. Mở `https://manage.dutai.io.vn/login` (hoặc domain prod cấu hình), đăng nhập bằng tài khoản hợp lệ.
3. Xác nhận `Set-Cookie` có `Domain=.dutai.io.vn`, `Secure`, `HttpOnly`, không bị trùng cookie host-only cũ, và điều hướng ngay sang `/dashboard`.
