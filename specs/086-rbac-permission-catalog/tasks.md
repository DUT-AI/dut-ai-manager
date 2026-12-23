# Danh sách Tác vụ: Chuẩn hóa Hệ thống Phân quyền (Code-first Permission Catalog & Dynamic Role CRUD)

**Đầu vào**: Tài liệu thiết kế tại `specs/086-rbac-permission-catalog/`  
**Điều kiện tiên quyết**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/rbac-api.md`, `quickstart.md`

**Tổ chức**: Các tác vụ được phân nhóm theo Câu chuyện Người dùng (User Stories) để có thể triển khai và kiểm thử độc lập theo từng phần tăng trưởng.

## Định dạng: `[ID] [P?] [Story?] Mô tả kèm đường dẫn file chính xác`

- **[P]**: Có thể thực hiện song song (khác file, không phụ thuộc tác vụ chưa xong)
- **[Story]**: Nhãn Câu chuyện Người dùng (`[US1]`, `[US2]`, `[US3]`, `[US4]`)

---

## Phase 1: Nền tảng & Danh mục Quyền (Foundational — Bắt buộc trước mọi User Story)

**Mục đích**: Thiết lập lược đồ DB mới (`is_system`, `is_superuser`), Danh mục Quyền SSOT trong mã nguồn, và nâng cấp `AuthPrincipal` + hợp đồng `rbac`.

- [X] T001 Tạo Alembic migration `054_rbac_role_flags` (down_revision `053_violation_bonus_ledgers`, revision ID $\le 32$ ký tự) thêm cột `is_system BOOLEAN NOT NULL DEFAULT false` và `is_superuser BOOLEAN NOT NULL DEFAULT false` vào bảng `roles`, kèm backfill cờ cho vai trò nền tảng (`admin`/`superadmin` $\rightarrow$ `is_system=true, is_superuser=true`; `teammate`/`member` $\rightarrow$ `is_system=true, is_superuser=false`) và hàm `downgrade()` hoàn chỉnh trong `backend/alembic/versions/054_rbac_role_flags.py`
- [X] T002 [P] Nâng cấp Danh mục Quyền Code-first SSOT: định nghĩa `PermissionSpec(NamedTuple)` (`code`, `resource`, `action`, `description`), bổ sung các quyền phạm vi tường minh (`meeting:manage`, `homework:manage`, `duty:manage`, `permission_request:read_all`, `permission_request:manage`, `violation:read_all`, `bonus_point:read_all`, `billing:read_all`, `expense:read_all`, `report:read_all`), xóa `PermissionPermission`, và xuất hàm `get_permission_catalog() -> tuple[PermissionSpec, ...]` trong `backend/app/core/permissions.py`
- [X] T003 [P] Cập nhật hợp đồng công khai `rbac` thêm `is_superuser: bool = False` vào `ActorAuthorizationDto` và `ApiKeyPrincipalDto` trong `backend/app/rbac/contracts.py`
- [X] T004 [P] Cập nhật ORM `RoleModel` thêm `is_system: Mapped[bool]` và `is_superuser: Mapped[bool]` cùng ánh xạ `to_entity()`/`from_entity()` trong `backend/app/rbac/infrastructure/model.py`
- [X] T005 [P] Cập nhật Domain Aggregate `Role` thêm `is_system: bool = False`, `is_superuser: bool = False`, chặn đổi tên khi `is_system=True` trong `update_info()`, thêm `ensure_deletable()` chặn xóa `is_system=True`, và `replace_permissions(permission_ids: set[int])` trong `backend/app/rbac/domain/entity.py`
- [X] T006 Nâng cấp `AuthPrincipal` thêm `is_superuser: bool = False`, chuyển `permissions` sang `frozenset[str]`, xóa `_MANAGER_ROLES`, `is_manager` và `has_any_role`, đồng thời bổ sung `has_permission(StrEnum | str)`, `has_any_permission(*perms)`, `has_all_permissions(*perms)`, `can_access_user_resource(owner_user_id, *, manage_permission)`, và `require_user_resource_access(...)` trong `backend/app/core/principal.py`
- [X] T007 Cập nhật `SqlRbacQueryPort` (`get_user_authorization`, `verify_api_key`) tính `is_superuser = any(role.is_superuser for role in roles)` trong `backend/app/rbac/infrastructure/ports_impl.py`
- [X] T008 [P] Cập nhật `JwtTokenVerifierAdapter` truyền `is_superuser=authorization.is_superuser` vào `AuthPrincipal` trong `backend/app/auth/infrastructure/token_verifier.py`
- [X] T009 [P] Cập nhật `get_current_principal` truyền `is_superuser=api_key_principal.is_superuser`, thêm `require_any_permission(*permissions)`, xóa hàm chết `hasTeamLeaderAccess`, và sửa `onlyEditOrDeleteYourself` dùng `current_user.is_superuser` thay vì `"admin" in roles_lower` trong `backend/app/core/deps.py`

**Checkpoint**: Nền tảng DB, Permission Catalog, `Role` entity và `AuthPrincipal` mới đã sẵn sàng.

---

## Phase 2: User Story 1 — Đồng bộ Danh mục Quyền từ Mã nguồn khi Khởi chạy Docker (Ưu tiên: P1) 🎯 MVP

**Mục tiêu**: Lệnh CLI đồng bộ idempotent chạy tự động trong Docker entrypoint: upsert quyền mới, xóa hẳn quyền lỗi thời kèm liên kết `role_permissions`, và đảm bảo vai trò nền tảng `superadmin`/`teammate` luôn tồn tại đúng cờ bảo vệ.

**Kiểm thử độc lập**: Chạy `python -m app.rbac.cli sync-permissions` 2 lần liên tiếp trên PostgreSQL thật (kể cả khi DB có quyền lỗi thời) và xác nhận kết quả khớp 100% `get_permission_catalog()`, không lỗi trùng lặp, quyền lỗi thời đã bị xóa sạch.

- [X] T010 [US1] Triển khai dịch vụ đồng bộ Async `PermissionCatalogSyncService` dùng PostgreSQL Advisory Lock (`pg_advisory_xact_lock`), upsert toàn bộ `get_permission_catalog()`, xóa quyền lỗi thời (kèm `role_permissions`), và đảm bảo vai trò nền tảng (`superadmin` với `is_system=True, is_superuser=True`; `teammate` với `is_system=True, is_superuser=False`) trong `backend/app/rbac/infrastructure/permission_sync.py`
- [X] T011 [US1] Tạo CLI entrypoint `python -m app.rbac.cli sync-permissions` gọi `PermissionCatalogSyncService` và in log tóm tắt (`created`, `updated`, `deleted`, `system_roles_ensured`) trong `backend/app/rbac/cli.py`
- [X] T012 [P] [US1] Tạo script khởi động `backend/entrypoint.sh` chạy `alembic upgrade head`, tiếp theo `python -m app.rbac.cli sync-permissions`, rồi `exec "$@"` (cấp quyền thực thi `+x`)
- [X] T013 [US1] Cập nhật `backend/Dockerfile` copy `entrypoint.sh`, khai báo `ENTRYPOINT ["/app/entrypoint.sh"]` và giữ `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]` trong `backend/Dockerfile`

**Checkpoint**: US1 có thể chạy độc lập bằng `alembic upgrade head && python -m app.rbac.cli sync-permissions`.

---

## Phase 3: User Story 2 — Quản lý Vai trò Động (CRUD Role) & Đồng bộ Web Frontend (Ưu tiên: P1)

**Mục tiêu**: API Permission chuyển sang Read-only; API Role CRUD bảo vệ `is_system`/`is_superuser`/role-in-use và hỗ trợ `PUT /api/v1/rbac/roles/{role_id}/permissions`; Web Frontend nâng cấp trang Quản lý Vai trò nhóm quyền theo phân hệ.

**Kiểm thử độc lập**: Tạo vai trò mới qua API/UI, gọi `PUT /roles/{id}/permissions` gán tập quyền, kiểm tra chặn xóa/đổi tên role `is_system=True`, chặn xóa role đang có user, chặn 404/405 các route ghi permission cũ, và build Frontend 0 lỗi.

- [X] T014 [US2] Cập nhật DTOs: thêm `is_system: bool`, `is_superuser: bool` vào `RoleResponse`, thêm `RolePermissionsUpdate(permission_ids: list[int])`, và xóa `PermissionCreate`, `PermissionUpdate` trong `backend/app/rbac/application/dtos.py`
- [X] T015 [US2] Cập nhật `RbacReadPort` / `SqlRbacReadPort` trả về `is_system`, `is_superuser` trong `list_roles`/`get_role` và sắp xếp `list_permissions` theo `(resource ASC, action ASC)` trong `backend/app/rbac/infrastructure/ports_impl.py`
- [X] T016 [US2] Cập nhật `RoleRepository` bổ sung kiểm tra vai trò đang được gán cho user hoặc API Key (`is_role_in_use`), validate danh sách `permission_ids` tồn tại, và cập nhật trọn bộ `role_permissions` nguyên tử trong `backend/app/rbac/infrastructure/repository.py`
- [X] T017 [P] [US2] Tạo `SetRolePermissionsCommandHandler` thay thế trọn bộ quyền của vai trò trong `AsyncUnitOfWork` (validate IDs tồn tại, trả về `RoleResponse`) trong `backend/app/rbac/application/commands/set_role_permissions.py`
- [X] T018 [P] [US2] Cập nhật `UpdateRoleCommandHandler` thực thi `role.update_info(...)` (chặn đổi tên khi `is_system=True`) trong `backend/app/rbac/application/commands/update_role.py`
- [X] T019 [P] [US2] Cập nhật `DeleteRoleCommandHandler` thực thi `role.ensure_deletable()` (chặn xóa khi `is_system=True`) và raise `ResourceConflictError` nếu vai trò đang được gán cho user hoặc API Key trong `backend/app/rbac/application/commands/delete_role.py`
- [X] T020 [US2] Xóa 3 command ghi permission lỗi thời (`create_permission.py`, `update_permission.py`, `delete_permission.py`) khỏi `backend/app/rbac/application/commands/` và cập nhật `__init__.py` trong `backend/app/rbac/application/commands/__init__.py`
- [X] T021 [US2] Cập nhật `backend/app/rbac/controller.py` và `backend/app/rbac/providers.py`: gỡ bỏ 3 route `POST/PUT/DELETE /rbac/permissions`, thêm route `PUT /rbac/roles/{role_id}/permissions`, và đăng ký `SetRolePermissionsCommandHandler` trong Dishka provider
- [X] T022 [US2] Xuất OpenAPI mới và chạy `npm run generate:api` cập nhật `frontend/src/types/api.generated.d.ts`
- [X] T023 [P] [US2] Cập nhật `frontend/src/features/rbac/types/rbac.types.ts`, `frontend/src/features/rbac/services/rbac.service.ts`, và `frontend/src/features/rbac/hooks/useRbac.ts`: bỏ CRUD permission, bổ sung `is_system`/`is_superuser` và `setRolePermissions` / `useSetRolePermissions`
- [X] T024 [P] [US2] Cập nhật `frontend/src/features/rbac/components/RoleTable.tsx`, `frontend/src/features/rbac/components/RoleMobileList.tsx`, và `frontend/src/features/rbac/components/RoleFormModal.tsx`: hiển thị tag `Hệ thống`/`Toàn quyền`, vô hiệu hóa nút Xóa & khóa ô nhập tên đối với vai trò `is_system === true`
- [X] T025 [US2] Nâng cấp `frontend/src/features/rbac/components/RolePermissionModal.tsx`: hiển thị quyền hạn nhóm theo phân hệ (`resource`) bằng Checkbox Group kèm chọn tất cả theo nhóm, 1 nút "Lưu thay đổi" gọi `useSetRolePermissions`, và thông báo trạng thái toàn quyền nếu `role.is_superuser === true`

**Checkpoint**: US2 hoàn chỉnh từ Backend đến Web Frontend.

---

## Phase 4: User Story 3 — Thực thi Phân quyền Thống nhất theo Quyền hạn & Phạm vi Tài nguyên (Ưu tiên: P1)

**Mục tiêu**: Xóa sạch 100% kiểm tra tên role cứng (`_is_admin`, `has_any_role`, `is_manager`, `roles_lower`) trên toàn bộ các phân hệ nghiệp vụ, thay bằng `AuthPrincipal.has_permission` / `require_user_resource_access` và `MeetingAuthorizationPolicy`.

**Kiểm thử độc lập**: Kiểm thử với tài khoản mang vai trò tùy chỉnh (VD `"ban_truc_nhat"`) được gán quyền tương ứng hoạt động đúng, và tài khoản tên `"hr"` không có quyền bị từ chối `403`.

- [X] T026 [P] [US3] Tạo `MeetingAuthorizationPolicy` tập trung (quyền quản lý buổi họp hoặc người tạo buổi họp) trong `backend/app/meeting/domain/policy.py`, và cập nhật `backend/app/meeting/infrastructure/ports_impl.py`, `backend/app/meeting/controllers/dependencies.py`, `backend/app/meeting/controllers/evaluation_controller.py` dùng policy này (xóa `_is_manager` và `roles_lower`)
- [X] T027 [P] [US3] Cập nhật `backend/app/duty/application/commands/submit_duty_evidence.py` và `backend/app/duty/infrastructure/query_port.py`: xóa `_is_admin` và `roles_lower`, thay bằng `actor.has_permission(DutyPermission.MANAGE)`
- [X] T028 [P] [US3] Cập nhật `backend/app/homework/infrastructure/ports_impl.py`: thay `principal.is_manager` và kiểm tra ghép quyền bằng `HomeworkPermission.MANAGE` / `PermissionRequestPermission.MANAGE` và `require_user_resource_access`
- [X] T029 [P] [US3] Cập nhật `backend/app/permission_request/application/facade_actor.py`, `backend/app/permission_request/application/commands/cancel_permission_request.py`, và `backend/app/permission_request/infrastructure/query_port.py`: dùng `is_superuser=True` cho facade actor, xóa `_is_admin`, thay bằng `PermissionRequestPermission.READ_ALL` / `MANAGE` và `can_access_user_resource` / `require_user_resource_access`
- [X] T030 [P] [US3] Cập nhật `backend/app/violation/infrastructure/query_port.py` và `backend/app/bonus_point/infrastructure/query_port.py`: xóa `_is_admin`, thay bằng `require_user_resource_access(..., manage_permission=ViolationPermission.READ_ALL / BonusPointPermission.READ_ALL)`
- [X] T031 [P] [US3] Cập nhật `backend/app/billing/infrastructure/query_port.py`, `backend/app/expense/infrastructure/query_port.py`, và `backend/app/report/infrastructure/query_port.py`: thay `principal.is_manager` bằng `BillingPermission.READ_ALL`, `ExpensePermission.READ_ALL`, `ReportPermission.READ_ALL`
- [X] T032 [P] [US3] Cập nhật 4 system scanners (`homework_scanner.py`, `meeting_evaluation_scanner.py`, `upcoming_meeting_scanner.py`, `duty_scanner.py`) trong `backend/app/reminder/application/scanners/` khởi tạo `AuthPrincipal(..., is_superuser=True)` thay vì `role_names=["admin"]`, và cập nhật `backend/app/chatbot/infrastructure/tools/base.py` xóa kiểm tra `"admin" in user.role_names` (chỉ gọi `user.has_permission(permission)`)

**Checkpoint**: 0 chỗ kiểm tra tên role cứng còn sót lại trên toàn bộ 16 modules.

---

## Phase 5: User Story 4 — Bảo toàn Quyền Hiện hành & Kiểm thử Tích hợp / Kiến trúc (Ưu tiên: P2)

**Mục tiêu**: Xác minh nâng cấp dữ liệu hiện có không làm mất quyền tài khoản cũ, khóa vĩnh viễn anti-pattern bằng Architecture Test, và bao phủ Real-DB Integration Tests cho toàn bộ luồng RBAC mới.

**Kiểm thử độc lập**: Chạy `pytest tests/architecture/ tests/integration/rbac/` và toàn bộ bộ test hồi quy `phase2..7` + `worker` trên PostgreSQL thật đều xanh 100%.

- [X] T033 [P] [US4] Bổ sung bước ánh xạ bảo toàn quyền cũ $\rightarrow$ quyền phạm vi mới (VD `duty:update`/`duty:create` $\rightarrow$ `duty:manage`, `permission_request:update`/`delete` $\rightarrow$ `permission_request:manage`, v.v.) trong migration `backend/alembic/versions/054_rbac_role_flags.py` trước khi prune quyền lỗi thời
- [X] T034 [P] [US4] Tạo Architecture Test cấm `has_any_role`, `.is_manager`, và so sánh `role_names` với tên role cứng trên toàn bộ `backend/app/` trong `backend/tests/architecture/test_no_hardcoded_role_checks.py`
- [X] T035 [US4] Tạo bộ Real-DB Integration Test bao phủ: (a) `sync-permissions` idempotent + prune quyền lỗi thời + ensure system roles, (b) Role CRUD chặn xóa/đổi tên `is_system=True`, chặn tạo `is_superuser=True`, chặn xóa role đang có user, `PUT /roles/{id}/permissions`, (c) Custom role tên tùy ý thực thi được quyền `duty:manage`/`violation:read_all`, và vai trò tên `"hr"` không có quyền bị chặn `403` trong `backend/tests/integration/rbac/test_permission_catalog_and_roles.py`
- [X] T036 [US4] Cập nhật các integration/unit test hiện có trong `backend/tests/` nếu đang khởi tạo `AuthPrincipal(role_names=["admin"])` hoặc gọi endpoint ghi permission cũ sang `is_superuser=True` / quyền chuẩn mới

---

## Phase 6: Hoàn thiện & Cổng Nghiệm thu (Polish & Quality Gates)

**Mục đích**: Xác minh toàn bộ cổng chất lượng Constitution `v2.0.0`, đồng bộ tài liệu Hiến pháp, và chạy kiểm chứng theo `quickstart.md`.

- [X] T037 Cập nhật câu chữ Mục II & Security Standard #2 trong `.specify/memory/constitution.md` thay tham chiếu `AuthPrincipal.is_manager` / `has_any_role` bằng `AuthPrincipal.is_superuser` & permission-only RBAC (tăng version `v2.0.0` $\rightarrow$ `v2.0.1` PATCH)
- [X] T038 Chạy đầy đủ các cổng kiểm định trong `specs/086-rbac-permission-catalog/quickstart.md`: `alembic upgrade head`, `python -m app.rbac.cli sync-permissions` (2 lần), `ruff check`, `ty check`, `grep` kiểm tra `0` `# noqa`/`hasattr`/`getattr`/`type: ignore`, toàn bộ `pytest` (`architecture`, `phase2..7`, `worker`, `rbac`) trên PostgreSQL thật, và `cd frontend && npx tsc -b && npm run build`

