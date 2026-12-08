from collections.abc import Generator
import json
from enum import Enum as PyEnum

from sqlalchemy import DateTime, Enum as SAEnum, JSON, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Session, SQLModel, create_engine, select

from .settings import settings


def _engine_pool_kwargs() -> dict:
    """Explicit QueuePool settings so production does not rely on SQLAlchemy defaults (5+10)."""
    return {
        "pool_pre_ping": True,
        "pool_size": settings.db_pool_size,
        "max_overflow": settings.db_max_overflow,
        "pool_timeout": settings.db_pool_timeout,
        "pool_recycle": settings.db_pool_recycle,
    }


engine = create_engine(
    settings.database_url,
    **_engine_pool_kwargs(),
)


def _create_missing_native_enum_types() -> None:
    """Create Postgres enum types declared with create_type=False.

    Those types are normally created by SQL migrations, but create_all() needs them
    before it can create the tables that use them. Without this, a virgin database
    fails at startup with `type "..." does not exist`. checkfirst makes it a no-op
    on databases where migrations already created the types.
    """
    from . import models as _models  # noqa: F401  (register SQLModel metadata)
    from . import inventory_models as _inventory_models  # noqa: F401

    created: set[str] = set()
    for table in SQLModel.metadata.tables.values():
        for column in table.columns:
            type_ = column.type
            if (
                isinstance(type_, SAEnum)
                and type_.native_enum
                and not getattr(type_, "create_type", True)
                and type_.name not in created
            ):
                type_.create(engine, checkfirst=True)
                created.add(type_.name)


def _python_default_literal(column) -> str | None:
    """Render a column's Python-side default as a SQL literal, or None if not derivable."""
    default = column.default
    if default is None:
        return None

    value = default.arg
    if callable(value):
        # default_factory: support the patterns used in models.py
        if isinstance(column.type, DateTime):
            return "NOW()"
        if value in (list, dict):
            value = value()
        else:
            return None

    if value is None:
        return None
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, PyEnum):
        value = value.value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    if isinstance(value, (list, dict)):
        literal = json.dumps(value).replace("'", "''")
        if isinstance(column.type, (JSON, JSONB)):
            return "'" + literal + "'::jsonb"
    return None


def _align_model_server_defaults() -> None:
    """Give NOT NULL columns the DB default that their model declares.

    create_all() only applies Python-side defaults, so a column created by it has no
    database default. Migrations add defaults with `ADD COLUMN IF NOT EXISTS ... DEFAULT`,
    which is skipped when create_all() already created the column. Raw-SQL seeds and any
    direct INSERT then fail on NOT NULL columns. Setting the model default as the DB
    default (idempotent, non-destructive) keeps both paths consistent.
    """
    with engine.begin() as conn:
        existing = {
            (row.table_name, row.column_name)
            for row in conn.execute(
                text(
                    "SELECT table_name, column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND column_default IS NOT NULL"
                )
            )
        }
        for table in SQLModel.metadata.tables.values():
            for column in table.columns:
                if (
                    column.nullable
                    or column.server_default is not None
                    or (table.name, column.name) in existing
                ):
                    continue
                literal = _python_default_literal(column)
                if literal is None:
                    continue
                conn.execute(
                    text(
                        f'ALTER TABLE "{table.name}" '
                        f'ALTER COLUMN "{column.name}" SET DEFAULT {literal}'
                    )
                )


def create_db_and_tables() -> None:
    _create_missing_native_enum_types()
    SQLModel.metadata.create_all(engine)
    _align_model_server_defaults()


def pool_capacity() -> int:
    """Max simultaneous checkouts: pool_size + max_overflow."""
    return int(settings.db_pool_size) + int(settings.db_max_overflow)


def pool_checked_out() -> int:
    """Connections currently checked out of the QueuePool."""
    return int(engine.pool.checkedout())


def pool_under_pressure(*, free_slots_needed: int = 2) -> bool:
    """
    True when fewer than ``free_slots_needed`` slots remain.

    Background workers should skip a tick so request paths (login/health) keep
    headroom instead of cascading into QueuePool timeouts (#490).
    """
    needed = max(0, int(free_slots_needed))
    return pool_checked_out() >= max(0, pool_capacity() - needed)


def release_db_session(session: Session) -> None:
    """
    Return the connection to the pool before long I/O (SMTP, HTTP, sleep).

    Safe to call more than once. Prefer this over leaving a Depends(get_session)
    transaction open across awaits: SQLAlchemy 2 autobegin + expire_on_commit
    otherwise leaves Postgres in ``idle in transaction`` (#490).
    """
    try:
        session.rollback()
    except Exception:
        pass
    try:
        session.close()
    except Exception:
        pass


def get_session() -> Generator[Session, None, None]:
    """
    Request-scoped session. Always rollback any open transaction on exit so
    connections are not returned to the pool still 'idle in transaction'.
    Endpoints that mutate must call session.commit() explicitly.
    """
    session = Session(engine)
    try:
        yield session
    except Exception:
        try:
            session.rollback()
        except Exception:
            pass
        raise
    finally:
        # Close releases the connection; rollback first if a transaction is open
        # (e.g. read-only path that never committed). Idempotent if already released.
        try:
            session.rollback()
        except Exception:
            pass
        try:
            session.close()
        except Exception:
            pass


def check_db_connection() -> None:
    """
    Raises if the DB is not reachable or credentials/DB name are wrong.
    """
    with Session(engine) as session:
        session.exec(select(1)).first()
