"""
Alembic configuration for database migrations.
"""

from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context
import asyncio
import os
import sys

# Add app directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import DatabaseURLSettings  # noqa: E402
from app.models.base import Base  # noqa: E402
# Ensure all model tables are registered on metadata
import app.models  # noqa: E402, F401

# Alembic Config object
config = context.config

# Set database URL from settings
db_url = DatabaseURLSettings().DATABASE_URL
if os.getenv("LIFECONNECT_STAGING_MIGRATION") == "true":
    try:
        target = make_url(db_url)
    except ArgumentError:
        raise RuntimeError("The staging migration job requires a valid PostgreSQL URL") from None
    if (
        target.drivername not in {"postgresql", "postgresql+asyncpg"}
        or target.host != "postgres"
        or target.port not in {None, 5432}
        or target.database != "lifeconnect_staging"
        or target.username != "lifeconnect_migrator"
        or target.query
    ):
        raise RuntimeError(
            "The staging migration job requires the internal staging PostgreSQL target"
        )
if db_url.startswith(("postgresql://", "postgres://")):
    db_url = "postgresql+asyncpg://" + db_url.split("://", 1)[1]
# Alembic uses ConfigParser interpolation. Preserve percent-encoded URL credentials.
config.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Model metadata for autogenerate
target_metadata = Base.metadata

# Columns the model no longer has but that are deliberately kept until an operator runs the
# manual drop script (scripts/drop_aadhaar_column.py); `alembic check` must not flag them.
_PENDING_MANUAL_DROP = {("personal_details", "aadhar_number")}


def include_object(obj, name, type_, reflected, compare_to):
    if type_ == "column" and reflected and compare_to is None:
        return (obj.table.name, name) not in _PENDING_MANUAL_DROP
    return True


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata, include_object=include_object,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, include_object=include_object)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in 'online' mode with async engine."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        hide_parameters=True,
    )

    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
