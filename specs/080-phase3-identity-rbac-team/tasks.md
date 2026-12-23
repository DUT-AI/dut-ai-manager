# Danh sách Tác vụ (Tasks): PHA 3 — Xây lại Tầng Đáy (`user`, `rbac`, `team`, `auth`)

**Input**: Design documents from `/specs/080-phase3-identity-rbac-team/`
**Prerequisites**: [plan.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/080-phase3-identity-rbac-team/plan.md), [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/080-phase3-identity-rbac-team/spec.md), [research.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/080-phase3-identity-rbac-team/research.md), [data-model.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/080-phase3-identity-rbac-team/data-model.md), [phase3-contracts.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/080-phase3-identity-rbac-team/contracts/phase3-contracts.md)

**Format**: `[ID] [P?] [Story] Description`
- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn thành)
- **[Story]**: Ánh xạ tới User Story trong `spec.md` (`US1` = `user`, `US2` = `rbac`, `US3` = `auth`, `US4` = `team`)

---

## Phase 1: Setup & Mở rộng Contracts

**Purpose**: Cập nhật mở rộng an toàn các cổng công khai (`contracts.py`) đã khóa từ Pha 1 để hỗ trợ tra cứu email/SĐT từ `auth` và gán danh sách vai trò từ `rbac` mà không phá vỡ DAG.

- [X] T001 [P] Mở rộng `UserQueryPort` trong `backend/app/user/contracts.py` với `get_summary_by_email(email: str) -> UserSummaryDto | None` và `get_summary_by_phone_numbers(phone_numbers: Sequence[str]) -> UserSummaryDto | None`
- [X] T002 [P] Mở rộng `RbacAssignmentPort` trong `backend/app/rbac/contracts.py` với `set_user_roles(user_id: int, role_ids: Sequence[int]) -> None`

---

## Phase 2: Foundational — Tầng Xác thực Gateway (`app/core/deps.py`)

**Purpose**: Viết lại tầng xác thực dùng chung cho toàn bộ FastAPI Gateway sang 100% Async + Dishka (`AuthPrincipal` bất biến, không `ContextVar`, không import repository đồng bộ).

**⚠️ CRITICAL**: Phải hoàn thành trước khi gắn lại bất kỳ router bảo vệ nào của `user`, `rbac`, `team`, `auth`.

- [X] T003 Viết lại `backend/app/core/deps.py` sang 100% Async sử dụng `FromDishka[TokenVerifierPort]` và `FromDishka[RbacQueryPort]`, hỗ trợ Bearer JWT, cookie `access_token`, `X-API-Key` / `Bearer sk-...`, trả về `AuthPrincipal` bất biến, ném `AuthenticationRequiredError` / `ForbiddenError`, xóa sạch `app.core.context` và `app.core.database`

---

## Phase 3: User Story 1 — Module `user` (Tier 1, `depends_on: []`) 🎯 MVP

**Goal**: Di cư hoàn toàn phân hệ `user` sang AggregateRoot + AsyncUnitOfWork + Pure Async SQL Projection + `SqlUserQueryPort`, cô lập hoàn toàn ORM model (0 import chéo module).

**Independent Test**: Tạo, cập nhật, import hàng loạt, vô hiệu hóa và truy vấn người dùng trên `AsyncSession` thật; `SqlUserQueryPort` trả về đúng DTO bất biến và `outbox_events` ghi nhận `UserRegisteredEvent`, `UserTimezoneUpdatedEvent`, `UserDeactivatedEvent`.