---

## Đồ thị Phụ thuộc & Chiến lược Triển khai

### Thứ tự Thực thi
1. **Phase 1 (T001–T009)**: Nền tảng DB + Catalog + `Role` + `AuthPrincipal` (chặn tất cả phase sau).
2. **Phase 2 (T010–T013 — US1)** và **Phase 3 (T014–T025 — US2)** và **Phase 4 (T026–T032 — US3)**: Có thể triển khai nối tiếp hoặc song song ngay sau Phase 1.
3. **Phase 5 (T033–T036 — US4)** & **Phase 6 (T037–T038)**: Chạy sau khi hoàn tất US1–US3.

### Phạm vi MVP Đề xuất
- **MVP**: Hoàn tất **Phase 1 + Phase 2 (US1)** để có ngay Permission Catalog SSOT + lệnh `sync-permissions` chạy trong Docker entrypoint, sau đó triển khai ngay **US2 (Role CRUD + FE)** và **US3 (Xóa kiểm tra role cứng trên 16 modules)** trong cùng đợt trước khi merge.

## Phase 7: Convergence

- [X] T039 Replace `dict[str, Any]` and `from typing import Any` in `backend/app/rbac/infrastructure/permission_sync.py` with a strongly typed frozen dataclass/NamedTuple row model (`_ExistingPermissionRow`) per Constitution XIII (contradicts)
- [X] T040 Fix multi-group selection bug in `frontend/src/features/rbac/components/RolePermissionModal.tsx` so `Checkbox.Group.onChange` merges the active resource group's IDs with selected IDs from all other groups instead of overwriting `selectedIds` per FR-012 (partial)
- [X] T041 Expose `is_superuser: bool = False` on `UserReponseMe` (`backend/app/auth/application/dtos.py`, `backend/app/auth/application/queries/get_me.py`), regenerate `frontend/src/types/api.generated.d.ts`, and update `frontend/src/features/auth/context/AuthContext.tsx` so `hasPermission()` checks `Boolean(user.is_superuser)` instead of hardcoding `roles.includes('admin')` per FR-008 (partial)
- [X] T042 Set `is_system=True, is_superuser=True` on the seeded `admin` role in `backend/tests/integration/phase7/conftest.py` and re-run `tests/integration/phase7/test_e2e_smoke_cutover.py` to fix the `403 Missing required permission: user:create` failure per T036 (partial)
- [X] T043 Remove the `command.is_admin` bypass from `backend/app/duty/application/dtos.py` and `backend/app/duty/application/commands/submit_duty_evidence.py` (or restrict strictly to trusted non-HTTP calls and document) so duty authorization relies solely on `DutyPermission.MANAGE` / `is_superuser` per FR-008 (partial)
- [X] T044 Set `is_system=True, is_superuser=False` when `SqlRbacAssignmentPort.assign_default_role` lazily creates the fallback `teammate` role in `backend/app/rbac/infrastructure/ports_impl.py` per FR-003 (partial)
- [X] T045 Update or remove obsolete unit tests in `backend/tests/unit/auth/test_auth_deps.py` (which still test the deleted sync `get_current_principal(token, session)` signature) and align `backend/tests/conftest.py` admin/member fixtures with permission/superuser semantics per T036 (partial)
- [X] T046 Align the `AuthPrincipal` method list in `.specify/memory/constitution.md` Principle II (`require_user_resource_access` instead of non-existent `require_permission`) per Constitution II (partial)
- [X] T047 Replace f-string SQL interpolation for `PERMISSION_MAPPING` in `backend/alembic/versions/054_rbac_role_flags.py` with parameterized `sa.text(...).bindparams(...)` queries per T001 (partial)

