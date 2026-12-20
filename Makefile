.PHONY: help install dev build start stop restart logs clean \
        backend-install backend-dev backend-test backend-test-unit backend-test-integration backend-test-cov \
        backend-lint backend-format backend-typecheck backend-migrations-check backend-quality \
        frontend-install frontend-dev frontend-build frontend-preview frontend-format frontend-lint frontend-typecheck \
        frontend-test-e2e frontend-generate-api \
        worker-install worker-lint worker-check \
        test-all ci-check

export PATH := $(HOME)/.local/bin:$(PATH)

# Colors
GREEN := \033[0;32m
NC := \033[0m

help: ## Show this help
	@echo "Usage: make [target]"
	@echo ""
	@echo "Targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-24s$(NC) %s\n", $$1, $$2}'


migrate-create: ## Create a new migration (usage: make migrate-create msg="description")
	cd backend && uv run alembic revision --autogenerate -m "$(msg)"

migrate-up: ## Apply all migrations
	cd backend && uv run alembic upgrade head

migrate-down: ## Rollback last migration
	cd backend && uv run alembic downgrade -1

migrate-history: ## Show migration history
	cd backend && uv run alembic history

migrate-current: ## Show current migration
	cd backend && uv run alembic current

seed-db: ## Seed permissions from enums into database
	cd backend && uv run python -m app.scripts.seed_permissions

# ==================== Backend ====================
backend-install: ## Install backend dependencies
	cd backend && uv sync

backend-dev: ## Backend dev server — Postgres lấy từ .env (dùng tunnel: đặt POSTGRES_SERVER=localhost trong .env)
	cd backend && uv run python -m uvicorn app.main:create_app --factory --reload --host 0.0.0.0 --port 8001

backend-test: ## Run full backend test suite in a single pytest session
	cd backend && uv run pytest -q tests

backend-test-unit: ## Run fast backend architecture + unit + api tests
	cd backend && uv run pytest -q tests/architecture tests/unit tests/api

backend-test-integration: ## Run backend integration tests (cần Postgres + Redis)
	cd backend && uv run pytest -q tests/integration

backend-test-cov: ## Run backend tests with code coverage report
	cd backend && uv run pytest --cov=app --cov-report=term-missing tests

backend-quality: ## Run full backend quality gate (format + lint + typecheck + tests)
	cd backend && make quality

backend-lint: ## Lint backend (no autofix)
	cd backend && uv run ruff check app tests

backend-format: ## Format backend code
	cd backend && uv run ruff format app tests

backend-typecheck: ## Static type check backend app/
	cd backend && uv run ty check app

backend-migrations-check: ## Apply all migrations against the DB in .env
	cd backend && uv run alembic upgrade head

# ==================== Frontend ====================
frontend-install: ## Install frontend dependencies
	cd frontend && npm install

frontend-dev: ## Run frontend development server
	cd frontend && npm run dev

frontend-build: ## Build frontend for production
	cd frontend && npm run build

frontend-preview: ## Preview production build
	cd frontend && npm run preview

frontend-format: ## Tự động dọn dẹp import thừa và format code frontend
	cd frontend && npm run format

frontend-lint: ## Lint frontend code (cached)
	cd frontend && npm run lint

frontend-typecheck: ## Kiểm tra kiểu tĩnh TypeScript cho toàn bộ frontend
	cd frontend && npm run typecheck

frontend-test-e2e: ## Run frontend Playwright E2E tests in parallel
	cd frontend && npm run test:e2e

frontend-generate-api: ## Sinh TypeScript types từ FastAPI OpenAPI đang chạy
	@curl -s -f http://127.0.0.1:8001/api/v1/openapi.json > /dev/null 2>&1 || { printf "\033[0;31m❌ Lỗi: Backend server chưa khởi động tại http://127.0.0.1:8001.\nVui lòng khởi động backend bằng lệnh 'make backend-dev' trước khi sinh types!\033[0m\n"; exit 1; }
	cd frontend && npm run generate:api

# ==================== Worker ====================
worker-install: ## Install worker dependencies
	cd worker && uv sync

worker-lint: ## Lint standalone arq worker package
	cd backend && uv run ruff check ../worker/worker_app

worker-check: ## Import smoke test for worker settings/jobs
	cd worker && uv run python -c "import worker_app.settings, worker_app.jobs, worker_app.cron_jobs; print('worker ok')"

# ==================== All & CI mirror ====================
install: backend-install worker-install frontend-install ## Install all dependencies

test-all: ## Run full system test suite (backend + worker + frontend) in parallel
	@set -e; \
	( $(MAKE) backend-test ) & p1=$$!; \
	( $(MAKE) worker-check ) & p2=$$!; \
	( $(MAKE) frontend-test-e2e ) & p3=$$!; \
	status=0; \
	wait $$p1 || status=1; \
	wait $$p2 || status=1; \
	wait $$p3 || status=1; \
	exit $$status

ci-check: ## Chạy song song toàn bộ CI checks (backend + worker + frontend)
	@set -e; \
	( $(MAKE) backend-lint && $(MAKE) backend-typecheck && $(MAKE) backend-migrations-check && $(MAKE) backend-test ) & p1=$$!; \
	( $(MAKE) worker-lint && $(MAKE) worker-check ) & p2=$$!; \
	( $(MAKE) frontend-lint && $(MAKE) frontend-build ) & p3=$$!; \
	status=0; \
	wait $$p1 || status=1; \
	wait $$p2 || status=1; \
	wait $$p3 || status=1; \
	exit $$status
