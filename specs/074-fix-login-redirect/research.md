# Nghiên cứu Kỹ thuật: Khắc phục lỗi Login không chuyển trang, bỏ `/manage` và tách môi trường Prod/Dev

**Feature**: `074-fix-login-redirect` | **Date**: 2026-11-29

## 1. Phân tích nguyên nhân gốc rễ lỗi Login không chuyển hướng

### Quyết định 1: Xác minh `getMe()` bắt buộc trước khi báo thành công và điều hướng
- **Vấn đề hiện tại**:
  - `frontend/src/features/auth/pages/LoginPage.tsx` gọi `authService.login(values)` -> khi `response.is_success && response.data`, gọi `await login()` rồi ngay lập tức hiển thị `messageApi.success('Login successful!')` và gọi `onLoginSuccess()`.
  - `frontend/src/App.tsx` truyền `onLoginSuccess={() => { }}` (hàm rỗng), do đó việc chuyển từ `/login` sang `/dashboard` hoàn toàn phụ thuộc vào việc `isAuthenticated` (`!!user`) chuyển thành `true`.
  - `frontend/src/features/auth/context/AuthContext.tsx` định nghĩa `fetchUser()` nuốt toàn bộ exception trong `catch` và xử lý `!response.is_success` bằng `setUser(null)` mà không throw hay trả kết quả thất bại. Do đó khi `GET /auth/me` lỗi, `await login()` vẫn resolve bình thường, tạo ra trạng thái hiển thị `"Login successful!"` nhưng `user` vẫn là `null` và màn hình đứng nguyên ở `/login`.
- **Decision**:
  - Sửa `fetchUser()` và `login()` trong `AuthContext.tsx` trả về `UserResponse | null` hoặc ném lỗi tường minh khi không tải được hồ sơ người dùng (`!response.is_success || !response.data` hoặc HTTP error).
  - Trong `LoginPage.tsx`, chỉ hiển thị thông báo thành công (dùng global `message` hoặc ở cấp `App` để không bị unmount mất toast khi chuyển route) và thực hiện `navigate('/dashboard', { replace: true })` sau khi `login()` xác nhận đã có `user` hợp lệ. Nếu `login()` thất bại, hiển thị thông báo lỗi rõ ràng (ví dụ không thiết lập được phiên/cookie) và giữ nguyên trang login.
- **Rationale**: Tuân thủ nguyên tắc Fail-Fast (Principle XV), loại bỏ hoàn toàn trạng thái thành công giả, đồng bộ với cách xử lý đã được chứng minh trong `zalo-mini-app/dut-manager/src/context/AuthContext.tsx`.
- **Alternatives considered**:
  - *Dùng `setUser` trực tiếp từ response `/auth/login`*: Bị loại bỏ vì `TokenResponse` chỉ chứa `access_token` và `refresh_token`, không chứa `UserResponse` (roles/permissions/profile đầy đủ), và việc bỏ qua `GET /auth/me` sẽ che giấu lỗi cookie không được trình duyệt lưu khiến mọi request sau khi vào dashboard đều dính 401.

### Quyết định 2: Xử lý triệt để Cookie phiên và xung đột Host-Only vs Parent-Domain Cookie
- **Vấn đề hiện tại**:
  - `backend/app/auth/controller.py` hàm `_set_auth_cookies` set `domain=settings.COOKIE_DOMAIN` nếu có giá trị (hiện `.env` đang để `COOKIE_DOMAIN=.dutai.io.vn`), và `secure=settings.is_cookie_secure` (`True` khi `ENVIRONMENT == "production"`).
  - Trường hợp 1 (Môi trường dev/local): Khi `.env` có `COOKIE_DOMAIN=.dutai.io.vn` nhưng chạy ở `localhost` hoặc tên miền khác, trình duyệt từ chối lưu `Set-Cookie` -> `POST /auth/login` trả 200 JSON nhưng `GET /auth/me` không có cookie -> 401.
  - Trường hợp 2 (Trùng cookie cũ trên prod): Trước commit `694b9a7`, cookie được cấp dạng host-only (không có `Domain`). Sau khi bật `COOKIE_DOMAIN=.dutai.io.vn`, trình duyệt vẫn giữ cookie host-only cũ song song với cookie mới ở `.dutai.io.vn`, dẫn đến header `Cookie` chứa 2 `access_token` và backend có thể đọc trúng token cũ hết hạn. Hàm `_clear_auth_cookies` khi logout cũng chỉ xóa cookie có `domain=settings.COOKIE_DOMAIN`.
