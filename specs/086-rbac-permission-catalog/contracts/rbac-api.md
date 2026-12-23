# Hợp đồng Giao diện & CLI (Phase 1): RBAC Permission Catalog & Dynamic Roles

**Tính năng**: `086-rbac-permission-catalog`

## 1. REST API Contracts (`/api/v1/rbac`)

### 1.1. Danh mục Quyền (Read-only)

- **`GET /api/v1/rbac/permissions`** *(Require `role:read`)*
  - Trả về `ApiResponse[list[PermissionResponse]]` đã sắp xếp ổn định theo `(resource ASC, action ASC)`.
  - `PermissionResponse`:
    ```json
    {
      "id": 1,
      "name": "duty:manage",
      "description": "Quản lý toàn bộ lịch trực nhật và nộp hộ minh chứng",
      "resource": "duty",
      "action": "manage",
      "created_at": "2026-12-19T08:00:00Z",
      "updated_at": "2026-12-19T08:00:00Z"
    }
    ```
- **Gỡ bỏ hoàn toàn**:
  - `POST /api/v1/rbac/permissions`
  - `PUT /api/v1/rbac/permissions/{permission_id}`
  - `DELETE /api/v1/rbac/permissions/{permission_id}`

### 1.2. Quản lý Vai trò (Dynamic Role CRUD)

- **`GET /api/v1/rbac/roles`** *(Require `role:read`)*
- **`GET /api/v1/rbac/roles/{role_id}`** *(Require `role:read`)*
  - `RoleResponse` bổ sung 2 trường mới:
    ```json
    {
      "id": 1,
      "name": "superadmin",
      "description": "Quản trị viên tối cao",
      "is_system": true,
      "is_superuser": true,
      "permissions": [],
      "created_at": "2026-12-19T08:00:00Z",
      "updated_at": "2026-12-19T08:00:00Z"
    }
    ```
- **`POST /api/v1/rbac/roles`** *(Require `role:create`)*
  - Request `RoleCreate`: `{ "name": "ban_truc_nhat", "description": "Ban trực nhật" }` (không nhận `is_system` / `is_superuser`; luôn tạo với `false`/`false`).
- **`PUT /api/v1/rbac/roles/{role_id}`** *(Require `role:update`)*
  - Request `RoleUpdate`: `{ "name"?: string, "description"?: string }`.
  - Nếu `role.is_system == true` và `name` thay đổi $\rightarrow$ HTTP `400` (`BusinessRuleViolationError`).
- **`DELETE /api/v1/rbac/roles/{role_id}`** *(Require `role:delete`)*
  - Nếu `role.is_system == true` $\rightarrow$ HTTP `400` (`BusinessRuleViolationError`: không được xóa vai trò hệ thống).
  - Nếu vai trò đang được gán cho user hoặc API Key $\rightarrow$ HTTP `409` (`ResourceConflictError`).
- **`PUT /api/v1/rbac/roles/{role_id}/permissions`** *(MỚI — Require `role:update`)*
  - Request `RolePermissionsUpdate`: `{ "permission_ids": [1, 2, 5] }`.
  - Thay thế trọn bộ danh sách quyền của vai trò trong một transaction nguyên tử.
  - Validate toàn bộ `permission_ids` tồn tại trong DB; nếu thiếu ID $\rightarrow$ HTTP `400` (`ValidationDomainError`).
  - Trả về `ApiResponse[RoleResponse]`.
- Giữ nguyên các endpoint hiện có: `POST/DELETE /rbac/roles/{role_id}/permissions/{permission_id}`, `GET/PUT /rbac/users/{user_id}/roles`, và quản lý API Key theo Role.

## 2. CLI Đồng bộ Quyền & Docker Entrypoint

- **Lệnh CLI**:
  ```bash
  python -m app.rbac.cli sync-permissions
  ```
- **Hành vi**:
  - Lấy PostgreSQL Advisory Lock (transaction-level) để an toàn khi nhiều container khởi động song song.
  - Upsert toàn bộ quyền từ `get_permission_catalog()`.
  - Xóa các quyền cũ không còn trong Catalog (kèm xóa liên kết `role_permissions` tương ứng).
  - Đảm bảo vai trò `superadmin` (`is_system=True, is_superuser=True`) và `teammate` (`is_system=True, is_superuser=False`) tồn tại đúng cờ.
  - Exit code `0` khi thành công, in log tóm tắt (`created`, `updated`, `deleted`, `system_roles_ensured`).
- **Docker Entrypoint** (`backend/entrypoint.sh`):
  ```sh
  #!/bin/sh
  set -e
  alembic upgrade head
  python -m app.rbac.cli sync-permissions
  exec "$@"
  ```
