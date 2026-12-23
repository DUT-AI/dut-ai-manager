# Kế hoạch Triển khai: PHA 3 — Xây lại Tầng Đáy (`user`, `rbac`, `team`, `auth`)

**Branch**: `080-phase3-identity-rbac-team` | **Date**: 2026-12-16 | **Spec**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/080-phase3-identity-rbac-team/spec.md)

**Input**: Feature specification from `/specs/080-phase3-identity-rbac-team/spec.md`

## Summary

Di cư hoàn toàn 4 phân hệ tầng đáy (`user` $\rightarrow$ `rbac` & `team` $\rightarrow$ `auth`) sang kiến trúc **Strict Modular Monolith + Pragmatic CQRS + 100% Native Async + Explicit `AsyncUnitOfWork` + Outbox Worker**. Loại bỏ toàn bộ ORM relationships xuyên module, viết lại tầng xác thực Gateway (`app/core/deps.py`) sử dụng `AuthPrincipal` bất biến qua Dishka (không `ContextVar`), hiện thực hóa đầy đủ các cổng `contracts.py`, đăng ký Outbox handlers trên `app/worker/main.py`, gắn lại 4 router lên `app/main.py` và bật khóa cứng `tach.toml` cho cả 4 phân hệ.

## Technical Context

**Language/Version**: Python 3.12+  
**Primary Dependencies**: FastAPI, SQLAlchemy 2.0 (`AsyncSession` + `psycopg` v3), Pydantic V2 (`ConfigDict(frozen=True)`), Dishka 1.9+, `httpx`, `passlib`/`bcrypt`, `PyJWT` / `python-jose` (hiện hành trong `app/utils/password.py`), `openpyxl`/`pandas` (cho import user template)  
**Storage**: PostgreSQL (lược đồ đã nâng cấp tại head `053_violation_bonus_ledgers`, không cần migration mới) + Redis (Worker coordination)  
**Testing**: `pytest`, `pytest-asyncio`, `httpx.AsyncClient` (`ASGITransport`), PostgreSQL thật (`testcontainers` / test DB), `ruff`, `ty`, `tests/architecture/`  
**Target Platform**: Linux/macOS server (FastAPI Gateway + Dedicated Outbox Worker)  
**Project Type**: Backend web service (Modular Monolith)  
**Performance Goals**: Query endpoints dùng Pure Async SQL Projection (không N+1, không gọi `to_entity()` dư thừa); xác thực `AuthPrincipal` không chặn event loop.  
**Constraints**: Tuân thủ tuyệt đối 10-tier DAG trong `backend/tach.toml`; 0 import chéo ngoài `contracts.py`; 0 `fastapi`/`sqlalchemy` trong `domain/` và `application/`; 0 `HTTPException` trong `application/`; 100% UTC datetime (`DTZ`).  
**Scale/Scope**: 4 module tầng đáy (`user`, `rbac`, `team`, `auth`), `app/core/deps.py`, `app/main.py`, `app/worker/main.py`, `backend/tach.toml`, và bộ integration tests Pha 3.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **Clean Architecture & DDD**: Đạt — Tách rõ `domain/` (AggregateRoot thuần, không phụ thuộc framework), `application/commands/` (CommandHandler + `AsyncUnitOfWork`), `application/queries/` (QueryHandler đọc trực tiếp Async SQL Projection), `infrastructure/` (ORM isolated, Async Repository, Port implementations), `controller.py` (thin FastAPI router).
- **Dependency Injection (Dishka)**: Đạt — Mỗi module có `providers.py` (`Scope.REQUEST` cho repos, ports, handlers; `Scope.APP` cho stateless services), đăng ký vào `main.py` và `worker/main.py`.
- **UTC Datetime Discipline (`DTZ`)**: Đạt — Mọi timestamp dùng `datetime.now(UTC)` và kiểm tra qua `ruff` `DTZ`.
- **Event-Driven via Transactional Outbox**: Đạt — `UserRegisteredEvent`, `AccountCreatedEvent`, `PasswordResetRequestedEvent`, `UserDeactivatedEvent`, `UserTimezoneUpdatedEvent` đều ghi nguyên tử vào `outbox_events` qua `AsyncUnitOfWork` và xử lý lũy đẳng trên Worker.
- **Single-Responsibility Use Cases**: Đạt — 1 file / 1 CommandHandler hoặc 1 QueryHandler, xóa bỏ hoàn toàn các file `use_cases.py` gom cục cũ (`rbac/application/use_cases.py`, `team/application/use_cases.py`).
- **Type Safety & Non-Null DTOs**: Đạt — Mọi DTO dùng Pydantic V2 `ConfigDict(frozen=True)`, kiểm tra bằng `ty check`.
- **Security**: Đạt — `AuthPrincipal` bất biến, không dùng `ContextVar`, không hardcode secret, tự động che giấu trường nhạy cảm trong log/exception handler.

