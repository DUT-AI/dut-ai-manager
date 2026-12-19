.PHONY: help install dev build start stop restart logs clean \
        backend-install backend-dev backend-test backend-test-cov backend-lint backend-format backend-typecheck \
        backend-test backend-test-integration backend-migrations-check backend-quality \
        frontend-install frontend-dev frontend-build frontend-preview frontend-format frontend-lint frontend-typecheck \
        frontend-generate-api ci-check \
        worker-install worker-lint worker-check

export PATH := $(HOME)/.local/bin:$(PATH)

# Colors
GREEN := \033[0;32m
NC := \033[0m

help: ## Show this help
	@echo "Usage: make [target]"
	@echo ""
	@echo "Targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-15s$(NC) %s\n", $$1, $$2}'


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

backend-test: ## Run backend tests
	cd backend && uv run pytest

backend-test-cov: ## Run backend tests with code coverage report
	cd backend && uv run pytest --cov=app --cov-report=term-missing

backend-lint: ## Lint backend code
	cd backend && uv run ruff check . --fix

backend-format: ## Format backend code
	cd backend && uv run ruff format .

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

frontend-lint: ## Lint frontend code
	cd frontend && npm run lint

frontend-typecheck: ## Kiểm tra kiểu tĩnh TypeScript cho toàn bộ frontend
	cd frontend && npm run typecheck

frontend-generate-api: ## Sinh TypeScript types từ FastAPI OpenAPI đang chạy
	@curl -s -f http://127.0.0.1:8001/api/v1/openapi.json > /dev/null 2>&1 || { printf "\033[0;31m❌ Lỗi: Backend server chưa khởi động tại http://127.0.0.1:8001.\nVui lòng khởi động backend bằng lệnh 'make backend-dev' trước khi sinh types!\033[0m\n"; exit 1; }
	cd frontend && npm run generate:api


# ==================== All ====================
install: backend-install frontend-install ## Install all dependencies


backend-quality: ## Run full backend quality gate (format + lint + typecheck + tests)
	cd backend && make quality

backend-lint: ## Lint backend (no autofix)
	cd backend && uv run ruff check app tests

backend-format: ## Format backend code
	cd backend && uv run ruff format app tests

backend-typecheck: ## Static type check backend app/
	cd backend && uv run ty check app

backend-test: ## Run backend unit + api tests (DB theo .env)
	cd backend && uv run pytest -q tests/architecture tests/unit tests/api

backend-test-integration: ## Run backend integration tests (cần Postgres + Redis)
	cd backend && uv run pytest -q tests/integration

backend-migrations-check: ## Apply all migrations against the DB in .env
	cd backend && uv run alembic upgrade head

# ==================== Worker ====================
worker-install: ## Install worker dependencies
	cd worker && uv sync

worker-lint: ## Lint standalone arq worker package
	cd worker && uvx ruff check worker_app

worker-check: ## Import smoke test for worker settings/jobs
	cd worker && uv run python -c "import worker_app.settings, worker_app.jobs, worker_app.cron_jobs; print('worker ok')"

# ==================== CI mirror ====================
ci-check: backend-lint backend-typecheck backend-test backend-migrations-check worker-lint worker-check frontend-lint frontend-build ## Chạy đúng những gì CI chạy