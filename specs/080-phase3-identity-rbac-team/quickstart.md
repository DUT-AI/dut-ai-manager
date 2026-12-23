# Hướng dẫn Kiểm định Nhanh (Quickstart): PHA 3 (`user`, `rbac`, `team`, `auth`)

**Feature**: `080-phase3-identity-rbac-team` | **Date**: 2026-12-16

## 1. Điều kiện tiên quyết
- Cơ sở dữ liệu PostgreSQL đã nâng cấp lên head `053_violation_bonus_ledgers` (`cd backend && .venv/bin/alembic upgrade head`).
- Môi trường Python ảo tại `backend/.venv` đã cài đủ dependencies.

## 2. Kiểm định Hàng rào Kiến trúc & Kiểm tra Tĩnh (Exit Gate 1)
Chạy từ thư mục `backend/`:
```bash
# Kiểm tra biên giới module (0 import chéo nội bộ cho user, rbac, team, auth)
.venv/bin/pytest tests/architecture/ tests/unit/architecture/ -v

# Kiểm tra lint (DTZ, ASYNC, UP, import rules)
.venv/bin/ruff check app/core app/shared app/worker app/main.py app/user app/rbac app/team app/auth tests/integration/phase3

# Kiểm tra kiểu tĩnh (type safety)
.venv/bin/ty check app/core/deps.py app/user app/rbac app/team app/auth app/worker
```

## 3. Kiểm định Tích hợp Full Async trên PostgreSQL thật (Exit Gate 2)
```bash
cd backend
.venv/bin/pytest tests/integration/phase2/ tests/integration/phase3/ -v
```
Các kịch bản bắt buộc phải xanh 100%:
1. **User CRUD + Import + Outbox**: Tạo user mới $\rightarrow$ kiểm tra `outbox_events` có `UserRegisteredEvent` $\rightarrow$ chạy Worker relay $\rightarrow$ tài khoản `auth` và vai trò mặc định `rbac` được khởi tạo tự động, đồng thời sinh `AccountCreatedEvent`.
2. **RBAC + API Key**: Tạo vai trò + quyền hạn + API key $\rightarrow$ gọi endpoint bảo vệ bằng `X-API-Key` / `Bearer sk-...` $\rightarrow$ xác nhận `AuthPrincipal` có đúng quyền, và bị chặn 401 sau khi thu hồi API key.
3. **Auth Lifecycle**: Đăng nhập bằng mật khẩu tạm $\rightarrow$ gọi `GET /api/v1/auth/me` $\rightarrow$ làm mới token `POST /api/v1/auth/refresh` $\rightarrow$ đổi mật khẩu $\rightarrow$ quên mật khẩu (kiểm tra `PasswordResetRequestedEvent` vào Outbox) $\rightarrow$ vô hiệu hóa user và xác nhận bị từ chối 401.
4. **Team Management**: Tạo nhóm với thành viên hợp lệ $\rightarrow$ kiểm tra `GET /api/v1/teams` trả về thông tin thành viên qua `UserQueryPort` $\rightarrow$ cập nhật thành viên $\rightarrow$ kiểm tra `TeamQueryPort.get_user_team_ids`.
5. **Security & Redaction**: Xác nhận không rò rỉ `password`, `token`, `api_key` trong log/response khi phát sinh lỗi xác thực.
