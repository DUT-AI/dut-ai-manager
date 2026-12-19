<!--
Sync Impact Report:
- Version: v1.15.0 -> v2.0.0 (MAJOR: Post-7-Phase Greenfield Architecture Overhaul)
- Ratification Date: 2026-09-25
- Last Amended: 2026-12-19
- Principles modified:
  - I. Clean Architecture & Practical DDD Boundaries -> I. Strict Modular Monolith, 10-Tier DAG & Clean DDD Boundaries (MUST) (locks 16-module tach.toml DAG, zero cross-module internal/ORM imports, contracts.py boundary)
  - II. Dependency Injection with Dishka -> II. Dependency Injection with Dishka & Explicit AuthPrincipal (Zero ContextVar) (MUST) (bans ContextVar, mandates immutable AuthPrincipal across Gateway & Worker)
  - IV. Event-Driven Decoupling & Asynchronous Handlers -> IV. 100% Native Async, Explicit AsyncUnitOfWork & Transactional Outbox Worker (MUST) (replaces legacy EventBus & sync DB/APScheduler with AsyncSession, nest-safe AsyncUnitOfWork, OutboxRelayRunner, and Redis-elected Leader WorkerCronCoordinator)
  - V. API Backward Compatibility & Non-Null Contract DTOs -> V. Unified DomainError Hierarchy, Sensitive Redaction & Frozen Non-Null DTOs (MUST) (bans HTTPException/BadRequestException in application/, mandates DomainError + redact_sensitive_data + Pydantic V2 ConfigDict(frozen=True))
  - VI. Idempotency & Network Resilience -> VI. Idempotency, Concurrency Safety, State Machines & Immutable Ledgers (MUST) (adds FOR UPDATE + version locking, explicit state-machine transitions, append-only CHARGE/WAIVER & AWARD/REVERSAL ledgers with atomic monthly_user_stats sync)
  - VII. Strict Single-Responsibility Use Cases -> VII. Pragmatic CQRS & Strict Single-Responsibility Handlers (MUST) (replaces *_use_case.py with application/commands/ and application/queries/, plus Pure Read Modules like report)
  - XV. Unified Client Networking & Fail-Fast Session Renewal -> Updated 401 contract reference from BadRequestException(status_code=401) to AuthenticationRequiredError (HTTP 401)
  - XVIII. Autonomous Agent & ReAct Reasoning Separation -> Reinforced Principal-Scoped Tools calling only contracts.py Ports
- Added sections: None (all 20 Core Principles preserved and modernized)
- Removed sections: None
- Follow-up TODOs: None
-->

# DUT AI Manager Constitution

## Core Principles

### I. Strict Modular Monolith, 10-Tier DAG & Clean DDD Boundaries (MUST)
All 16 business modules in `dut-ai-manager` (`user`, `rbac`, `team`, `auth`, `meeting`, `homework`, `duty`, `permission_request`, `violation`, `bonus_point`, `zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`) MUST strictly adhere to the 10-tier acyclic DAG declared in `backend/tach.toml`:
- **Zero Cross-Module Internal Imports**: Module A MUST NEVER import `domain/`, `application/`, or `infrastructure/` (including ORM models or repositories) of Module B. All cross-module interactions MUST go exclusively through `app.<module>.contracts` (`*QueryPort`, `*Port`, frozen DTOs, and `IntegrationEvent`s) and ONLY toward lower-tier modules declared in `tach.toml`.
- **Isolated ORM Models**: SQLAlchemy ORM models MUST NOT declare cross-module `relationship(...)` or import ORM classes from other modules. Cross-module display enrichment MUST use public `*QueryPort` contracts.
- **Strict Layer Purity**:
  - **Domain Layer (`domain/`)**: Pure `AggregateRoot`, Entities, Value Objects, Domain Policies, and Domain Services. MUST have ZERO imports from `fastapi`, `starlette`, `sqlalchemy`, or external HTTP clients.
  - **Application Layer (`application/`)**: Dedicated `commands/`, `queries/`, and `event_handlers/` orchestrating domain logic, `AsyncUnitOfWork`, and contract ports. MUST have ZERO imports from `fastapi`, `starlette`, or `sqlalchemy`.
  - **Infrastructure Layer (`infrastructure/`)**: Isolated SQLAlchemy 2.0 ORM models (`to_entity()` / `from_entity()`), async repositories, SQL query projections, and external async clients (`httpx.AsyncClient`, MinIO, Discord, Zalo, Web Push).
  - **Presentation Layer (`controller.py`, `schemas.py`)**: Thin FastAPI routers delegating directly to Dishka-injected Command/Query Handlers.

