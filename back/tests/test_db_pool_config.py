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


def test_pool_capacity_helpers():
    from app.db import pool_capacity, pool_checked_out, pool_under_pressure
    from app.settings import settings

    assert pool_capacity() == settings.db_pool_size + settings.db_max_overflow
    assert pool_checked_out() >= 0
    # Steady state in tests should not report pressure.
    assert pool_under_pressure(free_slots_needed=0) is False or pool_checked_out() >= pool_capacity()


def test_newsletter_and_feature_digest_idle_outside_session():
    """Workers must not await idle sleep while a Session context is open."""
    from app import feature_digest_worker as fdw
    from app import newsletter_worker as nw

    src_nl = inspect.getsource(nw.newsletter_worker_loop)
    src_fd = inspect.getsource(fdw.feature_digest_worker_loop)

    assert "picked = _pick_next_recipient(session)" in src_nl
    pick_nl = src_nl.index("picked = _pick_next_recipient(session)")
    # Idle wait after a miss must come after the Session block (ignore pressure-skip waits).
    idle_nl = src_nl.index(
        "await asyncio.wait_for(stop.wait(), timeout=TICK_IDLE_SECONDS)", pick_nl
    )
    assert pick_nl < idle_nl

    assert "picked = _pick_next(session)" in src_fd
    pick_fd = src_fd.index("picked = _pick_next(session)")
    idle_fd = src_fd.index("await asyncio.wait(", pick_fd)
    assert pick_fd < idle_fd


def test_social_publish_does_not_hold_session_across_meta_http():
    """_publish_once must close the DB session before adapter HTTP (#490 expire_on_commit)."""
    from app import social_publish_worker as spw

    src = inspect.getsource(spw._publish_once)
    assert "pending_targets" in src
    # Adapter calls happen after the first with-Session block that builds pending_targets.
    prep = src.index("pending_targets.append")
    meta = src.index("adapter.publish_meta_page_photo")
    assert prep < meta
    # Ensure we do not read ORM attrs like t.channel_key after commit inside the HTTP path.
    assert "if t.channel_key ==" not in src


def test_workers_skip_when_pool_under_pressure():
    from app import feature_digest_worker as fdw
    from app import newsletter_worker as nw
    from app import owner_digest_worker as odw
    from app import platform_activation_worker as paw
    from app import reservation_reminder_heartbeat as rrh
    from app import signup_congrats_worker as scw
    from app import social_publish_worker as spw

    for mod, name in (
        (nw, "newsletter_worker_loop"),
        (fdw, "feature_digest_worker_loop"),
        (odw, "owner_digest_worker_loop"),
        (paw, "platform_activation_worker_loop"),
        (scw, "signup_congrats_worker_loop"),
        (rrh, "reservation_reminder_heartbeat_loop"),
        (spw, "_tick_sync"),
    ):
        src = inspect.getsource(getattr(mod, name))
        assert "pool_under_pressure" in src, name
