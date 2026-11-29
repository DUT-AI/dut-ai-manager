---
description: "Danh sách tác vụ triển khai cho tính năng 074-fix-login-redirect"
---

# Tasks: Khắc phục lỗi đăng nhập không chuyển hướng, bỏ `/manage` và tách môi trường Prod/Dev

**Input**: Design documents from `/specs/074-fix-login-redirect/`
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/auth-env-contracts.md`, `quickstart.md`

**Organization**: Các tác vụ được nhóm theo từng User Story trong `spec.md` để có thể triển khai và kiểm thử độc lập từng phần.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác file, không phụ thuộc tác vụ chưa xong)
- **[Story]**: Nhãn User Story tương ứng (`[US1]`, `[US2]`, `[US3]`, `[US4]`)
- Mỗi task đều ghi rõ đường dẫn file cụ thể.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Bảo vệ các tệp cấu hình môi trường mới trước khi tạo và chuẩn hóa cấu trúc template.

- [X] T001 Cập nhật danh sách bỏ qua `.env.dev`, `.env.prod`, `.env.dev.*`, `.env.prod.*` (giữ `!.env.*.example`) trong `.gitignore`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Thiết lập cấu hình lõi phân tách môi trường ở tầng settings để mọi User Story dùng chung.

**⚠️ CRITICAL**: Cần hoàn thành trước khi chỉnh cookie policy và khởi chạy theo môi trường ở các story.

- [X] T002 Bổ sung chọn tệp biến môi trường qua `ENV_FILE` / `APP_ENV` (`.env.prod` cho prod, `.env.dev` cho dev, fallback `.env`) và thuộc tính `effective_cookie_domain` (chỉ trả về `COOKIE_DOMAIN` khi `ENVIRONMENT == "production"`, trả `None` ở `local`/`dev`) trong `backend/app/core/config.py`
- [X] T003 [P] Cập nhật unit test xác nhận `effective_cookie_domain`, `is_cookie_secure` (`True` ở `production`, `False` ở `local`) và chọn database theo `ENVIRONMENT` trong `backend/tests/unit/auth/test_auth_config.py`

**Checkpoint**: Foundation cấu hình môi trường & chính sách cookie đã sẵn sàng cho các User Story.

---

## Phase 3: User Story 1 - Chuyển hướng đáng tin cậy sau khi đăng nhập thành công (Priority: P1) 🎯 MVP

**Goal**: Đảm bảo khi người dùng nhập đúng email/mật khẩu và phiên hợp lệ, `AuthContext` nạp thành công `UserResponse`, `LoginPage` chỉ báo thành công sau khi có `user` và điều hướng ngay sang `/dashboard`; backend phát cookie sạch không trùng lặp.

**Independent Test**: Chạy luồng login thành công trên Playwright E2E và API test `/auth/login` -> `/auth/me`, xác nhận điều hướng ngay sang `/dashboard` và không trùng cookie `access_token`.

### Implementation for User Story 1

- [X] T004 [P] [US1] Sửa `fetchUser()` trả về `Promise<UserResponse | null>` và `login()` gọi `resetSessionExpiredState()` rồi ném `Error` fail-fast nếu `fetchUser()` trả `null` trong `frontend/src/features/auth/context/AuthContext.tsx`
- [X] T005 [P] [US1] Cập nhật `_set_auth_cookies` sử dụng `settings.effective_cookie_domain` (thay vì `settings.COOKIE_DOMAIN` trực tiếp) và gửi `delete_cookie` cho bản host-only cũ (`path="/"`) khi có `effective_cookie_domain` trong `backend/app/auth/controller.py`
- [X] T006 [US1] Cập nhật `onFinish` chỉ gọi `message.success` và `navigate('/dashboard', { replace: true })` sau khi `await login()` thành công (không phụ thuộc callback rỗng) trong `frontend/src/features/auth/pages/LoginPage.tsx` (depends on T004)
- [X] T007 [P] [US1] Bổ sung test kiểm tra `_set_auth_cookies` theo `ENVIRONMENT=local` vs `ENVIRONMENT=production` (bao gồm xóa host-only cookie cũ) trong `backend/tests/api/auth/test_auth_api.py`
- [X] T008 [US1] Viết E2E test kịch bản login đúng tài khoản/mật khẩu + `GET /auth/me` 200 -> hiển thị thông báo thành công và chuyển hướng sang `/dashboard` trong `frontend/e2e/auth-login-redirect.spec.ts` (depends on T006)

**Checkpoint**: User Story 1 hoàn chỉnh và kiểm thử độc lập được (MVP).

---

## Phase 4: User Story 2 - Thông báo chính xác khi xác minh phiên sau đăng nhập thất bại (Priority: P1)

**Goal**: Ngăn tuyệt đối thông báo "Login successful!" giả khi `GET /auth/me` thất bại; loại bỏ polling nền `/meetings/capacity/forecast` khi chưa đăng nhập để không gây race condition 401/refresh trên trang `/login`.

**Independent Test**: Mô phỏng `POST /auth/login` 200 nhưng `GET /auth/me` trả 401 hoặc lỗi mạng trên Playwright; xác nhận không có toast thành công, hiển thị lỗi rõ ràng, giữ ở `/login` và không gọi `/meetings/capacity/forecast` trước khi login.

### Implementation for User Story 2

- [X] T009 [P] [US2] Cập nhật `CapacityProvider` đọc `isAuthenticated` từ `useAuth()` và chỉ gọi `fetchCapacity()` / thiết lập `setInterval` khi `isAuthenticated === true` trong `frontend/src/context/CapacityContext.tsx`
- [X] T010 [US2] Hoàn thiện nhánh `catch` và thông báo lỗi tường minh trong `onFinish` khi `login()` thất bại ở bước xác minh phiên (`GET /auth/me` lỗi hoặc cookie bị từ chối) trong `frontend/src/features/auth/pages/LoginPage.tsx` (depends on T004, T006)
- [X] T011 [US2] Bảo đảm `resetSessionExpiredState()` và logic hàng đợi `isRefreshing` trong interceptor 401 không để request `/auth/me` sau khi đăng nhập bị kẹt vào phiên lỗi cũ trong `frontend/src/services/axiosInstance.ts`
- [X] T012 [US2] Bổ sung E2E test kịch bản `POST /auth/login` 200 nhưng `GET /auth/me` 401 (không toast thành công, hiện thông báo lỗi, đứng ở `/login`) và kiểm tra không gọi `/meetings/capacity/forecast` khi chưa đăng nhập trong `frontend/e2e/auth-login-redirect.spec.ts` (depends on T009, T010, T011)

**Checkpoint**: Không còn trường hợp báo thành công giả hay nhiễu polling nền ở `/login`.

---

## Phase 5: User Story 3 - Tách biệt rõ ràng cấu hình hai môi trường Dev và Prod (Priority: P1)

**Goal**: Tách hoàn toàn tệp cấu hình, cơ chế proxy dev, và cấu hình Docker Compose giữa `dev` và `prod` để thông số `prod` (`COOKIE_DOMAIN=.dutai.io.vn`, `COOKIE_SECURE=true`) và `dev` (`localhost`) không bao giờ trộn lẫn.

**Independent Test**: Kiểm tra build/run script và cấu hình env tách biệt của `dev` và `prod`; xác nhận `dev` chạy với `ENVIRONMENT=local` + host-only cookie qua proxy `/api`, còn `prod` dựng qua `docker-compose.yml` dùng `.env.prod` + `VITE_API_URL=/api/v1`.

### Implementation for User Story 3

- [X] T013 [P] [US3] Tạo tệp mẫu biến môi trường cho môi trường phát triển (`ENVIRONMENT=local`, `COOKIE_DOMAIN=`, `COOKIE_SECURE=false`, `VITE_API_URL=/api/v1`, `FRONTEND_HOST=http://localhost:5173`) tại `.env.dev.example`
- [X] T014 [P] [US3] Tạo tệp mẫu biến môi trường cho môi trường vận hành (`ENVIRONMENT=production`, `COOKIE_DOMAIN=.dutai.io.vn`, `COOKIE_SECURE=true`, `VITE_API_URL=/api/v1`, `FRONTEND_HOST=https://manage.dutai.io.vn`) tại `.env.prod.example`
- [X] T015 [P] [US3] Cấu hình `server.proxy` cho `/api` trỏ tới backend local (`VITE_PROXY_TARGET` mặc định `http://localhost:8001`) để dev chạy same-origin cookie trong `frontend/vite.config.ts`
- [X] T016 [P] [US3] Bổ sung script `dev` (`vite --mode dev`) và `build:prod` (`tsc -b && vite build --mode prod`) trong `frontend/package.json`
- [X] T017 [US3] Cập nhật cấu hình sản phẩm đọc từ `.env.prod` (không fallback `VITE_API_URL` sang `localhost`) trong `docker-compose.yml` và tạo cấu hình phát triển dùng `.env.dev` (Postgres/Redis/dev services) tại `docker-compose.dev.yml` (depends on T013, T014)

