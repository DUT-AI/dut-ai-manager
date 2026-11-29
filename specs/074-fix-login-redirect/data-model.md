# Mô hình Dữ liệu & Trạng thái: Khắc phục Login và Tách môi trường Prod/Dev

**Feature**: `074-fix-login-redirect` | **Date**: 2026-11-29

> Tính năng này không thay đổi lược đồ cơ sở dữ liệu (không cần Alembic migration). Mô hình tập trung vào cấu hình môi trường (`EnvironmentProfile`), trạng thái phiên xác thực (`AuthSessionState`) và cookie phiên (`SessionCookiePolicy`).

## 1. EnvironmentProfile (`Settings` & Biến môi trường)

Đại diện cho cấu hình vận hành được phân tách giữa hai môi trường `dev` (`local`) và `prod` (`production`):

| Thuộc tính | Giá trị `dev` (`.env.dev`) | Giá trị `prod` (`.env.prod`) | Quy tắc kiểm tra |
| :--- | :--- | :--- | :--- |
| `ENVIRONMENT` | `local` | `production` | Bắt buộc thuộc `{"local", "staging", "production"}` |
| `COOKIE_DOMAIN` | rỗng (`None`) | `.dutai.io.vn` | Chỉ có hiệu lực thực tế (`effective_cookie_domain`) khi `ENVIRONMENT == "production"` |
| `COOKIE_SECURE` / `is_cookie_secure` | `false` | `true` | Mặc định `ENVIRONMENT == "production"`, chỉ bật HTTPS ở prod |
| `VITE_API_URL` | `/api/v1` (qua Vite proxy) hoặc `http://localhost:8001/api/v1` | `/api/v1` (qua Nginx proxy) | Không được phép chứa `localhost` khi build `prod` |
| `FRONTEND_HOST` | `http://localhost:5173` | `https://manage.dutai.io.vn` | Dùng cho CORS và các liên kết điều hướng |
| Database target | `POSTGRES_DEV_DB` | `POSTGRES_DB` | Tự động chọn theo `ENVIRONMENT` |

## 2. AuthSessionState (Frontend `AuthContext`)

Biểu diễn vòng đời trạng thái phiên đăng nhập trên ứng dụng web:

```text
[Loading] ──(GET /auth/me thành công)──▶ [Authenticated (user != null)]
    │                                                │
    └──(GET /auth/me thất bại / 401)                 │ (logout / refresh 401)
            ▼                                        ▼
[Unauthenticated (user == null)] ◀───────────────────┘
    │
    │ (Submit login form: POST /auth/login)
    ├──(POST /auth/login thất bại)──▶ Giữ [Unauthenticated] + Báo lỗi đăng nhập
    └──(POST /auth/login 200 OK)
            │
            ▼ (Gọi GET /auth/me xác minh phiên)
            ├──(GET /auth/me 200 OK & có user)──▶ [Authenticated] -> Toast thành công + Navigate('/dashboard')
            └──(GET /auth/me lỗi / thiếu data)──▶ Giữ [Unauthenticated] -> Ném/trả lỗi rõ ràng, KHÔNG toast thành công
```

### Quy tắc bất biến (Invariants)
1. **Không có thành công giả**: `LoginPage` tuyệt đối không hiển thị thông báo thành công nếu `user` chưa được nạp thành công vào `AuthContext`.
2. **Không polling khi chưa đăng nhập**: `CapacityContext` chỉ gọi `/meetings/capacity/forecast` khi `isAuthenticated === true`.
3. **Định tuyến duy nhất ở `/`**: Không tồn tại nhánh `basename = '/manage'` hay `/manage/api/v1`.

## 3. SessionCookiePolicy (Backend Cookie Lifecycle)

| Hành động | Khi `effective_cookie_domain` là `None` (`dev`) | Khi `effective_cookie_domain` có giá trị (`prod`: `.dutai.io.vn`) |
| :--- | :--- | :--- |
| **Login / Zalo Login / Refresh** | Set `access_token`, `refresh_token` dạng host-only (`domain` không set), `httponly=True`, `samesite="lax"`, `secure=is_cookie_secure`, `path="/"` | 1. Xóa cookie host-only cũ (`delete_cookie(..., path="/")`) nếu tồn tại<br>2. Set `access_token`, `refresh_token` với `domain=effective_cookie_domain`, `httponly=True`, `samesite="lax"`, `secure=is_cookie_secure`, `path="/"` |
| **Logout** | Xóa cookie host-only (`path="/"`) | Xóa cả cookie `domain=effective_cookie_domain` lẫn cookie host-only (`path="/"`) |
