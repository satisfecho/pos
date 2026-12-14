"""
Autonomous SMS win-back heartbeat (#592).

Finds opted-in contacts whose last finished visit / paid order is at least
N days ago and sends one Twilio SMS. Default off per tenant.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlmodel import Session, select

from . import models
from . import sms_marketing as sms_mkt
from . import sms_service as sms_svc
from .db import engine, pool_under_pressure
from .settings import settings

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL_MINUTES = 60
MAX_SENDS_PER_TICK = 25


def _run_tick(session: Session) -> int:
    tenants = session.exec(
        select(models.Tenant).where(
            models.Tenant.sms_marketing_enabled == True,  # noqa: E712
            models.Tenant.sms_win_back_enabled == True,  # noqa: E712
        )
    ).all()
    sent = 0
    default_country = (settings.default_phone_country or "ES").strip() or "ES"
    today = datetime.now(timezone.utc).date()

    for tenant in tenants:
        if tenant.id is None:
            continue
        if getattr(tenant, "soft_deleted_at", None):
            continue
        if not sms_svc.is_sms_configured(tenant):
            continue
        days = sms_mkt.clamp_win_back_days(getattr(tenant, "sms_win_back_days", None))
        contacts = session.exec(
            select(models.SmsMarketingContact).where(
                models.SmsMarketingContact.tenant_id == tenant.id,
                models.SmsMarketingContact.opted_in == True,  # noqa: E712
            )
        ).all()
        for contact in contacts:
            if sent >= MAX_SENDS_PER_TICK:
                return sent
            last = sms_mkt.last_visit_on(
                session, tenant_id=tenant.id, phone_e164=contact.phone_e164
            )
            if not sms_mkt.is_due_for_win_back(
                last_visit=last,
                win_back_days=days,
                contact=contact,
                today=today,
            ):
                continue
            unsub = sms_mkt.unsubscribe_url(contact.unsubscribe_token)
            body = sms_svc.win_back_sms_body(
                contact.display_name or "",
                tenant.name or "",
                unsubscribe_url=unsub,
            )
            ok = sms_svc.send_sms(
                contact.phone_e164,
                body,
                default_country=default_country,
                tenant=tenant,
                log_label="SMS win-back",
            )
            if not ok:
                continue
            contact.last_win_back_sent_at = datetime.now(timezone.utc)
            contact.updated_at = datetime.now(timezone.utc)
            session.add(contact)
            session.commit()
            sent += 1
            logger.info(
                "SMS win-back sent contact_id=%s tenant_id=%s",
                contact.id,
                tenant.id,
            )
    return sent


async def _tick_async() -> int:
    def _sync() -> int:
        with Session(engine) as session:
            return _run_tick(session)

    return await asyncio.to_thread(_sync)


async def sms_win_back_heartbeat_loop(
    interval_minutes: int = HEARTBEAT_INTERVAL_MINUTES,
    stop: asyncio.Event | None = None,
) -> None:
    stop_ev = stop or asyncio.Event()
    while not stop_ev.is_set():
        try:
            if pool_under_pressure():
                logger.warning("SMS win-back heartbeat: skip tick (DB pool under pressure)")
            else:
                n = await _tick_async()
                if n > 0:
                    logger.info("SMS win-back heartbeat: sent %d message(s) this tick", n)
        except Exception as e:
            logger.warning("SMS win-back heartbeat tick failed: %s", e, exc_info=True)
        try:
            await asyncio.wait_for(stop_ev.wait(), timeout=interval_minutes * 60.0)
        except asyncio.TimeoutError:
            pass
