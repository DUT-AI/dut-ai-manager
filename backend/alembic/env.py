import sys
import pathlib
# Ensure repository root is in PYTHONPATH for Alembic imports
repo_root = pathlib.Path(__file__).resolve().parents[2]
if str(repo_root) not in sys.path:
    sys.path.append(str(repo_root))

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

# Import all models to register them with Base.metadata
import app.auth.infrastructure.model  # noqa: F401
import app.billing.infrastructure.model  # noqa: F401
import app.bonus_point.infrastructure.model  # noqa: F401
import app.duty.infrastructure.model  # noqa: F401
import app.expense.infrastructure.model  # noqa: F401
import app.homework.infrastructure.model  # noqa: F401
import app.meeting.infrastructure.model  # noqa: F401
import app.permission_request.infrastructure.model  # noqa: F401
import app.rbac.infrastructure.model  # noqa: F401
import app.reminder.infrastructure.model  # noqa: F401
import app.team.infrastructure.model  # noqa: F401
import app.user.infrastructure.model  # noqa: F401
import app.user.infrastructure.monthly_stats_model  # noqa: F401
import app.violation.infrastructure.model  # noqa: F401
import app.chatbot.infrastructure.models  # noqa: F401
from alembic import context

# Import settings for database URL
from app.core.config import settings
from app.shared.infrastructure.base_model import Base

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Set sqlalchemy.url from settings
config.set_main_option("sqlalchemy.url", str(settings.SQLALCHEMY_DATABASE_URI))

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,  # Detect column type changes
            # Mỗi revision chạy trong transaction riêng. Bắt buộc với chuỗi
            # migration hiện tại vì có revision dùng giá trị enum vừa được
            # ``ALTER TYPE ... ADD VALUE`` ở revision trước đó (Postgres cấm dùng
            # giá trị enum mới trong cùng một transaction).
            transaction_per_migration=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