### II. Dependency Injection with Dishka & Explicit `AuthPrincipal` (Zero `ContextVar`) (MUST)
- **Dishka DI Everywhere**: All repositories, ports, handlers, and external clients MUST be registered in module `providers.py` and wired into both the FastAPI Gateway (`app/main.py`) and the Dedicated Worker (`app/worker/main.py`), resolved via `@inject` and `FromDishka[...]`. Ad-hoc instantiation of repositories or services inside controllers or handlers is strictly forbidden.
- **Explicit Immutable `AuthPrincipal`**: Every protected endpoint, cross-module port requiring authorization, and AI Agent tool MUST receive the immutable `AuthPrincipal` (`app/core/principal.py`, exposing `is_superuser`, `permissions`, `has_permission`, `has_any_permission`, `has_all_permissions`, `can_access_user_resource`, `require_user_resource_access`, `user_id`) explicitly. Authorization MUST rely on `is_superuser` and the permission catalog only — never on role names.
- **Permanent Ban on `ContextVar` Globals**: Implicit request-scoped globals (`app/core/context.py`, `get_current_user_id`, `set_request_container`) are strictly forbidden and locked in `tach.toml`'s `forbidden_legacy_files`.

### III. Enterprise UTC Storage & Vietnam Display Integrity (MUST)
All backend models, domain entities, background jobs, and database tables MUST store, process, and compare timestamps using **Timezone-Aware UTC** (`datetime.now(UTC)` and `DateTime(timezone=True)` / `TIMESTAMPTZ`):
- **Zero Naive Datetimes**: Naive datetime usage is strictly prohibited across application code and enforced via Ruff `DTZ`.
- **Client Ingestion**: Inbound API requests accept naive or aware strings. Naive inputs are interpreted as Vietnam local time (`Asia/Ho_Chi_Minh`, UTC+7) and normalized into timezone-aware UTC via `UtcDateTime` (`app.shared.domain.datetime_types`).
- **Date/Month Calculations**: Periodic jobs and monthly ledger/stats aggregations MUST explicitly project from UTC to Vietnam timezone: `dt.astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))`.
- **Display Layer**: Dates are returned in ISO 8601 UTC or formatted to `Asia/Ho_Chi_Minh` on client interfaces and notification channels.

### IV. 100% Native Async, Explicit `AsyncUnitOfWork` & Transactional Outbox Worker (MUST)
- **100% Native Async I/O**: All database access MUST use `AsyncEngine` (`psycopg` v3) + `AsyncSession`, and all outbound HTTP integrations (Zalo, Quiz API, LLM) MUST use `httpx.AsyncClient` (blocking SDKs such as `smtplib` or `pywebpush` MUST be awaited via `asyncio.to_thread` inside Worker tasks, never fire-and-forget `asyncio.create_task`). Legacy synchronous `Session` (`app/core/database.py`) and `requests` are permanently banned.
- **Explicit Nest-Safe `AsyncUnitOfWork`**: Every write operation MUST execute inside `async with uow:` (`SqlAlchemyAsyncUnitOfWork`). Nested `async with uow:` blocks (e.g., cross-module facade calls inside a command) MUST flush without committing early so that the outermost `await uow.commit()` persists all entity changes and `outbox_events` atomically in a single PostgreSQL transaction.
- **Transactional Outbox & Dedicated Worker**: All side effects (notifications, cross-module reactions, account provisioning, emails) MUST be emitted as `IntegrationEvent`s stored atomically in `outbox_events` and processed by the Dedicated Worker (`app/worker/main.py` via `OutboxRelayRunner` using `FOR UPDATE SKIP LOCKED`, exponential backoff, `DEAD_LETTER`, and Replay CLI). Static in-process `EventBus` (`app/shared/domain/event_bus.py`) is permanently banned.
- **Single-Leader Worker Cron**: All scheduled/periodic scans MUST run ONLY on the single Redis-elected Leader Worker (`WorkerCronCoordinator`). Running APScheduler inside the Web Gateway (`app/core/scheduler.py`) is permanently banned.

