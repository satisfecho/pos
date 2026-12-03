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
        session.rollback()
        raise
    finally:
        # Close releases the connection; rollback first if a transaction is open
        # (e.g. read-only path that never committed).
        try:
            session.rollback()
        except Exception:
            pass
        session.close()


def check_db_connection() -> None:
    """
    Raises if the DB is not reachable or credentials/DB name are wrong.
    """
    with Session(engine) as session:
        session.exec(select(1)).first()
