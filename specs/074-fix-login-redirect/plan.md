# Implementation Plan: Khắc phục lỗi đăng nhập không chuyển hướng, bỏ `/manage` và tách biệt môi trường Prod/Dev

**Branch**: `074-fix-login-redirect` | **Date**: 2026-11-29 | **Spec**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/074-fix-login-redirect/spec.md)

**Input**: Feature specification from `/specs/074-fix-login-redirect/spec.md`

## Summary

Khắc phục triệt để hiện tượng đăng nhập đúng tài khoản/mật khẩu nhưng chỉ hiện thông báo thành công mà không chuyển hướng sang trang chính, đồng thời loại bỏ hoàn toàn tiền tố `/manage` và tách bạch cấu hình 2 môi trường `dev` và `prod`:

1. **Sửa luồng xác thực trên Frontend**: Ngừng nuốt lỗi trong `AuthContext.fetchUser()`, bắt buộc `login()` trả về kết quả xác minh user hợp lệ (hoặc ném lỗi tường minh); `LoginPage` chỉ báo thành công và điều hướng sang `/dashboard` khi `user` đã thực sự được nạp; tắt polling nền của `CapacityContext` khi chưa đăng nhập để tránh xung đột 401/refresh trên `/login`.
2. **Sửa vòng đời Cookie & tách cấu hình môi trường trên Backend**: Thêm `effective_cookie_domain` trong `Settings` (chỉ áp dụng `COOKIE_DOMAIN` ở môi trường `production`), dọn cookie host-only cũ khi login/refresh/logout trong chế độ parent-domain SSO để tránh trùng lặp cookie `access_token`.
3. **Bỏ hoàn toàn `basename = '/manage'`**: Xóa logic tiền tố `/manage` khỏi `App.tsx`, `axiosInstance.ts` và `frontend/nginx.conf`.
4. **Phân tách môi trường `dev` và `prod`**: Tách tệp biến môi trường (`.env.dev` / `.env.prod` + `.env.*.example`, cập nhật `.gitignore`), cấu hình Vite dev proxy + mode (`vite.config.ts`, `package.json`), hỗ trợ `ENV_FILE` / `APP_ENV` trong `backend/app/core/config.py`, và tách cấu hình Docker Compose cho `dev` và `prod`.

## Technical Context

**Language/Version**: Python 3.12 (Backend), TypeScript 5.9 / React 19 (Frontend)

**Primary Dependencies**: FastAPI 0.128+, Pydantic Settings 2.12+, Dishka 1.9+, Vite 7.2+, React Router 7.11+, Axios 1.13+, Ant Design 6.1+, TanStack Query 5.90+

**Storage**: PostgreSQL 16 (prod DB `POSTGRES_DB` vs dev DB `POSTGRES_DEV_DB`), Redis 7, trình duyệt HTTP-only Cookies (`access_token`, `refresh_token`)

**Testing**: Backend `pytest` + `ruff`; Frontend `eslint` + `tsc -b` + Playwright E2E (`@playwright/test`)

**Target Platform**: Linux Docker containers (Nginx + Uvicorn) cho `prod`; macOS/Linux local dev (Vite dev server + Uvicorn + Postgres/Redis) cho `dev`

**Project Type**: Full-stack Web Application (`backend/` + `frontend/`)

**Performance Goals**: Quá trình xác thực + nạp hồ sơ và chuyển hướng sang `/dashboard` hoàn tất dưới 2 giây (SC-001)

**Constraints**:
- Không phá vỡ hợp đồng API của Zalo Mini App (`zalo-mini-app/dut-manager`) vẫn dùng `TokenResponse` + `Authorization: Bearer`.
- Không để lộ tệp `.env.dev` / `.env.prod` chứa secrets vào git.
- Loại bỏ hoàn toàn nhánh `/manage` (tuân thủ Constitution Principle X).

**Scale/Scope**: Phạm vi tập trung vào module auth, cấu hình môi trường, định tuyến gốc `/` và thiết lập Docker/Vite của web app.

## Constitution Check

*GATE: Đánh giá trước Phase 0 và xác nhận lại sau Phase 1 design.*