### V. Unified `DomainError` Hierarchy, Sensitive Redaction & Frozen Non-Null DTOs (MUST)
- **Pure `DomainError` Only**: Domain and Application layers MUST raise only pure `DomainError` subclasses (`app/shared/domain/exceptions.py`: `ValidationDomainError`, `BusinessRuleViolationError`, `EntityNotFoundError`, `ResourceConflictError`, `CapacityExceededError`, `ConcurrencyConflictError`, `AuthenticationRequiredError`, `ForbiddenError`, `InvalidStateTransitionError`). Raising `HTTPException` or `BadRequestException` inside `domain/` or `application/` is strictly forbidden.
- **Gateway Error Translation & Log Redaction**: Global exception handlers in `app/main.py` MUST translate `DomainError` into standardized `ApiResponse` envelopes and automatically mask sensitive fields (`password`, `temporary_password`, `reset_token`, `access_token`, `refresh_token`, `api_key`, `secret`) via `redact_sensitive_data`.
- **Frozen Non-Null Pydantic V2 DTOs**: All DTOs and contracts MUST use Pydantic V2 `ConfigDict(frozen=True)` (legacy `class Config:` is banned) and enforce Non-Null Contracts for known relationships.

### VI. Idempotency, Concurrency Safety, State Machines & Immutable Ledgers (MUST)
- **Idempotency**: Network-sensitive endpoints (ESP32/QR check-in, SePay/Zalo webhooks) and ALL Worker Outbox Consumers MUST be idempotent under at-least-once delivery.
- **Concurrency Safety**: Seat/roster and payment mutations MUST serialize via `SELECT ... FOR UPDATE` (locking multiple rows in deterministic `min(id), max(id)` order to prevent deadlocks) combined with optimistic `version` checks.
- **Explicit State Machines & Append-Only Ledgers**: Approval workflows (`permission_request`: `SUBMITTED -> APPROVED | REJECTED -> CANCELLED`) and point/violation ledgers (`violation`: `CHARGE`/`WAIVER`; `bonus_point`: `AWARD`/`REVERSAL`) MUST expose explicit v2 actions (`approve`, `reject`, `cancel`, `waive`, `reverse`) rather than mutating or soft-deleting historical records, protected by DB partial unique constraints and atomic `monthly_user_stats` UPSERTs via `UserMonthlyStatsPort`.

### VII. Pragmatic CQRS & Strict Single-Responsibility Handlers (MUST)
Every module's `application/` layer MUST separate writes from reads with strict single-responsibility files:
- **Commands (`application/commands/`)**: One file per `*CommandHandler` class exposing a single `async def execute(...)` method, mutating Aggregate Roots inside `AsyncUnitOfWork`.
- **Queries (`application/queries/`)**: One file per `*QueryHandler` class exposing a single `async def execute(...)` method, returning frozen Read DTOs via Pure Async SQL Projections (or delegating evaluation to Domain SSOT where required by Principle XIX).
- **Pure Read Modules**: Analytics/reporting modules (`report`) MUST NOT create fake Write Entities or Write Repositories; implement direct Async SQL Analytics Queries.
- **No Monolithic `use_cases.py`**: Bundling unrelated operations into a single `use_cases.py` file is strictly prohibited. All `application/__init__.py` or subpackage `__init__.py` files MUST explicitly export handlers via `__all__`.

