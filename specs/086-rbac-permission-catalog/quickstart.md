# Hướng dẫn Kiểm chứng Nhanh (Quickstart): Chuẩn hóa Hệ thống Phân quyền

**Tính năng**: `086-rbac-permission-catalog`

## Điều kiện tiên quyết

- PostgreSQL đang chạy tại `127.0.0.1:5444` (đặt `POSTGRES_SERVER=127.0.0.1` khi chạy cục bộ).
- Môi trường ảo Backend tại `backend/.venv` và `frontend/node_modules` đã cài đặt.

## 1. Chạy Migration & Lệnh Đồng bộ Quyền

```bash
cd backend
POSTGRES_SERVER=127.0.0.1 .venv/bin/alembic upgrade head
POSTGRES_SERVER=127.0.0.1 .venv/bin/python -m app.rbac.cli sync-permissions
# Chạy lại lần 2 để xác minh tính idempotent (created=0, deleted=0)
POSTGRES_SERVER=127.0.0.1 .venv/bin/python -m app.rbac.cli sync-permissions
```

**Kết quả kỳ vọng**:
- Bảng `roles` có 2 cột `is_system`, `is_superuser`.
- Vai trò `superadmin`/`admin` mang `is_system=true, is_superuser=true`; `teammate` mang `is_system=true, is_superuser=false`.
- Bảng `permissions` khớp 100% danh mục trong `app/core/permissions.py`.

## 2. Kiểm tra Kiến trúc, Linter & Kiểu tĩnh

```bash
cd backend
.venv/bin/ruff check app/ tests/
.venv/bin/ty check app/
.venv/bin/pytest tests/architecture/ tests/unit/architecture/ -v
```

**Kết quả kỳ vọng**:
- `0` lỗi `ruff`, `0` lỗi `ty`, `0` vi phạm `tach.toml`.
- `0` lần xuất hiện `has_any_role`, `.is_manager`, hay `_is_admin` kiểm tra tên role cứng trên `backend/app/`.

## 3. Chạy Bộ Kiểm thử Tích hợp (PostgreSQL thật)

```bash
cd backend
POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/integration/phase3/ tests/integration/phase4/ tests/integration/phase5/ tests/integration/phase6/ tests/integration/phase7/ tests/integration/rbac/ -v
```

**Kết quả kỳ vọng**:
- Toàn bộ test cũ và test mới cho Permission Catalog Sync, Role CRUD bảo vệ `is_system`/`is_superuser`, và Custom Role thực thi quyền động đều **PASSED**.

## 4. Đồng bộ Hợp đồng API & Build Web Frontend

```bash
cd frontend
npm run generate:api
npx tsc -b
npm run build
```

**Kết quả kỳ vọng**:
- `src/types/api.generated.d.ts` không còn 3 endpoint ghi quyền, có `is_system`/`is_superuser` trên `RoleResponse` và `PUT /api/v1/rbac/roles/{role_id}/permissions`.
- `npx tsc -b` và `npm run build` thành công với `0` lỗi.
