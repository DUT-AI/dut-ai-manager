# Nghiên cứu Kỹ thuật (Phase 0): Chuẩn hóa Hệ thống Phân quyền

**Tính năng**: `086-rbac-permission-catalog`  
**Ngày**: 2026-12-19

## 1. Cấu trúc Danh mục Quyền Code-first (`app/core/permissions.py`)

- **Quyết định**: Giữ các `StrEnum` theo từng phân hệ trong `backend/app/core/permissions.py` (tương thích hoàn toàn với cách import hiện có và kiểu tĩnh `ty`), đồng thời bổ sung `PermissionSpec(NamedTuple)` (`code`, `resource`, `action`, `description`) và hàm `get_permission_catalog() -> tuple[PermissionSpec, ...]` làm Nguồn chân lý duy nhất (SSOT).
- **Quy ước đặt tên phạm vi (Scope Naming)**:
  - Các quyền quản lý/xem toàn bộ tài nguyên được tường minh bằng các hành động rõ nghĩa: `manage` hoặc `read_all` (ví dụ: `duty:manage`, `violation:read_all`, `bonus_point:read_all`, `permission_request:read_all`, `permission_request:manage`, `homework:manage`, `meeting:manage`, `billing:read_all`, `expense:read_all`, `report:read_all`).
  - Xóa bỏ `PermissionPermission` (`permission:create/read/update/delete`) vì danh mục quyền chỉ đọc và được quản trị qua `RolePermission.READ`.
- **Lý do**: Cho phép mỗi Command/Query/Port chỉ cần kiểm tra đúng 1 mã quyền có ngữ nghĩa rõ ràng (thay vì ghép `role in (...) OR perm1 OR perm2`), đồng thời giữ tương thích 100% với `tach.toml` (vì `app.core` là tầng chia sẻ cho mọi module).
- **Phương án khác đã cân nhắc**:
  - Lưu file YAML/JSON ngoài mã nguồn: Bị từ chối vì mất kiểm tra kiểu tĩnh (`ty`), dễ sai chính tả chuỗi mã quyền khi gọi `has_permission(...)`.

## 2. Cơ chế Đồng bộ Tự động Idempotent khi chạy Docker

- **Quyết định**:
  1. Tạo CLI `backend/app/rbac/cli.py` (chạy bằng `python -m app.rbac.cli sync-permissions`) sử dụng Async SQLAlchemy session và PostgreSQL Advisory Lock (`pg_advisory_xact_lock` với khóa hằng số cố định) trong một transaction duy nhất.
  2. Quy trình đồng bộ thực hiện trong 1 transaction:
     - **Upsert** toàn bộ `PermissionSpec` từ `get_permission_catalog()` vào bảng `permissions` theo `name` (`ON CONFLICT (name) DO UPDATE SET resource=..., action=..., description=..., updated_at=NOW()`).
     - **Prune (Xóa sạch quyền lỗi thời)**: Xóa các dòng `role_permissions` gắn với các `permissions.name` không còn trong catalog, sau đó xóa các dòng `permissions` đó khỏi DB (khớp 100% quyết định Q1 của người dùng).
     - **Ensure System Roles**: Đảm bảo 2 vai trò nền tảng tồn tại và đúng cờ bảo vệ:
       - `superadmin` (hoặc nâng cấp vai trò `admin` hiện có nếu DB đã có `admin`): `is_system=True, is_superuser=True`.
       - `teammate` (vai trò mặc định hiện hành trong `RoleType.TEAMMATE` và `SqlRbacAssignmentPort.assign_default_role`): `is_system=True, is_superuser=False`.
  3. Cập nhật `backend/Dockerfile` thêm `backend/entrypoint.sh` chạy tuần tự: `alembic upgrade head` $\rightarrow$ `python -m app.rbac.cli sync-permissions` $\rightarrow$ `exec uvicorn ...`.
- **Lý do**: Advisory lock bảo vệ tuyệt đối trường hợp nhiều container khởi động cùng lúc; chạy trước `uvicorn` đảm bảo mọi request đầu tiên đều thấy đầy đủ quyền trong DB.
- **Phương án khác đã cân nhắc**:
  - Chạy sync trong FastAPI `lifespan`: Bị từ chối vì `uvicorn --workers 4` sẽ chạy 4 lần song song mỗi lần restart và trộn lẫn trách nhiệm migration/seed vào HTTP server.

## 3. Di cư Dữ liệu Hiện có (Alembic `054_rbac_role_flags`)

- **Quyết định**: Tạo migration `054_rbac_role_flags` (down_revision `053_violation_bonus_ledgers`, revision ID dài 19 ký tự $\le 32$):
  - Thêm 2 cột `is_system BOOLEAN NOT NULL DEFAULT false` và `is_superuser BOOLEAN NOT NULL DEFAULT false` vào bảng `roles`.
  - **Backfill bảo toàn quyền**:
    - Đánh dấu `is_system = true, is_superuser = true` cho các vai trò có `LOWER(name) IN ('admin', 'superadmin')`.
    - Đánh dấu `is_system = true, is_superuser = false` cho vai trò có `LOWER(name) IN ('teammate', 'member')`.
    - Ánh xạ các quyền cũ đang được gán cho vai trò trung gian (ví dụ: vai trò có `duty:update` hoặc `duty:create` được ánh xạ sang `duty:manage`; có `violation:read` sang `violation:read_all` nếu là vai trò quản lý; có `permission_request:update`/`delete` sang `permission_request:manage`...) trước khi prune quyền cũ để không ai bị mất quyền đột ngột.
