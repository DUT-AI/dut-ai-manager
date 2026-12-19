.PHONY: quality format lint typecheck test test-unit test-integration test-cov bandit safety

# Toàn bộ chất lượng bắt buộc phải pass trước khi merge (giống CI job backend).
quality: format lint typecheck test

format:
	uv run ruff format app tests

lint:
	uv run ruff check app tests

typecheck:
	uv run ty check app --exclude alembic/ --exclude tests/ --exclude scripts/ --exclude app/scripts/ --force-exclude

test: test-unit test-integration

test-unit:
	uv run pytest -q tests/architecture tests/unit tests/api

test-integration:
	uv run pytest -q tests/integration

test-cov:
	uv run pytest -q --cov=app --cov-report=term-missing tests

# Không nằm trong gate CI: chạy on-demand bằng tool bên ngoài project env.
bandit:
	uvx bandit -r app

# Dùng `check` (open DB) để chạy không cần đăng nhập; `safety scan` (v3) có thể hỏi R/L.
safety:
	uvx safety check