- [X] T004 [US1] Chuẩn hóa `User(AggregateRoot[int])`, `UserStatus` và hành vi miền (`register`, `update_profile`, `update_avatar`, `deactivate` ghi `UserRegisteredEvent`/`UserTimezoneUpdatedEvent`/`UserDeactivatedEvent`) trong `backend/app/user/domain/entity.py` và rà soát thuần khiết `backend/app/user/domain/monthly_stats.py`, `backend/app/user/domain/value_objects.py`
- [X] T005 [US1] Cô lập `UserModel` trong `backend/app/user/infrastructure/model.py` (xóa toàn bộ import/relationship sang `auth`, `rbac`, `team`, `meeting`, `violation`, `bonus_point` và bỏ `UserRoleModel` khỏi `user`) và rà soát `backend/app/user/infrastructure/monthly_stats_model.py`
- [X] T006 [US1] Viết lại `AsyncUserRepository` (phục vụ Command/Aggregate trên `AsyncSession`) trong `backend/app/user/infrastructure/repository.py` và `SqlUserQueryPort` (Pure Async SQL Projection hiện thực hóa `UserQueryPort`) trong `backend/app/user/infrastructure/query_port.py`
- [X] T007 [P] [US1] Chuẩn hóa các Pydantic V2 frozen Request/Response DTOs trong `backend/app/user/application/dtos.py` và rà soát `backend/app/user/application/user_import_parser.py` (không dùng `HTTPException`, chỉ ném `ValidationDomainError`)
- [X] T008 [P] [US1] Triển khai các Command Handlers dùng `AsyncUnitOfWork` và `DomainError` trong `backend/app/user/application/commands/` (`create_user.py`, `update_user.py`, `update_me.py`, `update_avatar.py`, `deactivate_user.py`, `import_users.py`)
- [X] T009 [P] [US1] Triển khai các Pure Async SQL Query Handlers trong `backend/app/user/application/queries/` (`list_users.py`, `get_user_by_id.py`, `list_user_options.py`)
- [X] T010 [US1] Cập nhật thin FastAPI router trong `backend/app/user/controller.py` (dùng Dishka + `AuthPrincipal` từ `app/core/deps.py`), cập nhật `backend/app/user/providers.py` (`UserProvider` đăng ký repos, `UserQueryPort`, command/query handlers) và xóa các file legacy `backend/app/user/application/*_use_case.py`

**Checkpoint**: Module `user` hoàn thiện độc lập, 0 import chéo ngoài `app.shared` và `app.core`.

---

## Phase 4: User Story 2 — Module `rbac` (Tier 2, `depends_on: ["user"]`)

**Goal**: Di cư hoàn toàn phân hệ `rbac` (Role, Permission, RolePermission, RoleApiKey, UserRole) sang Full Async + CQRS, tiếp nhận bảng `user_roles` và hiện thực hóa `RbacQueryPort` + `RbacAssignmentPort`.

**Independent Test**: Tạo vai trò/quyền hạn, gán vai trò cho người dùng, tạo/xác thực/thu hồi API Key và kiểm chứng `SqlRbacQueryPort.get_user_authorization` cùng `verify_api_key`.

- [X] T011 [US2] Chuẩn hóa `Role(AggregateRoot[int])`, `Permission`, `RoleApiKey` trong `backend/app/rbac/domain/entity.py` (thuần domain, không framework)
- [X] T012 [US2] Cô lập ORM models trong `backend/app/rbac/infrastructure/model.py` (thêm `UserRoleModel` chuyển từ `user`, xóa `relationship("UserModel")` khỏi `RoleModel`, không import `app.user.infrastructure`)
- [X] T013 [US2] Viết lại Async Repositories trong `backend/app/rbac/infrastructure/repository.py` và triển khai `SqlRbacQueryPort` + `SqlRbacAssignmentPort` trong `backend/app/rbac/infrastructure/ports_impl.py`
- [X] T014 [P] [US2] Chuẩn hóa Pydantic V2 frozen DTOs trong `backend/app/rbac/application/dtos.py`
- [X] T015 [P] [US2] Triển khai các Command Handlers (1 file / 1 handler) trong `backend/app/rbac/application/commands/` (`create_role.py`, `update_role.py`, `delete_role.py`, `create_permission.py`, `update_permission.py`, `delete_permission.py`, `assign_permission_to_role.py`, `remove_permission_from_role.py`, `set_user_roles.py`, `create_api_key.py`, `revoke_api_key.py`)
- [X] T016 [P] [US2] Triển khai các Pure Async SQL Query Handlers trong `backend/app/rbac/application/queries/` (`list_roles.py`, `get_role_by_id.py`, `list_permissions.py`, `get_user_roles.py`, `list_role_api_keys.py`)
- [X] T017 [US2] Cập nhật `backend/app/rbac/controller.py` (thêm `GET/PUT /rbac/users/{user_id}/roles`), cập nhật `backend/app/rbac/providers.py` (`RbacProvider` đăng ký `RbacQueryPort` & `RbacAssignmentPort`), và xóa file legacy `backend/app/rbac/application/use_cases.py`

**Checkpoint**: Module `rbac` hoàn thiện độc lập, kiểm soát toàn bộ phân quyền & API Key.

---

## Phase 5: User Story 3 — Module `auth` (Tier 3, `depends_on: ["user", "rbac"]`) & Worker Consumers

**Goal**: Di cư hoàn toàn phân hệ `auth` sang Full Async + CQRS, hiện thực hóa `TokenVerifierPort`, chuyển Zalo Phone login sang `httpx.AsyncClient` + `UserQueryPort`, và viết các Outbox Event Handlers lũy đẳng chạy trên Worker.

