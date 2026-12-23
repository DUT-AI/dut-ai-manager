# Kế hoạch Triển khai: Chuẩn hóa Hệ thống Phân quyền (Code-first Permission Catalog & Dynamic Role CRUD)

**Nhánh**: `086-rbac-permission-catalog` | **Ngày**: 2026-12-19 | **Đặc tả**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/086-rbac-permission-catalog/spec.md)

**Đầu vào**: Đặc tả tính năng tại [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/086-rbac-permission-catalog/spec.md) và các tài liệu thiết kế tại [research.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/086-rbac-permission-catalog/research.md), [data-model.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/086-rbac-permission-catalog/data-model.md), [rbac-api.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/086-rbac-permission-catalog/contracts/rbac-api.md).

## Tóm tắt

Tái cấu trúc toàn diện hệ thống phân quyền RBAC của `dut-ai-manager` sang mô hình **Code-first Permission Catalog + DB-driven Dynamic Role CRUD**:
1. **Permission Catalog trong mã nguồn (`app/core/permissions.py`)**: Định nghĩa tập trung, phân rõ phạm vi cá nhân vs quản lý/xem toàn bộ (`manage`, `read_all`), chuyển API Permission sang chế độ chỉ đọc (`GET /api/v1/rbac/permissions`), và bổ sung CLI đồng bộ tự động idempotent (`python -m app.rbac.cli sync-permissions`) chạy qua `backend/entrypoint.sh` khi khởi động Docker container (upsert quyền mới, xóa hẳn quyền lỗi thời, đảm bảo vai trò nền tảng).
2. **Dynamic Role CRUD với bảo vệ vòng đời (`is_system`) & toàn quyền (`is_superuser`)**: Migration `054_rbac_role_flags`, bổ sung kiểm tra bất biến trong `Role` Aggregate Root, chặn xóa/đổi tên `is_system`, chặn tự bật `is_superuser`, chặn xóa role đang có user/API Key sử dụng, và bổ sung endpoint cập nhật trọn bộ quyền của vai trò (`PUT /api/v1/rbac/roles/{role_id}/permissions`).
3. **Loại bỏ 100% kiểm tra tên Role cứng & `_is_admin` lặp lại**: Nâng cấp `AuthPrincipal` với `is_superuser`, `has_permission`, `has_any_permission`, `can_access_user_resource`, `require_user_resource_access`; xóa `is_manager` và `has_any_role`; tạo `MeetingAuthorizationPolicy` cho phân hệ `meeting`; cập nhật toàn bộ 10+ điểm gọi ở các phân hệ nghiệp vụ và khóa chặt bằng Architecture Test.
4. **Đồng bộ Web Frontend**: Regenerate `api.generated.d.ts` và nâng cấp `frontend/src/features/rbac/` (hiển thị badge `Hệ thống`/`Toàn quyền`, khóa xóa/đổi tên vai trò hệ thống, và giao diện Checkbox nhóm theo phân hệ + 1 lần lưu trọn bộ quyền).

## Ngữ cảnh Kỹ thuật

**Ngôn ngữ / Phiên bản**: Python 3.12 (Backend), TypeScript 5 / React 19 (Frontend)  
**Thư viện Chính**: FastAPI, Dishka DI, SQLAlchemy 2.0 Async (`psycopg` v3), Pydantic V2, Alembic, Ant Design 5, React Query  
**Lưu trữ**: PostgreSQL 16 (Alembic migration `054_rbac_role_flags`, Advisory Lock khi sync)  
**Kiểm thử**: `pytest` (Architecture, Unit, Real-DB Integration), `ruff`, `ty`, `tsc -b`, `vite build`  
**Nền tảng Đích**: Docker Linux container (`backend/Dockerfile` + `backend/entrypoint.sh` + `docker-compose.yml`)  
**Loại Dự án**: Web Application (Monorepo `backend/` + `frontend/` + `worker/`)  
**Mục tiêu Hiệu năng**: Đồng bộ Permission Catalog hoàn tất trong `< 5s`; kiểm tra quyền trong `AuthPrincipal` đạt $O(1)$ qua `frozenset[str]`  
**Ràng buộc**: Tuân thủ 100% Constitution `v2.0.0` (16-module `tach.toml` DAG, 100% Async, Nest-safe `AsyncUnitOfWork`, `DomainError`, zero `# noqa`, zero `# type: ignore`, zero `hasattr`/`getattr`, Revision ID $\le 32$ ký tự)  
**Phạm vi**: `app/core/` (`permissions.py`, `principal.py`, `deps.py`), `app/rbac/`, `app/auth/`, các điểm gọi phân quyền ở `duty`, `violation`, `bonus_point`, `permission_request`, `meeting`, `homework`, `billing`, `expense`, `report`, `reminder`, `chatbot`, `backend/Dockerfile` + `entrypoint.sh`, và `frontend/src/features/rbac/`.

## Kiểm tra Hiến pháp (Constitution Check)

*CỔNG KIỂM ĐỊNH: Đạt trước Phase 0 và xác nhận lại sau Phase 1.*