### VIII. Frontend Component Modularity & Single-Responsibility UI (MUST)
All frontend features in `frontend/src/features/` MUST adhere to modular component architecture:
- **Strict Separation of Subcomponents**: Monolithic page or drawer files declaring multiple internal components (Modals, Form Modals, Tables, Mobile Lists, Timelines, Overview/Stats Cards) within a single file are strictly prohibited.
- **Dedicated Components Directory**: Subcomponents MUST be placed into individual files inside the feature's `components/` folder and exported cleanly via `components/index.ts`.
- **Orchestrator Role for Pages and Drawers**: Page and drawer components MUST act solely as orchestrators (managing query/mutation hooks, routing/modal visibility state, and top-level filter states), delegating presentation and table rendering to dedicated subcomponents.
- **Transparent Data Presentation & Pagination**: All data tables (`Table`) displaying business records MUST configure explicit pagination with `defaultPageSize >= 20`, `pageSizeOptions: ['10', '20', '50', '100']`, `showSizeChanger: true`, and `showTotal` indicators.

### IX. Pure Composition & Domain Services Over Base Handlers (MUST)
Reusable business operations across handlers MUST be modeled as dedicated **Domain Services** (e.g., `TokenService`, `AttendancePolicy`, `ApprovalPolicy`, `Agent`) or pure stateless utility functions:
- **Prohibition of Base Handlers / Base Use Cases**: Creating generic/abstract base handler classes solely to share helper methods or inject a bundle of common repositories is strictly prohibited. Each handler MUST declare explicit, minimal dependencies in `__init__`.
- **Favor Composition Over Inheritance**: Handlers requiring shared domain logic MUST inject or invoke domain services directly via Dishka DI.
- **Independence & Modularity**: Each handler must remain self-contained and easily testable in isolation.

### X. Zero Redundant Backward Compatibility & Contextual Field Ownership (MUST)
Both backend and frontend codebases MUST NOT retain redundant backward-compatibility layers, duplicate function aliases, or misplaced data fields:
- **Prohibition of Internal Aliases**: Never create redundant re-exports or aliases merely to avoid updating callers.
- **Refactor Call Sites Directly**: When renaming, refactoring, or consolidating functions, hooks, DTOs, or services, all consuming callers MUST be updated directly to use the canonical identifier.
- **Contextual Field Ownership & Single Source of Truth**: Every domain attribute MUST reside strictly on the entity that owns its lifecycle and business rules (e.g., per-assignee deadlines on `homework_assignees`, self-contained seat flags `has_excused_absence`/`excused_late_until` on `meeting_participants`).
- **Immediate Removal of Legacy Columns & Files**: Legacy columns, dead endpoints, and obsolete files MUST be cleanly removed via migrations or deletion gates rather than maintained in parallel.

### XI. Plain Text Notifications & Clean Channel Presentation (MUST)
All notification messages dispatched across channels (`Zalo Bot`, `Discord Bot/Embeds`, `In-App Notifications`, `Web Push`) MUST be formatted as clean plain text:
- **Strict Prohibition of Raw Markdown**: Raw markdown formatting symbols such as `**bold**`, `*italic*`, `` `inline_code` ``, and `[label](url)` are strictly forbidden in `NotificationPayload` titles, content, and field values.
- **Visual Structure & Emoji Hierarchy**: Visual readability MUST be achieved through structured line breaks (`\n`), bullet points (`•`), capitalized category headings, and standard emojis (`📢`, `⏰`, `👤`, `📅`, `👉`, `•`, `⚠️`).
- **Direct Navigation Links**: Actionable links MUST be specified via `action_url` or rendered as plain URLs prefixed with descriptive action labels.

