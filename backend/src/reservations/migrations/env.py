"""Alembic environment (ADR-006).

Runs either from the CLI (`uv run alembic ...`, URL from DATABASE_URL) or
programmatically from `db.migrate()`, which hands over an open connection in
`config.attributes["connection"]` so tests and the seed migrate exactly the
engine they were given."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from reservations import models  # noqa: F401  (registers tables on Base.metadata)
from reservations.config import settings
from reservations.db import Base, make_engine

config = context.config
if config.config_file_name is not None and config.attributes.get(
    "configure_logger", True
):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _run(connection: Connection) -> None:
    """Run the pending migrations on `connection` in one transaction.

    `compare_type`/`compare_server_default` make autogenerate (and the
    model-vs-migration drift test) notice column type and default changes.
    """
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_offline() -> None:
    """Emit the migrations as SQL (`alembic upgrade --sql`) without connecting,
    using `settings.database_url` only to pick the dialect."""
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply the migrations against a live database.

    Reuses the connection `db.migrate()` put in `config.attributes` when
    present (tests, seed); otherwise opens its own engine from the app
    settings and disposes it afterwards (the plain `alembic` CLI).
    """
    connection = config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return
    engine = make_engine()
    try:
        with engine.connect() as conn:
            _run(conn)
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
