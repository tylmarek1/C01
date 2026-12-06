"""Database plumbing: the SQLAlchemy declarative base, engine and session
factory construction, and the Alembic-driven schema helpers (ADR-006)
used by the app at startup and by the tests."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from reservations.config import settings

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
# The revision that reproduces the schema `create_all` used to build (ADR-006).
BASELINE_REVISION = "0001"


class Base(DeclarativeBase):
    """Declarative base every ORM model in `reservations.models` inherits from;
    its metadata is what Alembic autogenerate compares against."""

    pass


# Seconds libpq waits to open a connection. Without it a request made while
# the database is down can hang indefinitely and leave no log line at all
# (found in C10, docs/operations-trials.md situation 3).
CONNECT_TIMEOUT_SECONDS = 5


def make_engine(url: str | None = None) -> Engine:
    """Create an engine for `url` (default: `settings.database_url`) with a libpq
    connect timeout so a down database fails fast instead of hanging."""
    return create_engine(
        url or settings.database_url,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


def make_session_factory(engine: Engine) -> sessionmaker:
    """Return a sessionmaker bound to `engine`, with the audit-log flush
    listener installed (ADR-007, `audit.install`).

    `expire_on_commit=False` keeps loaded objects readable after a commit,
    which route handlers rely on when serialising the response.
    """
    from reservations import audit  # imports the models, so not at module top

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    audit.install(factory)
    return factory


def alembic_config() -> Config:
    """Build an in-memory Alembic Config pointing at this package's `migrations/`
    directory (no alembic.ini needed)."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def upgrade_schema(engine: Engine, revision: str = "head") -> None:
    """Bring the database up to `revision` through the Alembic migrations.

    A database built by the old `create_all` (tables, but no
    `alembic_version`) is stamped at the baseline first rather than
    migrated through it — the baseline is exactly what it already has, so
    nothing in it is altered or recreated."""
    config = alembic_config()
    with engine.begin() as conn:
        config.attributes["connection"] = conn
        tables = set(inspect(conn).get_table_names())
        if "alembic_version" not in tables and "users" in tables:
            command.stamp(config, BASELINE_REVISION)
        command.upgrade(config, revision)


def downgrade_schema(engine: Engine, revision: str) -> None:
    """Test-only: run Alembic downgrades to `revision` in one transaction on
    `engine` (used by `tests/test_migrations.py`; never called by the app)."""
    config = alembic_config()
    with engine.begin() as conn:
        config.attributes["connection"] = conn
        command.downgrade(config, revision)


def drop_schema(engine: Engine) -> None:
    """Test-only: drop every table and type the models define, plus Alembic's
    own bookkeeping table — leaves an empty database for `upgrade_schema`
    (used by the test fixtures in `tests/conftest.py`; never called by the app)."""
    from reservations import models  # noqa: F401

    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