- **Lý do**: Đảm bảo chuyển đổi không gián đoạn (Zero-Regression) cho dữ liệu đang chạy production.

## 4. Tái cấu trúc `AuthPrincipal` & Dọn sạch Kiểm tra Role Cứng

- **Quyết định**:
  1. Cập nhật `ActorAuthorizationDto` & `ApiKeyPrincipalDto` (`app/rbac/contracts.py`) thêm `is_superuser: bool = False`.
  2. Cập nhật `AuthPrincipal` (`app/core/principal.py`):
     - Thêm `is_superuser: bool = False`.
     - **Xóa bỏ** `_MANAGER_ROLES`, `is_manager`, và `has_any_role(...)` khỏi `AuthPrincipal` (theo Nguyên tắc X — Zero Redundant Backward Compatibility).
     - Giữ `role_names: list[str]` **chỉ phục vụ hiển thị UI** (profile `/auth/me`), tuyệt đối không dùng cho quyết định phân quyền.
     - Cung cấp bộ phương thức phân quyền chuẩn:
       - `has_permission(permission: str | StrEnum) -> bool` (`return self.is_superuser or code in self.permissions`)
       - `has_any_permission(*permissions: str | StrEnum) -> bool`
       - `has_all_permissions(*permissions: str | StrEnum) -> bool`
       - `can_access_user_resource(owner_user_id: int, *, manage_permission: str | StrEnum) -> bool`
       - `require_user_resource_access(owner_user_id: int, *, manage_permission: str | StrEnum, message: str = ...) -> None`
  3. Cập nhật toàn bộ system/worker actors (`facade_actor.py`, 4 `reminder` scanners) tạo `AuthPrincipal(..., is_superuser=True)` thay vì `role_names=["admin"]`.
  4. Tạo `MeetingAuthorizationPolicy` tập trung tại `app/meeting/domain/policy.py` cho quy tắc đặc thù của `meeting` (người tạo buổi sinh hoạt hoặc người có `MeetingPermission.MANAGE`).
  5. Cập nhật `app/core/deps.py`:
     - Hỗ trợ `require_permission(perm)` / `require_any_permission(*perms)` (giữ `PermissionChecker` / `hasPermission` hoạt động với `StrEnum`).
     - Xóa hàm chết `hasTeamLeaderAccess` (đang luôn raise `ForbiddenError`) và chuẩn hóa `onlyEditOrDeleteYourself` dùng `current_user.is_superuser` thay vì `"admin" in roles_lower`.
  6. Bổ sung **Architecture Test** trong `tests/architecture/` tự động quét và **CẤM** `has_any_role`, `is_manager`, và so sánh `role_names` với chuỗi cứng `"admin"`/`"superadmin"`/`"hr"`/`"leader"`/`"manager"` trong `backend/app/`.
- **Lý do**: Đảm bảo sau khi dọn sạch, không bao giờ tái phát anti-pattern kiểm tra tên role trong tương lai.

## 5. Đồng bộ Web Frontend (`frontend/src/features/rbac/`)

- **Quyết định**:
  1. Backend thêm endpoint `PUT /api/v1/rbac/roles/{role_id}/permissions` nhận `{ permission_ids: list[int] }` để thay thế trọn bộ quyền của một vai trò trong 1 transaction (thay vì FE phải gọi lặp N request `POST`/`DELETE`).
  2. Gỡ bỏ 3 endpoint ghi quyền (`POST /rbac/permissions`, `PUT /rbac/permissions/{id}`, `DELETE /rbac/permissions/{id}`) và các Command/DTO tương ứng ở Backend.
  3. Chạy `npm run generate:api` trên `frontend/` để cập nhật `src/types/api.generated.d.ts`.
  4. Cập nhật `frontend/src/features/rbac/`:
     - `rbac.service.ts` & `useRbac.ts`: Gỡ `createPermission`/`updatePermission`/`deletePermission`; bổ sung `setRolePermissions(roleId, permissionIds)`.
     - `RoleTable.tsx` & `RoleMobileList.tsx`: Hiển thị badge `Hệ thống` (`is_system`) và `Toàn quyền` (`is_superuser`); vô hiệu hóa nút Xóa với vai trò `is_system === true` và khóa sửa tên với `is_system === true`.
     - `RolePermissionModal.tsx`: Thay AntD `Transfer` (gọi từng request lẻ) bằng giao diện **nhóm Checkbox theo phân hệ (`resource`)** kèm nút chọn tất cả theo phân hệ và 1 nút "Lưu thay đổi" gọi `setRolePermissions` (nếu `is_superuser === true`, hiển thị thông báo vai trò có toàn quyền mặc định, không cần gán lẻ).
