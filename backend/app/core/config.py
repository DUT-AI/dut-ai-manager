import os
import secrets
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import AnyUrl, BeforeValidator, PostgresDsn, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

# .env ở thư mục gốc repo, không phụ thuộc cwd.
# .../backend/app/core/config.py -> .parent x4 = <repo_root> (core → app → backend → repo)
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent


def resolve_env_file(repo_root: Path = _REPO_ROOT) -> Path | None:
    """Resolve active env file from ENV_FILE / APP_ENV, falling back to .env or .env.dev."""
    explicit_env_file = os.getenv("ENV_FILE", "").strip()
    if explicit_env_file:
        candidate = Path(explicit_env_file)
        if not candidate.is_absolute():
            candidate = repo_root / candidate
        return candidate if candidate.is_file() else None

    app_env = (os.getenv("APP_ENV") or os.getenv("ENVIRONMENT") or "").strip().lower()
    if app_env in ("prod", "production"):
        prod_file = repo_root / ".env.prod"
        if prod_file.is_file():
            return prod_file
    elif app_env in ("dev", "development", "local"):
        dev_file = repo_root / ".env.dev"
        if dev_file.is_file():
            return dev_file

    default_env = repo_root / ".env"
    if default_env.is_file():
        return default_env
    dev_fallback = repo_root / ".env.dev"
    if dev_fallback.is_file():
        return dev_fallback
    return None


_ENV_FILE = resolve_env_file()


def parse_cors(v: Any) -> list[str] | str:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",") if i.strip()]
    elif isinstance(v, list | str):
        return v
    raise ValueError(v)