| Nguyên tắc Constitution v2.0.0 | Trạng thái | Ghi chú kiểm định |
| :--- | :---: | :--- |
| **I. Modular Monolith & 10-Tier DAG (`tach.toml`)** | ĐẠT | Không thêm phụ thuộc chéo mới; `permissions.py` và `principal.py` nằm ở `app/core/`, `rbac` ở Tier 2, các module khác chỉ dùng `AuthPrincipal` và `app.core.permissions` |
| **II. Dishka DI & Explicit `AuthPrincipal`** | ĐẠT | `AuthPrincipal` bất biến (`frozen=True`), bỏ `is_manager`/`has_any_role`, thêm `is_superuser` & resource helpers; zero `ContextVar` |
| **IV. 100% Native Async & `AsyncUnitOfWork`** | ĐẠT | CLI `sync-permissions` và `SetRolePermissionsCommandHandler` dùng 100% Async SQLAlchemy + `AsyncUnitOfWork` |
| **V. `DomainError` & Frozen Pydantic V2 DTOs** | ĐẠT | Bảo vệ `is_system` / `is_superuser` / role đang sử dụng dùng `BusinessRuleViolationError`, `ResourceConflictError`, `ValidationDomainError`; DTO dùng `ConfigDict(frozen=True)` |
| **VII. Pragmatic CQRS** | ĐẠT | Thêm `SetRolePermissionsCommandHandler` tách file riêng trong `app/rbac/application/commands/`; xóa 3 Command ghi Permission lỗi thời |
| **VIII. Frontend Component Modularity** | ĐẠT | Giữ cấu trúc tách component trong `frontend/src/features/rbac/components/` (`RoleTable`, `RoleMobileList`, `RoleFormModal`, `RolePermissionModal`) |
| **X. Zero Redundant Backward Compatibility** | ĐẠT | Xóa dứt điểm `is_manager`, `has_any_role`, `hasTeamLeaderAccess`, và 3 endpoint/command CRUD Permission; refactor trực tiếp tất cả call sites |
| **XVI. OpenAPI SSOT & Generated Types** | ĐẠT | Sinh lại `frontend/src/types/api.generated.d.ts` qua `npm run generate:api` và cập nhật `rbac.types.ts`/`rbac.service.ts` |
| **XX. Zero `# noqa` / `# type: ignore`** | ĐẠT | Toàn bộ mã mới & sửa đổi tuân thủ sạch `ruff check` và `ty check`, `0` ngoại lệ |
| **Migration Integrity ($\le 32$ chars)** | ĐẠT | Revision ID `054_rbac_role_flags` (19 ký tự) có `upgrade()` và `downgrade()` đầy đủ |

