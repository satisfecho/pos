"""
Background worker: daily owner digest emails (#464).

Heartbeat-style loop (like reservation reminders). Finds tenants due for today's
digest, builds the payload, sends to owner/admin (+ extras), stamps last_sent_on.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlmodel import Session, select

from app import email_service as email_svc
from app import models
from app import owner_digest as digest_svc
from app.db import engine, pool_under_pressure
from app.reservation_email_template import wrap_html_email

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL_MINUTES = 5


async def _send_tenant_digest(tenant_id: int) -> bool:
    """Send digest for one tenant. Returns True if at least one recipient succeeded.

    DB work and SMTP are separated so the connection is not held idle-in-transaction
    across email I/O (#490).
    """
    recipients: list[str]
    subject: str
    html_doc: str
    text_body: str
    tenant: models.Tenant

    with Session(engine) as session:
        tenant_obj = session.get(models.Tenant, tenant_id)
        if tenant_obj is None or not digest_svc.should_send_today(tenant_obj):
            return False
        if not email_svc.smtp_credentials_configured(tenant_obj):
            logger.info(
                "Owner digest: skip tenant_id=%s (SMTP not configured)",
                tenant_id,
            )
            return False

        recipients = digest_svc.recipient_emails(session, tenant_obj)
        if not recipients:
            logger.info(
                "Owner digest: skip tenant_id=%s (no recipients)",
                tenant_id,
            )
            return False

        payload = digest_svc.build_digest_payload(session, tenant_obj)
        include_unpaid = bool(getattr(tenant_obj, "daily_owner_digest_include_unpaid", True))
        include_low_stock = bool(
            getattr(tenant_obj, "daily_owner_digest_include_low_stock", True)
        )
        subject, html_body, text_body = digest_svc.render_digest_email(
            tenant_obj,
            payload,
            include_unpaid=include_unpaid,
            include_low_stock=include_low_stock,
        )
        html_doc = wrap_html_email(html_body, tenant=tenant_obj)
        session.expunge(tenant_obj)
        tenant = tenant_obj

    any_ok = False
    for to_email in recipients:
        try:
            ok = await email_svc.send_email(
                to_email=to_email,
                subject=subject,
                html_content=html_doc,
                text_content=text_body,
                tenant=tenant,
            )
        except Exception as e:
            logger.warning(
                "Owner digest: send failed tenant_id=%s to=%s: %s",
                tenant_id,
                to_email,
                e,
                exc_info=True,
            )
            ok = False
        if ok:
            any_ok = True
    return any_ok


async def _tick_async() -> int:
    with Session(engine) as session:
        tenants = session.exec(
            select(models.Tenant).where(
                models.Tenant.daily_owner_digest_enabled == True,  # noqa: E712
                models.Tenant.soft_deleted_at.is_(None),
            )
        ).all()
        due_ids: list[int] = []
        for t in tenants:
            if t.id is None:
                continue
            if digest_svc.should_send_today(t):
                due_ids.append(int(t.id))

    count = 0
    for tid in due_ids:
        try:
            delivered = await _send_tenant_digest(tid)
        except Exception as e:
            logger.warning(
                "Owner digest: tick failed tenant_id=%s: %s",
                tid,
                e,
                exc_info=True,
            )
            continue
        if not delivered:
            continue
        with Session(engine) as session:
            tenant = session.get(models.Tenant, tid)
            if tenant is None:
                continue
            local_today = digest_svc.tenant_local_now(tenant).date()
            tenant.daily_owner_digest_last_sent_on = local_today
            session.add(tenant)
            session.commit()
            count += 1
            logger.info(
                "Owner digest: sent for tenant_id=%s day=%s",
                tid,
                local_today.isoformat(),
            )
    return count


async def owner_digest_worker_loop(
    interval_minutes: int = HEARTBEAT_INTERVAL_MINUTES,
    stop: asyncio.Event | None = None,
) -> None:
    stop_ev = stop or asyncio.Event()
    while not stop_ev.is_set():
        try:
            if pool_under_pressure():
                logger.warning("Owner digest worker: skip tick (DB pool under pressure)")
            else:
                n = await _tick_async()
                if n > 0:
                    logger.info("Owner digest worker: sent %d digest(s) this tick", n)
        except Exception as e:
            logger.warning("Owner digest worker tick failed: %s", e, exc_info=True)
        try:
            await asyncio.wait_for(stop_ev.wait(), timeout=interval_minutes * 60.0)
        except asyncio.TimeoutError:
            pass
