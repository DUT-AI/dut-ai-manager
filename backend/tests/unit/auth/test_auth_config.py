"""Unit tests for environment separation and cookie policy in Settings."""

from pathlib import Path

from app.core.config import Settings, resolve_env_file


def test_local_environment_ignores_cookie_domain_and_disables_secure():
    """In local/dev, effective_cookie_domain must stay None to avoid localhost cookie rejection."""
    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="local",
        COOKIE_DOMAIN=".dutai.io.vn",
    )

    assert cfg.effective_cookie_domain is None
    assert cfg.is_cookie_secure is False


def test_production_environment_applies_cookie_domain_and_secure():
    """In production, effective_cookie_domain and Secure flag are enabled."""
    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        COOKIE_DOMAIN=" .dutai.io.vn ",
    )

    assert cfg.effective_cookie_domain == ".dutai.io.vn"
    assert cfg.is_cookie_secure is True


def test_database_uri_switches_between_dev_and_prod():
    """Database URI must select POSTGRES_DEV_DB in local and POSTGRES_DB in production."""
    dev_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="local",
        POSTGRES_DEV_DB="db_dev",
        POSTGRES_USER_DEV="dev_user",
        POSTGRES_PASSWORD_DEV="dev_pass",
        POSTGRES_DB="db_prod",
        POSTGRES_USER_ADMIN="prod_user",
        POSTGRES_PASSWORD_ADMIN="prod_pass",
    )
    prod_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        POSTGRES_DEV_DB="db_dev",
        POSTGRES_USER_DEV="dev_user",
        POSTGRES_PASSWORD_DEV="dev_pass",
        POSTGRES_DB="db_prod",
        POSTGRES_USER_ADMIN="prod_user",
        POSTGRES_PASSWORD_ADMIN="prod_pass",
    )

    assert str(dev_cfg.SQLALCHEMY_DATABASE_URI).endswith("/db_dev")
    assert str(prod_cfg.SQLALCHEMY_DATABASE_URI).endswith("/db_prod")


def test_resolve_env_file_by_app_env_and_explicit_override(tmp_path: Path, monkeypatch):
    """resolve_env_file picks .env.dev / .env.prod via APP_ENV or explicit ENV_FILE."""
    dev_file = tmp_path / ".env.dev"
    prod_file = tmp_path / ".env.prod"
    default_file = tmp_path / ".env"
    dev_file.write_text("ENVIRONMENT=local\n")
    prod_file.write_text("ENVIRONMENT=production\n")
    default_file.write_text("ENVIRONMENT=local\n")

    monkeypatch.delenv("ENV_FILE", raising=False)
    monkeypatch.setenv("APP_ENV", "prod")
    assert resolve_env_file(tmp_path) == prod_file

    monkeypatch.setenv("APP_ENV", "dev")
    assert resolve_env_file(tmp_path) == dev_file

    monkeypatch.setenv("ENV_FILE", ".env.prod")
    assert resolve_env_file(tmp_path) == prod_file