### XII. Server-Driven Filtering & Pagination Cohesion (MUST)
All data-listing views backed by server-side pagination (`LIMIT/OFFSET` or cursor-based) MUST strictly delegate filtering to the backend:
- **Prohibition of Hybrid/Client-Side Filtering on Server Pages**: Client-side filtering over pre-paginated responses is strictly forbidden.
- **Full Backend Query Parameterization**: All filter criteria (`role`, `status`, `category`, `date ranges`, `search terms`) MUST be passed as query parameters down to the SQL `WHERE` clauses.
- **Synchronous Page Reset**: Frontend filter state updates MUST reset the active page number to `1`.

### XIII. Structured Generic Payload & Absolute Type Safety (MUST)
Entities requiring category-specific or polymorphic business data (e.g., `PermissionRequest`, `HomeworkSubmission`, `CleaningDuty.checklist`) MUST use structured JSON payloads managed by strict Strategy and Value Object patterns:
- **Prohibition of Loose Dictionaries and Dynamic Attributes**: Declaring `dict[str, Any]` in domain entities, repositories, or schemas is strictly forbidden. Using dynamic attribute access (`getattr(obj, "field")`, `hasattr(...)`) to bypass static typing is strictly banned.
- **Pydantic Discriminated Unions as Value Objects**: All payload variants MUST be modeled as strongly typed, immutable Value Objects (`ConfigDict(frozen=True)`), unified via Pydantic Discriminated Unions where polymorphic.
- **Explicit Safe Type Casting**: Raw database/JSON data MUST be deserialized and validated through strongly typed `TypeDecorator`s or dedicated parsers; `# type: ignore` is strictly prohibited.

### XIV. No Fake Optionals & Fail-Fast Parameter Contracts (MUST)
All dependencies, parameters, and attributes required for business logic or operational correctness MUST be declared as strict, non-nullable types without default `None`:
- **Strict Constructor & Function Contracts**: Constructors (`__init__`), event handlers, domain helpers, and repository methods MUST NOT accept `Type | None = None` for mandatory collaborators.
- **Strict Prohibition of False Defensive Code**: Writing `if not self.repo: return None` for mandatory collaborators is strictly prohibited.
- **Fail-Fast Behavior & No Dummy Defaults**: Missing required arguments MUST fail immediately rather than fabricating dummy fallback values. Separate Write DTOs (`*Create`, `*Update`) from canonical Read DTOs and Entities.

### XV. Unified Client Networking & Fail-Fast Session Renewal (MUST)
All client-to-server communication and session renewal mechanisms MUST follow strict canonical networking and fail-fast authentication contracts:
- **Canonical Client Instance**: All HTTP network communication on `frontend/` MUST flow through `axiosInstance`. Ad-hoc `fetch()`, isolated `axios` instances, or manual `localStorage` token headers are strictly forbidden.
- **Single-Flight & Queued Silent Refresh**: Token renewal MUST execute silently via single-flight locking (`isRefreshing`) and a FIFO queue (`failedQueue`) with `_retry = true`.
- **Fail-Fast HTTP 401 & Guest Protection**: Missing credentials and expired sessions MUST raise `AuthenticationRequiredError` (translated to HTTP `401 Unauthorized` by the Gateway), strictly prohibiting HTTP 200 `{ is_success: false }` auth failures.
- **Environment-Aware Cookie Security & Active Account Integrity**: Auth cookies (`access_token`, `refresh_token`) MUST enforce `HttpOnly`, `SameSite=Lax`, and dynamic `Secure` flags bound to `settings.ENVIRONMENT == "production"`. Token verification and renewal MUST validate `user.is_active`.

### XVI. Single Source of Truth API Contracts & Automated Type Synchronization (MUST)
Tất cả giao tiếp dữ liệu giữa Backend và Client (`frontend/`) MUST tuân thủ nguồn chân lý duy nhất:
- **Backend OpenAPI as Single Source of Truth**: Pydantic V2 DTOs của Backend và đặc tả OpenAPI (`/api/v1/openapi.json`) là nguồn chân lý duy nhất cho toàn bộ cấu trúc dữ liệu gửi và nhận.
- **Zero Manual Type Duplication**: Cấm viết tay các interface/type trùng lặp trên Frontend; mọi kiểu API phải được sinh tự động qua `npm run generate:api` (`openapi-typescript` $\rightarrow$ `src/types/api.generated.d.ts`).
- **Strict Generic Envelope Extraction**: Client API services và React Query hooks phải dùng generic helpers chuẩn hóa (`Schema<T>`, `ApiData<...>`) trên `ApiResponse[T]`.