**Independent Test**: Đăng nhập email/mật khẩu, gọi `/auth/me`, refresh token, đổi mật khẩu, quên mật khẩu (ghi `PasswordResetRequestedEvent` vào Outbox), và kiểm chứng Worker xử lý `UserRegisteredEvent` $\rightarrow$ tạo account + gán role mặc định + ghi `AccountCreatedEvent`.

- [X] T018 [US3] Chuẩn hóa `Account(AggregateRoot[int])` trong `backend/app/auth/domain/entity.py` (hành vi `create_for_user`, `change_password`, `reset_password` phát sinh `AccountCreatedEvent` / `PasswordResetRequestedEvent`) và rà soát `backend/app/auth/domain/token_service.py`, `backend/app/auth/domain/service.py`
- [X] T019 [US3] Cô lập `AccountModel` trong `backend/app/auth/infrastructure/model.py` (xóa import & `relationship("UserModel")`), viết lại `AsyncAccountRepository` trong `backend/app/auth/infrastructure/repository.py` và triển khai `JwtTokenVerifierPort` (dùng `TokenService` + `UserQueryPort` + `RbacQueryPort`) trong `backend/app/auth/infrastructure/token_verifier.py`
- [X] T020 [P] [US3] Chuẩn hóa Pydantic V2 frozen DTOs trong `backend/app/auth/application/dtos.py`
- [X] T021 [P] [US3] Triển khai các Command Handlers trong `backend/app/auth/application/commands/` (`authenticate.py`, `authenticate_zalo_phone.py` dùng `httpx.AsyncClient`, `refresh_token.py`, `change_password.py`, `forgot_password.py`, `create_account.py`) và Query Handler `backend/app/auth/application/queries/get_me.py`
- [X] T022 [P] [US3] Triển khai các Outbox Event Handlers lũy đẳng trong `backend/app/auth/application/event_handlers/` (`on_user_registered.py`, `on_account_created.py`, `on_password_reset_requested.py` dùng `AsyncNotificationDispatcher`, `UserQueryPort`, `RbacAssignmentPort`, không import `app.zalo`)
- [X] T023 [US3] Cập nhật `backend/app/auth/controller.py`, cập nhật `backend/app/auth/providers.py` (`AuthProvider` đăng ký `TokenVerifierPort`, command/query/event handlers) và xóa các file legacy (`backend/app/auth/application/*_use_case.py`, `backend/app/auth/application/user_event_handler.py`, `backend/app/auth/account_notification_handler.py`)

**Checkpoint**: Luồng xác thực Gateway + Worker Outbox cho tài khoản và thông báo hoạt động hoàn chỉnh.

---

## Phase 6: User Story 4 — Module `team` (Tier 2, `depends_on: ["user"]`)

**Goal**: Di cư hoàn toàn phân hệ `team` sang Full Async + CQRS, cô lập `TeamModel`/`TeamMemberModel`, làm giàu thông tin thành viên qua `UserQueryPort` và hiện thực hóa `TeamQueryPort`.

**Independent Test**: Tạo/cập nhật/xóa nhóm với danh sách thành viên hợp lệ, tra cứu danh sách & chi tiết nhóm có đủ tên/email/avatar từ `UserQueryPort`, kiểm chứng `SqlTeamQueryPort`.

- [X] T024 [US4] Chuẩn hóa `Team(AggregateRoot[int])` trong `backend/app/team/domain/entity.py` và cô lập `TeamModel`/`TeamMemberModel` trong `backend/app/team/infrastructure/model.py` (xóa import & `relationship("UserModel")`)
- [X] T025 [US4] Viết lại `AsyncTeamRepository` trong `backend/app/team/infrastructure/repository.py` và triển khai `SqlTeamQueryPort` trong `backend/app/team/infrastructure/query_port.py`
- [X] T026 [P] [US4] Chuẩn hóa DTOs trong `backend/app/team/application/dtos.py`, triển khai Command Handlers trong `backend/app/team/application/commands/` (`create_team.py`, `update_team.py`, `delete_team.py`) và Query Handlers trong `backend/app/team/application/queries/` (`list_teams.py`, `get_team_by_id.py`, `list_team_options.py`)
- [X] T027 [US4] Cập nhật `backend/app/team/controller.py`, cập nhật `backend/app/team/providers.py` (`TeamProvider` đăng ký `TeamQueryPort` và handlers), và xóa file legacy `backend/app/team/application/use_cases.py`

**Checkpoint**: Cả 4 module tầng đáy (`user`, `rbac`, `team`, `auth`) hoàn thiện 100% độc lập.

---

## Phase 7: Wiring, Hàng rào Kiến trúc & Kiểm định Cổng khóa Pha 3 (Exit Gate)