| Principle | Trạng thái | Ghi chú |
| :--- | :--- | :--- |
| **I & II. Clean Architecture & Dishka DI** | PASS | Thay đổi backend chỉ nằm ở tầng Presentation/Cookie helpers (`auth/controller.py`) và Configuration (`core/config.py`), không phá vỡ Domain/Application hay DI. |
| **V. API Backward Compatibility** | PASS | Giữ nguyên schema `ApiResponse[TokenResponse]`, `UserReponseMe` và các endpoint `/auth/*` đang dùng chung cho Web & Zalo Mini App. |
| **X. Zero Redundant Backward Compatibility** | PASS | Xóa bỏ hoàn toàn logic `/manage` ở `App.tsx`, `axiosInstance.ts`, `nginx.conf` thay vì giữ nhánh tương thích thừa. |
| **XV. Unified Client Networking & Fail-Fast Session Renewal** | PASS | Dùng `axiosInstance` duy nhất; sửa lỗi nuốt exception ở `AuthContext`; không kích hoạt polling/refresh giả trên trang `/login`; `HttpOnly`, `SameSite=Lax`, `Secure` theo môi trường. |
| **XVI. Single Source of Truth API Contracts** | PASS | Giữ nguyên các kiểu sinh từ OpenAPI (`Schema<...>`) cho `UserResponse` và `TokenResponse`. |
| **Security Rules (`.agent/rules/security.md`)** | PASS | Bổ sung `.env.dev`, `.env.prod` vào `.gitignore` trước khi tạo/dùng; không hardcode secret vào code hay template. |

## Project Structure

### Documentation (this feature)

```text
specs/074-fix-login-redirect/
├── plan.md                              # File này
├── research.md                          # Phase 0: phân tích nguyên nhân & quyết định kỹ thuật
├── data-model.md                        # Phase 1: mô hình cấu hình, trạng thái session & cookie policy
├── quickstart.md                        # Phase 1: kịch bản kiểm chứng unit, E2E và thủ công dev/prod
├── contracts/
│   └── auth-env-contracts.md            # Phase 1: hợp đồng AuthContext, API, env & Docker
└── checklists/
    └── requirements.md                  # Checklist chất lượng spec
```

### Source Code (repository root)

```text
.gitignore                               # Thêm .env.dev, .env.prod (giữ .env.*.example)
.env.dev.example                         # Mẫu biến môi trường cho Dev
.env.prod.example                        # Mẫu biến môi trường cho Prod
docker-compose.yml                       # Cấu hình Prod chuẩn (dùng .env.prod, bỏ giá trị dev mặc định)
docker-compose.dev.yml                   # Cấu hình Dev (Postgres/Redis hoặc dev stack với .env.dev)

backend/
├── app/
│   ├── core/
│   │   └── config.py                    # Hỗ trợ ENV_FILE/APP_ENV và effective_cookie_domain theo ENVIRONMENT
│   └── auth/
│       └── controller.py                # Dùng effective_cookie_domain & dọn cookie host-only cũ khi set/clear
└── tests/
    ├── unit/auth/                       # Unit tests cho Settings cookie domain & auth cookie lifecycle
    └── api/auth/test_auth_api.py        # API tests kiểm tra login/me/logout cookie behavior theo môi trường

frontend/
├── nginx.conf                           # Xóa location /manage/ và /manage/api/
├── vite.config.ts                       # Cấu hình server.proxy /api cho local dev same-origin
├── package.json                         # Script dev/build rõ ràng theo mode nếu cần
├── src/
│   ├── App.tsx                          # Bỏ basename='/manage', xử lý route gốc '/'
│   ├── context/
│   │   └── CapacityContext.tsx          # Chỉ fetch/poll khi isAuthenticated === true
│   ├── services/
│   │   └── axiosInstance.ts             # Bỏ nhánh /manage, chuẩn hóa guard '/login'
│   └── features/auth/
│       ├── context/AuthContext.tsx      # fetchUser() trả về UserResponse | null; login() fail-fast nếu user null
│       └── pages/LoginPage.tsx          # Chỉ toast thành công & navigate('/dashboard') khi login() xác nhận có user
└── e2e/
    └── auth-login-redirect.spec.ts      # Playwright E2E test cho login success, getMe failure, no /manage
```

**Structure Decision**: Giữ nguyên kiến trúc monorepo `backend/` + `frontend/` hiện có của dự án. Mọi thay đổi đều chỉnh sửa trực tiếp trên các module cấu hình, auth và điều hướng hiện hữu, không tạo tầng trừu tượng hay package mới không cần thiết.

## Complexity Tracking

> Không có vi phạm Constitution nào cần giải trình.