### XVII. Strongly-Typed Storage & Zero Raw Dictionary Columns (MUST)
Tất cả các cột dữ liệu phức tạp dạng JSON/JSONB trong SQLAlchemy ORM và Domain Entities MUST được định kiểu mạnh:
- **Strict Prohibition of Raw Dictionaries in ORM & Entities**: Cấm khai báo `dict[str, Any]` hoặc `list[dict]` trong `Mapped[...]` của ORM Models và Domain Entities.
- **Automated Pydantic `TypeDecorator`**: Các cột JSON phức tạp (`permission_requests.payload`, `homework_submissions.details`, `cleaning_duties.checklist`, `chat_messages.metadata_info`) MUST dùng SQLAlchemy `TypeDecorator` tự động serialize/deserialize sang Pydantic Value Objects.

### XVIII. Autonomous Agent & Principal-Scoped ReAct Separation (MUST)
Tất cả quy trình suy luận của AI / LLM Agent (`chatbot`) MUST tuân thủ phân tách Domain-Driven Design và bảo mật theo chủ thể:
- **Thin Orchestrator Command Handler**: `SendChatMessageCommandHandler` chỉ là Thin Orchestrator (nạp/tạo phiên và lưu tin nhắn qua `AsyncUnitOfWork`, ủy quyền vòng lặp ReAct hoàn toàn cho Domain Service `Agent`, và stream SSE).
- **Dedicated Agent Domain Service**: Vòng lặp ReAct (`run_stream`), `ContextBudgetPolicy`, loop guard và tool dispatching MUST nằm hoàn toàn trong `app/chatbot/domain/agent.py` và các Value Objects bất biến, không duck-typing (`hasattr`/`callable`).
- **Principal-Scoped Tools Only**: Toàn bộ AI Tools MUST nhận `AuthPrincipal` bắt buộc và CHỈ gọi qua `contracts.py` Ports của các tầng dưới (tuyệt đối không chạy SQL tự do hay import repository nội bộ module khác), khóa chặt phân quyền tới từng dòng dữ liệu.
- **Anti-Hallucination & Tool Execution Nudge**: Vòng lặp ReAct phải ngăn mô hình hứa suông mà không phát `tool_calls`.

### XIX. Single Source of Truth & Zero Fallback Logic (MUST)
Tất cả các quyết định nghiệp vụ (đánh giá nộp bài `Homework.evaluate_submissions`, tính ghế trống `Meeting.available_seats`, chuyển trạng thái `PermissionRequest`) MUST tuân thủ Nguồn chân lý duy nhất (SSOT):
- **Aggregate Root as Sole Decision Maker**: Aggregate Root là nơi DUY NHẤT nắm giữ và thực thi quy tắc đánh giá; tầng Application KHÔNG ĐƯỢC tạo nhánh fallback hai đường hay truy vấn song song để tính lại.
- **Elimination of Defensive Runtime Type Checking**: Cấm dùng kiểm tra kiểu thời gian chạy thừa thãi (`isinstance(..., dict)`, `hasattr(...)`) để che đậy static typing lỏng lẻo.
- **True Test Mocking Integrity**: Mọi unit/integration test phải mock chính xác hợp đồng thật của collaborator theo luồng SSOT.

