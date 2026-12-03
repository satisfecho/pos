from collections.abc import Generator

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


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)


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