- **Decision**:
  - Trong `Settings` (`backend/app/core/config.py`), tách `effective_cookie_domain`: chỉ áp dụng `COOKIE_DOMAIN` khi `ENVIRONMENT == "production"` (hoặc `staging` nếu cấu hình tường minh), mặc định `None` (host-only) ở `local`/`dev`.
  - Trong `_set_auth_cookies` và `_clear_auth_cookies` (`backend/app/auth/controller.py`): khi có `effective_cookie_domain`, chủ động gửi kèm lệnh `delete_cookie` cho bản host-only (`path="/"`, không `domain`) để dọn sạch cookie cũ bị kẹt trên subdomain; khi logout, xóa cả bản `domain=effective_cookie_domain` lẫn bản host-only.
- **Rationale**: Ngăn chặn 100% tình trạng cookie trùng tên giữa domain con và domain cha, đồng thời bảo vệ dev local khỏi cấu hình SSO của prod.
- **Alternatives considered**:
  - *Đổi tên cookie (ví dụ `access_token_v2`)*: Bị loại bỏ vì vi phạm tính tương thích SSO với các service khác (`LMS`, `Meetly` đang đọc `access_token`) và vi phạm Principle X (không tạo lớp tương thích dư thừa).

### Quyết định 3: Ngăn race condition giữa background polling (`CapacityContext`) và luồng Login
- **Vấn đề hiện tại**:
  - `CapacityProvider` trong `frontend/src/App.tsx` được mount bao ngoài `AppContent` và gọi `/meetings/capacity/forecast` ngay khi mở trang `/login` (và lặp lại mỗi 30 giây).
  - Nếu người dùng nhấn đăng nhập đúng lúc một request nền 401 đang chạy `/auth/refresh` (`isRefreshing = true`), `getMe()` sau login có thể bị đưa vào `failedQueue` và bị reject chung với phiên rỗng trước đó.
- **Decision**:
  - Trong `CapacityContext.tsx`, chỉ kích hoạt `fetchCapacity()` và `setInterval` khi `isAuthenticated === true` (đọc từ `useAuth()`).
  - Trong `axiosInstance.ts`, đảm bảo mọi request đến `/auth/me` khi đang ở `/login` hoặc ngay sau `login()` không bị kẹt bởi `isRefreshing` cũ, và chuẩn hóa điều kiện kiểm tra trang login về `/login` sau khi bỏ `/manage`.
- **Rationale**: Giảm request thừa trên trang đăng nhập và loại bỏ race condition với `isRefreshing` / `failedQueue`.
- **Alternatives considered**:
  - *Cho phép `/meetings/capacity/forecast` public ở backend*: Bị loại bỏ vì không cần thiết lộ thông tin vận hành phòng họp cho người chưa đăng nhập, và không giải quyết gốc vấn đề polling khi chưa auth.

## 2. Loại bỏ hoàn toàn `basename = '/manage'`

- **Vị trí hiện hữu**:
  1. `frontend/src/App.tsx` (dòng 95-98): tính `basename` dựa trên `window.location.pathname.startsWith('/manage')`.
  2. `frontend/src/services/axiosInstance.ts` (dòng 6-8): đổi baseURL sang `/manage/api/v1` khi path bắt đầu bằng `/manage`.
  3. `frontend/nginx.conf` (dòng 53-76): khối `location /manage/api/` và `location /manage/`.
- **Decision**: Xóa bỏ toàn bộ 3 đoạn xử lý `/manage` trên, đưa `BrowserRouter` về mặc định (`/`), `getApiBaseUrl()` chỉ xét `import.meta.env.VITE_API_URL || '/api/v1'`, và Nginx chỉ phục vụ `/` và `/api/`.
- **Rationale**: Theo yêu cầu trực tiếp của người dùng và Principle X (Zero Redundant Backward Compatibility).
- **Alternatives considered**: Giữ redirect 301 từ `/manage/*` về `/*` trong Nginx? Không cần duy trì định tuyến song song trong app; nếu cần tránh 404 bookmark cũ có thể không cần hoặc xử lý gọn ở Nginx, nhưng trong phạm vi spec yêu cầu bỏ hoàn toàn cơ chế `/manage`.