### XX. Zero Linter & Static Check Suppression (`# noqa` Prohibition) (MUST)
Tất cả mã nguồn Backend, Frontend và kiểm thử MUST tuân thủ trung thực các bộ kiểm tra tĩnh và linter (`ruff`, `ty`, `eslint`, `tsc`), nghiêm cấm mọi hình thức che giấu hoặc bỏ qua cảnh báo:
- **Strict Prohibition of `# noqa`**: Cấm tuyệt đối việc sử dụng `# noqa` (dù ghi chung chung `# noqa` hay chỉ định mã rule như `# noqa: BLE001`, `# noqa: C901`, `# noqa: E501`, `# noqa: F401`, `# noqa: DTZ007`) trong bất kỳ trường hợp nào để vượt qua linter.
- **Fix the Root Cause, Never Suppress**: Khi linter hoặc type-checker báo lỗi, lập trình viên MUST tái cấu trúc mã nguồn (tách hàm nhỏ, bắt đúng lớp ngoại lệ cụ thể, sửa import/kiểu tĩnh, chuẩn hóa UTC) để thỏa mãn rule một cách thực chất.
- **No `# type: ignore` Escape Hatches**: Kết hợp với Nguyên tắc XIII, nghiêm cấm dùng `# type: ignore`, `@ts-ignore`, hoặc `@ts-expect-error`.

## Security & Compliance Standards

1. **Zero Secret Leakage**: No hardcoding of passwords, JWT secrets, Discord/Zalo tokens, MinIO/VAPID credentials, SePay secrets, or LLM API keys. All secrets MUST be read via `app.core.config.Settings` and masked in logs via `redact_sensitive_data`.
2. **Permission-Catalog RBAC & Principal Isolation**: All administrative, modification, and cross-user read endpoints MUST enforce permission codes from the code-first `PermissionSpec` catalog (`app/core/permissions.py`) via `AuthPrincipal.is_superuser` / `AuthPrincipal.has_permission` plus ownership checks. Authorization MUST NOT branch on role names (`has_any_role`, `is_manager`, `roles_lower` are forbidden).
3. **Webhook & File Upload Hardening**: Webhooks (SePay, Zalo) MUST verify signatures/tokens using `secrets.compare_digest` and process events idempotently; file uploads MUST validate MIME types and use secure MinIO paths.
4. **Cookie & Session Hardening**: Auth cookies MUST be `HttpOnly`, `SameSite=Lax`, with dynamic `Secure` in production, and all token verification/renewal MUST enforce `user.is_active`.

## Development Workflow & Quality Gates

1. **Architecture & Static Gates**: Every change MUST pass `pytest tests/architecture/ tests/unit/architecture/` (16/16 modules enforced on `backend/tach.toml`), `ruff check app/`, `ty check`, and `0` occurrences of `# noqa`, `hasattr(`, `getattr(`, `# type: ignore`, or `class Config:` across `backend/app/`.
2. **Real-Database Integration & Concurrency Verification**: Critical flows (capacity locking, Outbox relay/retry/replay, immutable ledgers, Principal isolation) MUST be verified against real PostgreSQL (`tests/integration/phase2/` through `phase7/`).
3. **Migration Integrity**: Database schema modifications MUST include reversible Alembic migrations with **Alembic Revision IDs $\le 32$ characters** (PostgreSQL `alembic_version.version_num VARCHAR(32)` constraint).
4. **Frontend Contract & Production Build Validation**: Backend API changes MUST regenerate `frontend/src/types/api.generated.d.ts` via `npm run generate:api` and pass `cd frontend && npx tsc -b && npm run build` with 0 errors.

## Governance

1. **Constitution Authority**: This Constitution is the supreme architectural and engineering contract for `dut-ai-manager`. All specifications, implementation plans, tasks, and `/speckit-converge` audits MUST enforce its principles.
2. **Amendments**: Amendments require explicit documentation, semantic version bumping, and rationale in the Sync Impact Report.
3. **Versioning**:
   - **MAJOR**: Breaking redefinitions of architectural boundaries or core engineering paradigms.
   - **MINOR**: Addition of new principles or materially expanded quality gates.
   - **PATCH**: Clarifications, wording refinements, or typo fixes.

**Version**: 2.0.1 | **Ratified**: 2026-09-25 | **Last Amended**: 2026-12-20