**Purpose**: Kết nối 4 module vào Gateway & Worker, bật khóa cứng `tach.toml`, và chạy bộ kiểm định tự động chứng minh Pha 3 đạt 100% tiêu chí nghiệm thu.

- [X] T028 Đăng ký `UserProvider`, `RbacProvider`, `TeamProvider`, `AuthProvider` và gắn 4 routers (`/api/v1/users`, `/api/v1/rbac`, `/api/v1/teams`, `/api/v1/auth`) trong `backend/app/main.py`
- [X] T029 Đăng ký 4 providers và 3 Outbox handlers (`UserRegisteredEvent`, `AccountCreatedEvent`, `PasswordResetRequestedEvent`) vào `build_registry()` trong `backend/app/worker/main.py`
- [X] T030 Thêm `"app/user"`, `"app/rbac"`, `"app/team"`, `"app/auth"` vào `strict_enforced_paths` trong `backend/tach.toml` và cập nhật `backend/tests/architecture/` nếu cần xác nhận mở rộng phạm vi enforce
- [X] T031 [P] Viết bộ integration tests Full Async trên PostgreSQL thật trong `backend/tests/integration/phase3/` (`conftest.py`, `test_user_lifecycle_and_outbox.py`, `test_rbac_and_api_key.py`, `test_auth_lifecycle.py`, `test_team_management.py`)
- [X] T032 Chạy toàn bộ cổng kiểm định Pha 3 theo `quickstart.md`: `pytest tests/architecture/ tests/unit/architecture/ tests/integration/phase2/ tests/integration/phase3/ -v`, `ruff check`, và `ty check`

---

## Dependencies & Execution Order

### Thứ tự Phụ thuộc theo Pha (Strict DAG Order)
1. **Phase 1 (T001–T002)** $\rightarrow$ Mở rộng `contracts.py`.
2. **Phase 2 (T003)** $\rightarrow$ Gateway Auth `app/core/deps.py` (chỉ phụ thuộc `contracts.py` nên chạy ngay sau Phase 1).
3. **Phase 3 (`user` — T004–T010)** $\rightarrow$ Tier 1, không phụ thuộc module nghiệp vụ nào.
4. **Phase 4 (`rbac` — T011–T017)** và **Phase 6 (`team` — T024–T027)** $\rightarrow$ Cùng ở Tier 2 (`depends_on: ["user"]`), có thể triển khai **song song** sau khi xong Phase 3 (`user`).
5. **Phase 5 (`auth` — T018–T023)** $\rightarrow$ Tier 3 (`depends_on: ["user", "rbac"]`), triển khai sau khi xong Phase 3 (`user`) và Phase 4 (`rbac`).
6. **Phase 7 (Wiring & Exit Gate — T028–T032)** $\rightarrow$ Sau khi hoàn tất cả 4 module.

### Cơ hội Thực thi Song song (Parallel Opportunities)
- Trong **Phase 1**: `T001` và `T002` chạy song song.
- Trong mỗi module (`user`, `rbac`, `auth`, `team`): nhóm `dtos.py`, `commands/`, `queries/` (và `event_handlers/` ở `auth`) có thể viết song song ngay sau khi chốt Domain + Infrastructure của module đó.
- Ở cấp độ module: **Phase 4 (`rbac`)** và **Phase 6 (`team`)** hoàn toàn độc lập và có thể làm song song.

## Implementation Strategy

- **MVP First**: Hoàn thành Phase 1 $\rightarrow$ Phase 2 $\rightarrow$ Phase 3 (`user`) $\rightarrow$ Phase 4 (`rbac`) $\rightarrow$ Phase 5 (`auth`) để sớm thông luồng Xác thực + Hồ sơ + Outbox Worker.
- **Incremental Completion**: Tiếp tục Phase 6 (`team`) và chốt Phase 7 (Wiring `main.py` + `worker/main.py` + `tach.toml` + Full Integration Tests + `ruff`/`ty`).

---

## Phase 8: Convergence

- [X] T033 Loại bỏ nhánh fallback `isinstance` và toàn bộ 8 lời gọi `getattr(...)` trong `TokenService.create_tokens(user: TokenSubject)` tại `backend/app/auth/domain/token_service.py` (cập nhật các call sites trong `backend/app/auth/application/commands/` truyền thẳng `TokenSubject` bất biến) per Constitution XIII & XIX (contradicts)
- [X] T034 Loại bỏ `hasattr(status, "value")` và kiểu `Any` trong `_is_active` và `_response_from_model` tại `backend/app/user/infrastructure/query_port.py`, thay bằng kiểu tĩnh `UserStatus` trực tiếp per Constitution XIII (contradicts)