**Checkpoint**: Hai môi trường `dev` và `prod` tách biệt hoàn toàn từ env template, Vite mode đến Docker Compose.

---

## Phase 6: User Story 4 - Thống nhất định tuyến ở đường dẫn gốc và đăng xuất sạch sẽ (Priority: P2)

**Goal**: Bỏ hoàn toàn `basename = '/manage'` và mọi nhánh `/manage` trên web app và Nginx; đảm bảo `/auth/logout` xóa sạch cả cookie domain-scoped lẫn cookie host-only.

**Independent Test**: Kiểm tra toàn bộ đường dẫn `/login`, `/dashboard` hoạt động ở `/` không còn tham chiếu `/manage`, interceptor 401 chuyển hướng về `/login`, và `POST /auth/logout` xóa cả cookie host-only lẫn domain cookie.

### Implementation for User Story 4

- [X] T018 [P] [US4] Xóa logic tính `basename` với `/manage` và dùng `<BrowserRouter>` mặc định tại đường dẫn gốc `/` trong `frontend/src/App.tsx`
- [X] T019 [P] [US4] Xóa nhánh `window.location.pathname.startsWith('/manage')` khỏi `getApiBaseUrl()` và chuẩn hóa kiểm tra/điều hướng `/login` trong `frontend/src/services/axiosInstance.ts`
- [X] T020 [P] [US4] Xóa các khối `location /manage/api/` và `location /manage/` khỏi cấu hình reverse proxy và SPA fallback trong `frontend/nginx.conf`
- [X] T021 [P] [US4] Cập nhật `_clear_auth_cookies` xóa cả cookie theo `settings.effective_cookie_domain` lẫn cookie host-only (`path="/"`) khi logout trong `backend/app/auth/controller.py` (depends on T005)
- [X] T022 [US4] Bổ sung API test kiểm tra `POST /auth/logout` gửi đầy đủ `Set-Cookie` xóa ở cả domain scope và host-only scope trong `backend/tests/api/auth/test_auth_api.py` (depends on T021)