class Settings(BaseSettings):
    # Biến môi trường của process (shell, IDE, Docker) ghi đè giá trị trong .env.
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE) if _ENV_FILE else None,
        env_ignore_empty=True,
        extra="ignore",
    )

    SECRET_KEY: str = secrets.token_urlsafe(32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    FRONTEND_HOST: str = "http://localhost:3000"
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"
    ENVIRONMENT: Literal["local", "staging", "production"] = "local"
    COOKIE_SECURE: bool | None = None
    COOKIE_DOMAIN: str | None = None

    @property
    def is_cookie_secure(self) -> bool:
        """Determines if auth cookies should be sent with the Secure flag (HTTPS)."""
        if self.COOKIE_SECURE is not None:
            return self.COOKIE_SECURE
        return self.ENVIRONMENT == "production"

    @property
    def effective_cookie_domain(self) -> str | None:
        """Apply parent-domain cookie scoping only in staging/production."""
        if self.ENVIRONMENT not in ("staging", "production"):
            return None
        domain = (self.COOKIE_DOMAIN or "").strip()
        return domain or None

    @property
    def FRONTEND_URL(self) -> str:
        """Alias cho FRONTEND_HOST để thống nhất quy ước đặt tên."""
        return self.FRONTEND_HOST

    # S3 Object Storage Configuration (Primary)
    S3_ENDPOINT_URL: str = ""
    S3_REGION: str = "us-east-1"
    S3_BUCKET_NAME: str = ""
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    S3_ADDRESSING_STYLE: Literal["path", "virtual", "auto"] = "path"
    S3_SIGNATURE_VERSION: str = "s3v4"
    S3_PUBLIC_READ: bool = True
    S3_PRESIGNED_EXPIRES_SECONDS: int = 3600

    # Legacy MinIO Configuration (Fallback for backward compatibility)
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = ""
    MINIO_SECRET_KEY: str = ""
    MINIO_BUCKET_NAME: str = "manage-dev"
    MINIO_SECURE: bool = False

    @property
    def effective_s3_endpoint_url(self) -> str:
        """Resolve normalized S3 endpoint URL with protocol, falling back to legacy MinIO config."""
        raw_s3 = self.S3_ENDPOINT_URL.strip()
        if raw_s3:
            if raw_s3.startswith(("http://", "https://")):
                return raw_s3.rstrip("/")
            return f"https://{raw_s3.rstrip('/')}"

        raw_minio = self.MINIO_ENDPOINT.strip()
        if raw_minio.startswith(("http://", "https://")):
            return raw_minio.rstrip("/")
        protocol = "https" if self.MINIO_SECURE else "http"
        return f"{protocol}://{raw_minio.rstrip('/')}"

    @property
    def effective_s3_bucket_name(self) -> str:
        """Resolve active S3 bucket name, falling back to MINIO_BUCKET_NAME."""
        return self.S3_BUCKET_NAME.strip() or self.MINIO_BUCKET_NAME.strip()

    @property
    def effective_s3_access_key(self) -> str:
        """Resolve active S3 access key, falling back to MINIO_ACCESS_KEY."""
        return self.S3_ACCESS_KEY.strip() or self.MINIO_ACCESS_KEY

    @property
    def effective_s3_secret_key(self) -> str:
        """Resolve active S3 secret key, falling back to MINIO_SECRET_KEY."""
        return self.S3_SECRET_KEY.strip() or self.MINIO_SECRET_KEY

    # Meeting Configuration
    MAX_SEATS: int = 31

    # Discord Bot Configuration
    DISCORD_BOT_TOKEN: str = ""
    DISCORD_PERMISSION_ROOM_ID: str = ""

    # Zalo Bot & Mini App Configuration
    ZALO_APP_ID: str = ""
    ZALO_APP_SECRET: str = ""
    ZALO_OPEN_API_KEY: str = ""
    ZALO_WEBHOOK_SECRET: str = ""
    ZALO_OA_ACCESS_TOKEN: str = ""
    ZALO_OA_REFRESH_TOKEN: str = ""
    ZALO_BOT_TOKEN: str = ""

    # Email / SMTP Configuration
    SMTP_SERVER: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAILS_FROM_EMAIL: str = ""
    EMAILS_FROM_NAME: str = "DUT AI Manager"

    # SePay Configuration
    SEPAY_BANK_CODE: str = "MBBank"
    SEPAY_ACCOUNT_NO: str = ""
    SEPAY_ACCOUNT_NAME: str = ""
    SEPAY_WEBHOOK_SECRET: str = ""

    # Web Push / VAPID Configuration (RFC 8292)
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_CLAIMS_SUB: str = "mailto:admin@dutai.vn"

    BACKEND_CORS_ORIGINS: Annotated[
        list[AnyUrl] | str, BeforeValidator(parse_cors)
    ] = []

    @computed_field
    @property
    def all_cors_origins(self) -> list[str]:
        origins = [str(origin).rstrip("/") for origin in self.BACKEND_CORS_ORIGINS] + [
            self.FRONTEND_HOST,
            "https://workspace.dutai.io.vn",
            "https://manage.dutai.io.vn",
        ]
        return list(dict.fromkeys(origins))

    # Base PostgreSQL config
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432

    # Redis Configuration
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0

    @computed_field
    @property
    def REDIS_URL(self) -> str:
        """Construct Redis connection string."""
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # Server Workers Configuration
    UVICORN_WORKERS: int = 4

    # Production Database credentials
    POSTGRES_DB: str = ""
    POSTGRES_USER_ADMIN: str = ""
    POSTGRES_PASSWORD_ADMIN: str = ""

    # Development Database credentials
    POSTGRES_DEV_DB: str = ""
    POSTGRES_USER_DEV: str = ""
    POSTGRES_PASSWORD_DEV: str = ""

    # Homework-checker api & Quiz system
    HOMEWORK_CHECKER_API_URL: str = ""
    SUBMISSION_CHECKER_API_URL: str = ""
    MANAGE_API_KEY: str = ""
    QUIZ_API_URL: str = "https://quiz.dutai.site"
    QUIZ_WEBHOOK_SECRET: str = ""
    TTS_API_URL: str = ""

    # LLM Chatbot Configuration
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = ""
    LLM_API_KEY: str = ""
    CHATBOT_MAX_ITERATIONS: int = 15
    CHATBOT_LOOP_TIMEOUT_SECONDS: int = 45
    CHATBOT_PRUNE_TOKEN_THRESHOLD: int = 50_000

    @computed_field
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> PostgresDsn:
        # Select credentials based on environment
        if self.ENVIRONMENT == "production":
            db_user = self.POSTGRES_USER_ADMIN
            db_password = self.POSTGRES_PASSWORD_ADMIN
            db_name = self.POSTGRES_DB
        else:
            db_user = self.POSTGRES_USER_DEV
            db_password = self.POSTGRES_PASSWORD_DEV
            db_name = self.POSTGRES_DEV_DB

        return PostgresDsn.build(
            scheme="postgresql+psycopg",
            username=db_user,
            password=db_password,
            host=self.POSTGRES_SERVER,
            port=self.POSTGRES_PORT,
            path=db_name,
        )


settings = Settings()