## 3. Phân tách rõ 2 môi trường `dev` và `prod`

- **Hiện trạng & vấn đề**:
  - Chỉ có 1 tệp `.env` duy nhất trộn lẫn `ENVIRONMENT=local`, `COOKIE_DOMAIN=.dutai.io.vn` (giá trị prod), `VITE_API_URL=http://localhost:8001/api/v1` (giá trị dev).
  - `docker-compose.yml` đọc `env_file: .env`, ghi đè `ENVIRONMENT=production` cho backend nhưng vẫn truyền `VITE_API_URL=${VITE_API_URL:-http://localhost:8000}` vào build frontend -> nếu không cẩn thận, bản build prod trỏ về `localhost`.
  - `.gitignore` mới ignore `.env`, `.env.local`, `.env.*.local` chứ chưa ignore `.env.dev` và `.env.prod`.
- **Decision**:
  1. **Tách tệp biến môi trường**:
     - Tạo cặp template chuẩn `.env.dev.example` và `.env.prod.example` (thay/bổ sung rõ ràng cho `.env.template`), tương ứng với `.env.dev` (dev cục bộ) và `.env.prod` (triển khai production).
     - Cập nhật `.gitignore` bổ sung `.env.dev`, `.env.prod`, `.env.dev.*`, `.env.prod.*` (nhưng giữ `!.env.*.example`).
  2. **Backend (`backend/app/core/config.py`)**:
     - Hỗ trợ chọn env file qua biến `ENV_FILE` (mặc định: nếu `APP_ENV=prod` hoặc `ENVIRONMENT=production` ưu tiên `.env.prod` nếu tồn tại, `dev` ưu tiên `.env.dev`, fallback `.env`).
     - Thêm `effective_cookie_domain`: chỉ trả về `COOKIE_DOMAIN` khi `ENVIRONMENT == "production"` (trả `None` ở `local`/`dev`).
     - `is_cookie_secure`: `True` ở `production` (khi `COOKIE_SECURE` không override), `False` ở `local`/`dev`.
  3. **Frontend (`frontend/vite.config.ts`, `frontend/package.json`)**:
     - Giữ `envDir: '../'`, bổ sung `server.proxy` cho `/api` -> `http://localhost:8001` (hoặc `VITE_PROXY_TARGET`) để khi dev local dùng `VITE_API_URL=/api/v1` có thể chạy **same-origin cookie** mà không vướng cross-origin cookie giữa port `5173` và `8001`.
     - Thêm script rõ ràng trong `frontend/package.json` nếu cần (`dev` dùng `--mode dev`, `build:prod` dùng `--mode prod`).
  4. **Docker Compose (`docker-compose.yml`, `docker-compose.dev.yml`, `docker-compose.prod.yml` hoặc profile rõ ràng)**:
     - Tách cấu hình khởi chạy dev và prod rõ ràng:
       - `docker-compose.prod.yml` (hoặc `docker-compose.yml` chuẩn prod dùng `--env-file .env.prod` / `env_file: .env.prod`): `ENVIRONMENT=production`, `VITE_API_URL=/api/v1`, Nginx phục vụ `/api/` -> `backend:8000/api/`.
       - `docker-compose.dev.yml` (hoặc hướng dẫn chạy local dev với Postgres/Redis Docker + uvicorn/vite dev): dùng `.env.dev`, `ENVIRONMENT=local`, `COOKIE_DOMAIN=`, `COOKIE_SECURE=false`.
- **Rationale**: Tách biệt hoàn toàn ranh giới `dev` vs `prod`, ngăn cấu hình prod làm hỏng cookie dev và ngăn URL dev lọt vào bundle prod.
- **Alternatives considered**:
  - *Giữ một `.env` chung và viết nhiều `if/else` theo hostname trong runtime*: Bị loại bỏ vì dễ sai sót khi build static frontend (`VITE_API_URL` được bake lúc build time) và không tách được database/credentials giữa dev và prod.
