"""Regression: explicit SQLAlchemy pool settings and worker session lifecycle (#490)."""

from __future__ import annotations

import inspect

from sqlalchemy.pool import QueuePool


def test_engine_uses_explicit_queue_pool_settings():
    from app.db import engine
    from app.settings import settings

    assert isinstance(engine.pool, QueuePool)
    assert engine.pool.size() == settings.db_pool_size
    assert engine.pool._max_overflow == settings.db_max_overflow
    assert engine.pool._timeout == settings.db_pool_timeout
    assert engine.pool._recycle == settings.db_pool_recycle
    assert settings.db_pool_size >= 5
    assert settings.db_max_overflow >= 0


def test_newsletter_and_feature_digest_idle_outside_session():
    """Workers must not await idle sleep while a Session context is open."""
    from app import feature_digest_worker as fdw
    from app import newsletter_worker as nw

    src_nl = inspect.getsource(nw.newsletter_worker_loop)
    src_fd = inspect.getsource(fdw.feature_digest_worker_loop)

    assert "picked = _pick_next_recipient(session)" in src_nl
    pick_nl = src_nl.index("picked = _pick_next_recipient(session)")
    idle_nl = src_nl.index("await asyncio.wait_for(stop.wait(), timeout=TICK_IDLE_SECONDS)")
    assert pick_nl < idle_nl

    assert "picked = _pick_next(session)" in src_fd
    pick_fd = src_fd.index("picked = _pick_next(session)")
    idle_fd = src_fd.index("await asyncio.wait(")
    assert pick_fd < idle_fd
