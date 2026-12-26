"""Background worker: congratulations email two days after restaurant signup (#658)."""

from __future__ import annotations

import asyncio
import logging

from sqlmodel import Session

from app import email_service as email_svc
from app import feature_digest as digest_svc
from app import signup_congrats as congrats_svc
from app.db import engine, pool_under_pressure

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL_MINUTES = 5


async def send_one(tenant_id: int) -> bool:
    """Prepare in a short session, send with no Session open, then record (#490)."""
    payload: dict | None
    with Session(engine) as session:
        payload = congrats_svc.prepare_send_payload(session, tenant_id)
        if payload is None:
            return False
        if not digest_svc.platform_smtp_configured(session):
            logger.info(
                "Signup congrats skip tenant_id=%s (SMTP not configured)", tenant_id
            )
            return False
        claimed = congrats_svc.claim_log_row(
            session, tenant_id, str(payload["locale"])
        )
        if claimed is None:
            return False

    cc = payload.get("cc_email")
    try:
        ok = await email_svc.send_email(
            to_email=payload["to_email"],
            subject=payload["subject"],
            html_content=payload["html"],
            text_content=payload["text"],
            smtp_cfg=payload["smtp_cfg"],
            cc_emails=[cc] if cc else None,
            platform_fallback=True,
        )
    except Exception as e:
        logger.warning(
            "Signup congrats send failed tenant_id=%s: %s",
            tenant_id,
            e,
            exc_info=True,
        )
        ok = False

    with Session(engine) as session:
        congrats_svc.mark_log_result(
            session,
            tenant_id,
            ok=ok,
            error_message=None if ok else "SMTP send failed",
        )
    return bool(ok)


async def tick_async() -> int:
    with Session(engine) as session:
        due_ids = congrats_svc.list_due_tenant_ids(session)

    count = 0
    for tid in due_ids:
        try:
            if await send_one(tid):
                count += 1
                continue
            # A failed SMTP send is recorded on the log; stop this tick so a down
            # host is not retried for every remaining due tenant.
            with Session(engine) as session:
                if congrats_svc.last_attempt_failed(session, tid):
                    break
        except Exception as e:
            logger.warning(
                "Signup congrats tick failed tenant_id=%s: %s", tid, e, exc_info=True
            )
            break
    return count


async def signup_congrats_worker_loop(
    interval_minutes: int = HEARTBEAT_INTERVAL_MINUTES,
    stop: asyncio.Event | None = None,
) -> None:
    stop_ev = stop or asyncio.Event()
    logger.info("Signup congratulations worker started (runs every 5 minutes)")
    while not stop_ev.is_set():
        try:
            if pool_under_pressure():
                logger.warning(
                    "Signup congratulations worker: skip tick (DB pool under pressure)"
                )
            else:
                n = await tick_async()
                if n > 0:
                    logger.info(
                        "Signup congratulations worker: sent %d mail(s) this tick", n
                    )
        except Exception as e:
            logger.warning(
                "Signup congratulations worker tick failed: %s", e, exc_info=True
            )
        try:
            await asyncio.wait_for(stop_ev.wait(), timeout=interval_minutes * 60.0)
        except asyncio.TimeoutError:
            pass
    logger.info("Signup congratulations worker stopped")