*Post-Design Re-check*: Toàn bộ thiết kế trong `research.md`, `data-model.md`, và `contracts/phase3-contracts.md` đều đạt 100% các cổng Hiến pháp, không có ngoại lệ cần giải trình trong Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/080-phase3-identity-rbac-team/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── phase3-contracts.md
└── tasks.md             # Sinh bởi /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── tach.toml                                # Thêm app/user, app/rbac, app/team, app/auth vào strict_enforced_paths
├── app/
│   ├── main.py                              # Đăng ký 4 Dishka providers & mount 4 routers (/api/v1/...)
│   ├── core/
│   │   └── deps.py                          # Viết lại 100% Async AuthPrincipal resolver (JWT + API Key, 0 ContextVar)
│   ├── worker/
│   │   └── main.py                          # Đăng ký Outbox handlers cho UserRegisteredEvent, AccountCreatedEvent, PasswordResetRequestedEvent
│   ├── user/                                # Tier 1 (depends_on: [])
│   │   ├── contracts.py                     # Mở rộng UserQueryPort (by email / phone)
│   │   ├── domain/                          # User AggregateRoot, UserStatus, value_objects, monthly_stats
│   │   ├── application/
│   │   │   ├── commands/                    # create_user, update_user, update_me, update_avatar, deactivate_user, import_users
│   │   │   ├── queries/                     # list_users, get_user_by_id, list_user_options
│   │   │   ├── dtos.py
│   │   │   └── user_import_parser.py
│   │   ├── infrastructure/                  # Isolated UserModel, AsyncUserRepository, SqlUserQueryPort
│   │   ├── controller.py
│   │   └── providers.py
│   ├── rbac/                                # Tier 2 (depends_on: ["user"])
│   │   ├── contracts.py                     # Mở rộng RbacAssignmentPort (set_user_roles)
│   │   ├── domain/                          # Role AggregateRoot, Permission, RoleApiKey
│   │   ├── application/
│   │   │   ├── commands/                    # create/update/delete role & permission, assign/remove perm, set_user_roles, create/revoke api_key
│   │   │   ├── queries/                     # list/get roles, list permissions, get_user_roles, list_role_api_keys
│   │   │   └── dtos.py
│   │   ├── infrastructure/                  # Isolated Role/Permission/RolePermission/RoleApiKey/UserRoleModel, AsyncRepos, SqlRbacQueryPort, SqlRbacAssignmentPort
│   │   ├── controller.py
│   │   └── providers.py
│   ├── team/                                # Tier 2 (depends_on: ["user"])
│   │   ├── contracts.py
│   │   ├── domain/                          # Team AggregateRoot
│   │   ├── application/
│   │   │   ├── commands/                    # create_team, update_team, delete_team
│   │   │   ├── queries/                     # list_teams, get_team_by_id, list_team_options
│   │   │   └── dtos.py
│   │   ├── infrastructure/                  # Isolated TeamModel & TeamMemberModel, AsyncTeamRepository, SqlTeamQueryPort
│   │   ├── controller.py
│   │   └── providers.py
│   └── auth/                                # Tier 3 (depends_on: ["user", "rbac"])
│       ├── contracts.py
│       ├── domain/                          # Account AggregateRoot, TokenService, password helpers
│       ├── application/
│       │   ├── commands/                    # authenticate, authenticate_zalo_phone, refresh_token, change_password, forgot_password, create_account
│       │   ├── queries/                     # get_me
│       │   ├── event_handlers/              # on_user_registered, on_account_created, on_password_reset_requested
│       │   └── dtos.py
│       ├── infrastructure/                  # Isolated AccountModel, AsyncAccountRepository, JwtTokenVerifierPort
│       ├── controller.py
│       └── providers.py
└── tests/
    └── integration/
        └── phase3/                          # Bộ integration tests Full Async cho user, rbac, team, auth & worker outbox
```

**Structure Decision**: Áp dụng cấu trúc Modular Monolith + CQRS (`application/commands/` và `application/queries/`) thống nhất cho cả 4 phân hệ tầng đáy trong `backend/app/`, xóa sạch các file legacy `use_cases.py` và `account_notification_handler.py` cũ sau khi thay thế xong.

## Complexity Tracking

Không có vi phạm Hiến pháp nào cần giải trình.
