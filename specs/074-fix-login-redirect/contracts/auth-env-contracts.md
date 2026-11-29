# Hợp đồng Giao diện & Môi trường: Auth Redirect & Environment Separation

**Feature**: `074-fix-login-redirect` | **Date**: 2026-11-29

## 1. Hợp đồng API Xác thực (Không phá vỡ tương thích ngược)

Các endpoint sau giữ nguyên cấu trúc `ApiResponse[T]` hiện hành (tuân thủ Constitution Principle V & XVI):

- `POST /api/v1/auth/login`
  - **Input**: `LoginRequest { email, password }`
  - **Success (200)**: `ApiResponse[TokenResponse]` + `Set-Cookie` cho `access_token` và `refresh_token` tuân theo `SessionCookiePolicy` của môi trường hiện hành.
  - **Failure (401)**: `ApiResponse` với `is_success: false`.
- `GET /api/v1/auth/me`
  - **Auth**: Cookie `access_token` (web) hoặc `Authorization: Bearer <token>` (Mini App / API client).
  - **Success (200)**: `ApiResponse[UserReponseMe]`.
  - **Failure (401)**: HTTP `401` (`Not token` hoặc `Invalid or expired token`).
- `POST /api/v1/auth/logout`
  - **Success (200)**: Xóa sạch cookie phiên trên cả `effective_cookie_domain` và host-only scope.

## 2. Hợp đồng Client AuthContext & Interceptor

### `AuthContextType` (`frontend/src/features/auth/context/AuthContext.tsx`)
```ts
// Hợp đồng mới cho login() và refreshUser():
login: () => Promise<UserResponse>;        // Ném Error nếu không lấy được UserResponse hợp lệ sau đăng nhập
refreshUser: () => Promise<UserResponse | null>;
```
- `fetchUser()` trả về `UserResponse | null` (không còn trả `void` và che giấu lỗi).
- `login()` gọi `resetSessionExpiredState()`, gọi `fetchUser()`, và nếu kết quả là `null` thì throw `Error('Không thể xác minh phiên đăng nhập...')` để `LoginPage` bắt ở `catch` và báo lỗi thay vì hiện thông báo thành công giả.

### `axiosInstance` (`frontend/src/services/axiosInstance.ts`)
- `getApiBaseUrl()`:
  - Trả về `import.meta.env.VITE_API_URL || '/api/v1'` (loại bỏ hoàn toàn nhánh `/manage`).
- Guard trang đăng nhập trong interceptor 401:
  - Chỉ kiểm tra `window.location.pathname === '/login'` (chuẩn hóa cùng `BrowserRouter` không còn `basename`).
  - Khi hết phiên (`handleSessionExpired`), điều hướng về `'/login'`.

### `App` & `CapacityContext`
- `BrowserRouter` không truyền `basename='/manage'`.
- `CapacityContext` nhận biết `isAuthenticated` từ `useAuth()` và chỉ polling `/meetings/capacity/forecast` khi `isAuthenticated === true`.

## 3. Hợp đồng Cấu hình Môi trường (`dev` vs `prod`)

### Tệp môi trường & Docker Compose
| Thành phần | Môi trường `dev` | Môi trường `prod` |
| :--- | :--- | :--- |
| Tệp env mẫu (tracked) | `.env.dev.example` | `.env.prod.example` |
| Tệp env thực tế (gitignored) | `.env.dev` | `.env.prod` |
| Compose file | `docker-compose.dev.yml` (hoặc override cho dev: Postgres/Redis, chạy local `dev`) | `docker-compose.yml` / `docker-compose.prod.yml` (`env_file: .env.prod`, `ENVIRONMENT=production`, `VITE_API_URL=/api/v1`) |
| Backend `ENV_FILE` | `ENV_FILE=.env.dev` (mặc định khi `APP_ENV=dev` hoặc fallback `.env`) | `ENV_FILE=.env.prod` (mặc định trong Docker prod hoặc khi `APP_ENV=prod`) |
| Frontend Vite mode | `vite --mode dev` (proxy `/api` -> backend local) | `vite build --mode prod` (`VITE_API_URL=/api/v1`) |
| Nginx routing | Không dùng trong `vite dev` | Phục vụ `/` (SPA) và `/api/` -> `backend:8000/api/` (đã xóa `/manage/` và `/manage/api/`) |