*(Lưu ý cập nhật Hiến pháp sau triển khai: Mục II và Security Standard #2 trong `.specify/memory/constitution.md` hiện đang nhắc tới `AuthPrincipal.is_manager` và `has_any_role` — cần cập nhật nhỏ câu chữ ở Constitution sau khi hoàn tất hoặc trong bước chuẩn hóa cuối để phản ánh `is_superuser` + permission-only RBAC).*

## Cấu trúc Dự án

### Tài liệu Đặc tả & Thiết kế (Tính năng `086-rbac-permission-catalog`)

```text
specs/086-rbac-permission-catalog/
├── spec.md                  # Đặc tả nghiệp vụ đã chốt 100%
├── plan.md                  # Tài liệu kế hoạch triển khai này
├── research.md              # Quyết định kiến trúc & phân tích Phase 0
├── data-model.md            # Biến đổi DB, Entity, Permission Catalog
├── quickstart.md            # Kịch bản kiểm chứng end-to-end
├── contracts/
│   └── rbac-api.md          # Hợp đồng REST API & CLI + Docker Entrypoint
├── checklists/
│   └── requirements.md      # Checklist chất lượng đặc tả (100% pass)
└── tasks.md                 # Danh sách tác vụ (/speckit-tasks tạo ở bước sau)
```

### Mã nguồn Ảnh hưởng (Repository Root)

```text
backend/
├── Dockerfile                                                # Tích hợp entrypoint.sh
├── entrypoint.sh                                             # MỚI: alembic upgrade + sync-permissions + exec
├── alembic/versions/
│   └── 054_rbac_role_flags.py                                # MỚI: thêm is_system, is_superuser & backfill
├── app/
│   ├── core/
│   │   ├── permissions.py                                    # Nâng cấp thành Permission Catalog SSOT (kèm metadata)
│   │   ├── principal.py                                      # Bỏ is_manager/has_any_role; thêm is_superuser & resource helpers
│   │   └── deps.py                                           # Thêm require_any_permission; bỏ hasTeamLeaderAccess; cập nhật onlyEditOrDeleteYourself
│   ├── rbac/
│   │   ├── contracts.py                                      # Thêm is_superuser vào ActorAuthorizationDto & ApiKeyPrincipalDto
│   │   ├── cli.py                                            # MỚI: CLI `sync-permissions` (idempotent + advisory lock)
│   │   ├── domain/entity.py                                  # Role thêm is_system, is_superuser & invariants
│   │   ├── application/
│   │   │   ├── dtos.py                                       # RoleResponse thêm is_system, is_superuser; thêm RolePermissionsUpdate; xóa PermissionCreate/Update
│   │   │   ├── commands/
│   │   │   │   ├── set_role_permissions.py                   # MỚI: thay thế trọn bộ quyền của vai trò
│   │   │   │   ├── update_role.py                            # Kiểm tra khóa is_system khi đổi tên
│   │   │   │   ├── delete_role.py                            # Chặn xóa is_system & chặn xóa role đang được sử dụng
│   │   │   │   └── [xóa create/update/delete_permission.py]  # Gỡ CRUD Permission
│   │   │   └── queries/list_permissions.py                   # Sắp xếp chuẩn (resource, action)
│   │   ├── infrastructure/
│   │   │   ├── model.py                                      # RoleModel thêm is_system, is_superuser
│   │   │   ├── repository.py                                 # Hỗ trợ kiểm tra role in-use & replace permissions
│   │   │   ├── ports_impl.py                                 # Tính is_superuser khi load user/API key authorization
│   │   │   └── permission_sync.py                            # MỚI: Async service đồng bộ Catalog + prune + system roles
│   │   ├── controller.py                                     # Xóa 3 route ghi permission; thêm PUT /roles/{id}/permissions
│   │   └── providers.py                                      # Đăng ký SetRolePermissionsCommandHandler, gỡ 3 handler đã xóa
│   ├── auth/infrastructure/token_verifier.py                 # Truyền is_superuser vào AuthPrincipal
│   ├── meeting/
│   │   ├── domain/policy.py                                  # MỚI: MeetingAuthorizationPolicy tập trung
│   │   ├── infrastructure/ports_impl.py                      # Dùng MeetingAuthorizationPolicy
│   │   └── controllers/{dependencies.py,evaluation_controller.py}
│   ├── duty/
│   │   ├── application/commands/submit_duty_evidence.py      # Xóa _is_admin, dùng DutyPermission.MANAGE
│   │   └── infrastructure/query_port.py                      # Bỏ role_names check, dùng DutyPermission.MANAGE
│   ├── homework/infrastructure/ports_impl.py                 # Dùng HomeworkPermission.MANAGE / PermissionRequestPermission.MANAGE
│   ├── permission_request/
│   │   ├── application/facade_actor.py                       # Dùng is_superuser=True cho system facade actor
│   │   ├── application/commands/cancel_permission_request.py # Dùng PermissionRequestPermission.MANAGE
│   │   └── infrastructure/query_port.py                      # Xóa _is_admin, dùng require_user_resource_access / READ_ALL
│   ├── violation/infrastructure/query_port.py                # Xóa _is_admin, dùng ViolationPermission.READ_ALL
│   ├── bonus_point/infrastructure/query_port.py              # Xóa _is_admin, dùng BonusPointPermission.READ_ALL
│   ├── billing/infrastructure/query_port.py                  # Dùng BillingPermission.READ_ALL
│   ├── expense/infrastructure/query_port.py                  # Dùng ExpensePermission.READ_ALL
│   ├── report/infrastructure/query_port.py                   # Dùng ReportPermission.READ_ALL
│   ├── reminder/application/scanners/*_scanner.py            # Dùng is_superuser=True cho 4 system scanners
│   └── chatbot/infrastructure/tools/base.py                  # Dùng user.has_permission(...) (tự động xử lý is_superuser)
└── tests/
    ├── architecture/test_no_hardcoded_role_checks.py         # MỚI: Khóa cấm has_any_role / is_manager / role_names hardcode
    └── integration/rbac/test_permission_catalog_and_roles.py # MỚI: Test sync idempotent, prune, is_system, is_superuser, custom role

frontend/
└── src/
    ├── types/api.generated.d.ts                              # Sinh lại từ OpenAPI mới
    └── features/rbac/
        ├── types/rbac.types.ts                               # Cập nhật RoleResponse (is_system, is_superuser), bỏ PermissionCreate/Update
        ├── services/rbac.service.ts                          # Bỏ CRUD permission; thêm setRolePermissions
        ├── hooks/useRbac.ts                                  # Thêm useSetRolePermissions; bỏ mutation CRUD permission
        └── components/
            ├── RoleTable.tsx                                 # Badge Hệ thống/Toàn quyền + khóa xóa is_system
            ├── RoleMobileList.tsx                            # Tương tự cho mobile
            ├── RoleFormModal.tsx                             # Khóa sửa tên khi role.is_system === true
            └── RolePermissionModal.tsx                       # Nhóm Checkbox theo resource + 1 lần lưu trọn bộ quyền
```

**Quyết định Cấu trúc**: Giữ nguyên kiến trúc Monorepo Web Application (`backend/` + `frontend/` + `worker/`) và 16-module Modular Monolith hiện hành; không tạo module hay service mới, chỉ chuẩn hóa đúng ranh giới đã có của `app/core/`, `app/rbac/`, các call sites nghiệp vụ và `frontend/src/features/rbac/`.

## Theo dõi Độ phức tạp (Complexity Tracking)

Không có vi phạm Constitution nào cần ngoại lệ.
