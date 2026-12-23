# Mô hình Dữ liệu (Phase 1): Chuẩn hóa Hệ thống Phân quyền

**Tính năng**: `086-rbac-permission-catalog`  
**Ngày**: 2026-12-19

## 1. Biến đổi Lược đồ Cơ sở dữ liệu (Alembic `054_rbac_role_flags`)

### Bảng `roles` (Cập nhật)

| Cột | Kiểu SQL | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | PK, Auto-increment | Định danh vai trò |
| `name` | `VARCHAR(255)` | `UNIQUE`, `NOT NULL`, Index | Tên/mã định danh vai trò |
| `description` | `VARCHAR(255)` | `NULL` | Mô tả vai trò |
| `is_system` | `BOOLEAN` | `NOT NULL`, `DEFAULT false` | **MỚI**: Khóa bảo vệ vòng đời (cấm xóa & cấm đổi `name`) |
| `is_superuser` | `BOOLEAN` | `NOT NULL`, `DEFAULT false` | **MỚI**: Bypass mọi kiểm tra quyền trên `AuthPrincipal` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm tạo (UTC) |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm cập nhật (UTC) |

### Bảng `permissions` (Giữ cấu trúc, đổi quyền sở hữu sang Code-first Sync)

| Cột | Kiểu SQL | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | PK, Auto-increment | Định danh quyền |
| `name` | `VARCHAR(100)` | `UNIQUE`, `NOT NULL`, Index | Mã quyền chuẩn `resource:action` |
| `resource` | `VARCHAR(100)` | `NOT NULL`, Index | Phân hệ sở hữu (dùng để nhóm trên UI) |
| `action` | `VARCHAR(50)` | `NOT NULL` | Hành động (`read`, `create`, `update`, `delete`, `manage`, `read_all`, ...) |
| `description` | `VARCHAR(255)` | `NULL` | Mô tả tiếng Việt hiển thị trên UI |

### Bảng `role_permissions` & `user_roles` (Giữ nguyên)
- Khi CLI đồng bộ xóa quyền lỗi thời không còn trong Catalog, các bản ghi `role_permissions` tham chiếu tới `permission_id` đó sẽ được xóa trước (hoặc cascade) trong cùng transaction.

## 2. Aggregate Roots & Value Objects

### `Role` (`app/rbac/domain/entity.py`)
- Thuộc tính mới:
  - `is_system: bool = False`
  - `is_superuser: bool = False`
- Quy tắc bất biến (Domain Invariants):
  - `Role.create(...)`: Luôn khởi tạo `is_system=False, is_superuser=False` (không nhận tham số `is_superuser` từ API CRUD).
  - `role.update_info(name=..., description=...)`: Nếu `self.is_system` và `name` mới khác `self.name` (case-insensitive) $\rightarrow$ raise `BusinessRuleViolationError("Không thể đổi tên vai trò mặc định của hệ thống")`.
  - `role.ensure_deletable()`: Nếu `self.is_system` $\rightarrow$ raise `BusinessRuleViolationError("Không thể xóa vai trò mặc định của hệ thống")`.
  - `role.replace_permissions(permission_ids: set[int])`: Thay thế trọn bộ tập `permission_ids` của vai trò.

### `AuthPrincipal` (`app/core/principal.py`)
- Thuộc tính:
  - `actor_id: int | None = None`
  - `actor_type: PrincipalType`
  - `name: str`
  - `email: str | None = None`
  - `timezone: str = "Asia/Ho_Chi_Minh"`
  - `is_superuser: bool = False` *(MỚI)*
  - `role_names: list[str] = Field(default_factory=list)` *(Chỉ dùng hiển thị)*
  - `permissions: frozenset[str] = Field(default_factory=frozenset)`
- Phương thức:
  - `has_permission(permission: str | StrEnum) -> bool`
  - `has_any_permission(*permissions: str | StrEnum) -> bool`
  - `has_all_permissions(*permissions: str | StrEnum) -> bool`
  - `can_access_user_resource(owner_user_id: int, *, manage_permission: str | StrEnum) -> bool`
  - `require_user_resource_access(owner_user_id: int, *, manage_permission: str | StrEnum, message: str = ...) -> None`
- Loại bỏ hoàn toàn: `_MANAGER_ROLES`, `is_manager`, `has_any_role`.

### `ActorAuthorizationDto` & `ApiKeyPrincipalDto` (`app/rbac/contracts.py`)
- Bổ sung `is_superuser: bool = False` (tính bằng `any(role.is_superuser for role in roles)`).

## 3. Danh mục Quyền Chuẩn (Permission Catalog)

| Phân hệ (`resource`) | Các mã quyền (`name`) | Ghi chú phạm vi |
| :--- | :--- | :--- |
| `account` | `account:create`, `account:read`, `account:update`, `account:delete` | Quản lý tài khoản đăng nhập |
| `role` | `role:create`, `role:read`, `role:update`, `role:delete` | Quản lý vai trò & đọc danh mục quyền |
| `user` | `user:create`, `user:read`, `user:update`, `user:delete` | Quản lý hồ sơ thành viên |
| `team` | `team:create`, `team:read`, `team:update`, `team:delete` | Quản lý đội nhóm |
| `team_member` | `team_member:create`, `team_member:read`, `team_member:update`, `team_member:delete` | Quản lý thành viên đội nhóm |
| `meeting` | `meeting:create`, `meeting:read`, `meeting:update`, `meeting:delete`, `meeting:check_in`, `meeting:manage` | `meeting:manage` quản lý toàn bộ buổi họp & đánh giá |
| `homework` | `homework:create`, `homework:read`, `homework:update`, `homework:delete`, `homework:manage` | `homework:manage` quản lý & chấm/xem bài tất cả thành viên |
| `duty` | `duty:create`, `duty:read`, `duty:update`, `duty:delete`, `duty:submit`, `duty:manage` | `duty:manage` nộp hộ, quản lý toàn bộ lịch trực |
| `permission_request` | `permission_request:create`, `permission_request:read`, `permission_request:update`, `permission_request:delete`, `permission_request:read_all`, `permission_request:manage` | `read_all` xem đơn người khác; `manage` duyệt/từ chối/hủy hộ |
| `violation` | `violation:create`, `violation:read`, `violation:update`, `violation:delete`, `violation:read_all` | `read_all` xem danh sách vi phạm toàn bộ thành viên |
| `bonus_point` | `bonus_point:create`, `bonus_point:read`, `bonus_point:update`, `bonus_point:delete`, `bonus_point:read_all` | `read_all` xem điểm thưởng toàn bộ thành viên |
| `billing` | `billing:create`, `billing:read`, `billing:update`, `billing:delete`, `billing:my_invoices`, `billing:read_all` | `read_all` xem hóa đơn của tất cả thành viên |
| `expense` | `expense:create`, `expense:read`, `expense:update`, `expense:delete`, `expense:read_all` | `read_all` xem chi tiêu toàn CLB |
| `report` | `report:read_all` | Xem báo cáo tổng hợp & báo cáo của thành viên khác |