**Checkpoint**: Ứng dụng thống nhất tại đường dẫn gốc `/` và quy trình đăng nhập - đăng xuất sạch cookie trên mọi scope.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Kiểm tra chất lượng mã nguồn, rà soát không còn sót `/manage` và xác thực theo `quickstart.md`.

- [X] T023 [P] Cập nhật hoặc thay thế nội dung hướng dẫn phân tách `.env.dev` / `.env.prod` trong `.env.template` (hoặc ghi chú trỏ tới `.env.dev.example` và `.env.prod.example`)
- [X] T024 Rà soát toàn bộ `frontend/src/`, `frontend/nginx.conf`, `backend/app/` đảm bảo không còn nhánh logic `/manage` và chạy `uv run ruff check` + `uv run pytest tests/unit/auth tests/api/auth` tại `backend/`
- [X] T025 Chạy `npm run lint`, `npx tsc -b` và `npx playwright test e2e/auth-login-redirect.spec.ts` tại `frontend/` cùng kiểm tra đối chiếu các bước trong `specs/074-fix-login-redirect/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Chạy ngay lập tức (`T001`).
- **Foundational (Phase 2)**: Phụ thuộc `T001` — hoàn thành `T002`, `T003` trước khi làm cookie policy & env split.
- **User Story 1 (Phase 3 - P1 🎯 MVP)**: Phụ thuộc Phase 2 (`T002`). Có thể chạy song song phần frontend (`T004` -> `T006`) và backend (`T005` -> `T007`).
- **User Story 2 (Phase 4 - P1)**: Phụ thuộc `T004`, `T006` của US1 cho luồng `LoginPage`; `T009` và `T011` có thể làm song song ngay.
- **User Story 3 (Phase 5 - P1)**: Phụ thuộc Phase 1 & 2 (`T001`, `T002`); các task tạo template/Vite (`T013`–`T016`) chạy song song hoàn toàn.
- **User Story 4 (Phase 6 - P2)**: `T018`, `T020` chạy song song độc lập; `T019` nên đồng bộ với `T011` trên cùng file `axiosInstance.ts`; `T021` phụ thuộc `T005`.
- **Polish (Phase 7)**: Chạy sau khi hoàn tất Phases 3–6.

### Parallel Opportunities

- **Trong Phase 3 (US1)**: `T004` (`AuthContext.tsx`) và `T005` (`controller.py`) chạy song song; `T007` chạy sau `T005`, `T006` chạy sau `T004`.
- **Trong Phase 4 (US2)**: `T009` (`CapacityContext.tsx`) và `T011` (`axiosInstance.ts`) chạy song song.
- **Trong Phase 5 (US3)**: `T013`, `T014`, `T015`, `T016` chạy song song toàn bộ trước khi chốt `T017`.
- **Trong Phase 6 (US4)**: `T018` (`App.tsx`), `T019` (`axiosInstance.ts`), `T020` (`nginx.conf`) chạy song song.

### Parallel Example: User Story 1 & User Story 3

```bash
# Song song trong Phase 3 (US1):
Task: "T004 [P] [US1] Sửa fetchUser() & login() trong frontend/src/features/auth/context/AuthContext.tsx"
Task: "T005 [P] [US1] Cập nhật _set_auth_cookies trong backend/app/auth/controller.py"

# Song song trong Phase 5 (US3):
Task: "T013 [P] [US3] Tạo .env.dev.example"
Task: "T014 [P] [US3] Tạo .env.prod.example"
Task: "T015 [P] [US3] Cấu hình Vite dev proxy trong frontend/vite.config.ts"
Task: "T016 [P] [US3] Bổ sung script mode dev/prod trong frontend/package.json"
```

---

## Implementation Strategy

### MVP First (User Story 1 + User Story 2)

1. Hoàn thành Phase 1 (`T001`) + Phase 2 (`T002`–`T003`).
2. Triển khai Phase 3 (`US1`) + Phase 4 (`US2`) để sửa dứt điểm lỗi login thành công giả và race condition trên `/login`.
3. **STOP and VALIDATE**: Chạy backend auth tests & Playwright E2E để xác minh luồng login.

### Incremental Delivery

1. Sau MVP, triển khai Phase 5 (`US3`) để tách biệt hoàn toàn cấu hình `dev` và `prod`.
2. Tiếp tục Phase 6 (`US4`) để gỡ bỏ toàn bộ `/manage` và dọn cookie khi logout.
3. Chốt Phase 7 (`T023`–`T025`) kiểm tra lint, typecheck, test toàn phần.
