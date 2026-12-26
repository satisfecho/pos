"""Background worker: platform activation + daily usage emails (#600)."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone

from sqlmodel import Session, select

from app import email_service as email_svc
from app import feature_digest as digest_svc
from app import models
from app import platform_activation as act_svc
from app.db import engine, pool_under_pressure

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL_MINUTES = 5
FAILED_RETRY_SECONDS = 60 * 60
_smtp_cooldown_until = 0.0


def _smtp_in_cooldown() -> bool:
    return time.monotonic() < _smtp_cooldown_until


def _mark_smtp_cooldown() -> None:
    global _smtp_cooldown_until
    _smtp_cooldown_until = time.monotonic() + FAILED_RETRY_SECONDS


def _clear_smtp_cooldown() -> None:
    global _smtp_cooldown_until
    _smtp_cooldown_until = 0.0


async def _send_pending_activation(event_id: int) -> bool:
    recipients: list[str]
    subject: str
    html_body: str
    text_body: str
    smtp_cfg: dict

    with Session(engine) as session:
        row = session.get(models.PlatformTenantActivationEvent, event_id)
        if row is None or row.notified_at is not None:
            return False
        if _smtp_in_cooldown():
            return False
        settings = act_svc.get_or_create_settings(session)
        if not bool(settings.enabled) or not act_svc.event_toggle_enabled(
            settings, row.event_key
        ):
            # Leave pending; operator may enable later. Skip send.
            return False
        if not digest_svc.platform_smtp_configured(session):
            logger.info(
                "Activation notify skip event_id=%s (SMTP not configured)", event_id
            )
            return False
        recipients = act_svc.recipient_emails(settings)
        if not recipients:
            logger.info(
                "Activation notify skip event_id=%s (no recipients)", event_id
            )
            return False
        tenant = session.get(models.Tenant, row.tenant_id)
        if tenant is None or getattr(tenant, "soft_deleted_at", None):
            row.notified_at = datetime.now(timezone.utc)
            session.add(row)
            session.commit()
            return False
        subject, html_body, text_body = act_svc.render_activation_email(
            tenant=tenant,
            event_key=row.event_key,
            session=session,
        )
        smtp_cfg = digest_svc.platform_smtp_config(session)

    any_ok = False
    for to_email in recipients:
        try:
            ok = await email_svc.send_email(
                to_email=to_email,
                subject=subject,
                html_content=html_body,
                text_content=text_body,
                smtp_cfg=smtp_cfg,
                platform_fallback=True,
            )
        except Exception as e:
            logger.warning(
                "Activation notify send failed event_id=%s to=%s: %s",
                event_id,
                to_email,
                e,
                exc_info=True,
            )
            ok = False
        if ok:
            any_ok = True
    if not any_ok:
        _mark_smtp_cooldown()
        return False
    _clear_smtp_cooldown()
    with Session(engine) as session:
        row = session.get(models.PlatformTenantActivationEvent, event_id)
        if row is None or row.notified_at is not None:
            return False
        row.notified_at = datetime.now(timezone.utc)
        session.add(row)
        session.commit()
    return True


async def _send_daily_summary() -> bool:
    recipients: list[str]
    subject: str
    html_body: str
    text_body: str
    smtp_cfg: dict
    local_today = act_svc.platform_local_now().date()

    with Session(engine) as session:
        settings = act_svc.get_or_create_settings(session)
        if not act_svc.should_send_daily_summary(settings):
            return False
        if _smtp_in_cooldown():
            return False
        if not digest_svc.platform_smtp_configured(session):
            logger.info("Daily usage summary skip (SMTP not configured)")
            return False
        recipients = act_svc.recipient_emails(settings)
        if not recipients:
            logger.info("Daily usage summary skip (no recipients)")
            return False
        payload = act_svc.build_daily_usage_payload(session)
        subject, html_body, text_body = act_svc.render_daily_usage_email(payload)
        smtp_cfg = digest_svc.platform_smtp_config(session)
        local_today = act_svc.platform_local_now().date()

    any_ok = False
    for to_email in recipients:
        try:
            ok = await email_svc.send_email(
                to_email=to_email,
                subject=subject,
                html_content=html_body,
                text_content=text_body,
                smtp_cfg=smtp_cfg,
                platform_fallback=True,
            )
        except Exception as e:
            logger.warning(
                "Daily usage summary send failed to=%s: %s", to_email, e, exc_info=True
            )
            ok = False
        if ok:
            any_ok = True
    if not any_ok:
        _mark_smtp_cooldown()
        return False
    _clear_smtp_cooldown()
    with Session(engine) as session:
        settings = act_svc.get_or_create_settings(session)
        settings.daily_summary_last_sent_on = local_today
        settings.updated_at = datetime.now(timezone.utc)
        session.add(settings)
        session.commit()
    return True


async def _tick_async() -> int:
    with Session(engine) as session:
        try:
            claimed_n = act_svc.claim_ready_three_login_day_events(session)
            if claimed_n:
                logger.info(
                    "Platform activation worker: claimed %d three-login-day milestone(s)",
                    claimed_n,
                )
        except Exception as e:
            logger.warning(
                "Three-login-day activation claim scan failed: %s", e, exc_info=True
            )
        pending = session.exec(
            select(models.PlatformTenantActivationEvent)
            .where(models.PlatformTenantActivationEvent.notified_at.is_(None))  # type: ignore[union-attr]
            .order_by(models.PlatformTenantActivationEvent.id)
            .limit(40)
        ).all()
        pending_ids = [int(r.id) for r in pending if r.id is not None]

    count = 0
    for eid in pending_ids:
        try:
            if await _send_pending_activation(eid):
                count += 1
        except Exception as e:
            logger.warning(
                "Activation notify tick failed event_id=%s: %s", eid, e, exc_info=True
            )

    try:
        if await _send_daily_summary():
            count += 1
            logger.info("Daily usage summary sent")
    except Exception as e:
        logger.warning("Daily usage summary tick failed: %s", e, exc_info=True)
    return count


async def platform_activation_worker_loop(
    interval_minutes: int = HEARTBEAT_INTERVAL_MINUTES,
    stop: asyncio.Event | None = None,
) -> None:
    stop_ev = stop or asyncio.Event()
    while not stop_ev.is_set():
        try:
            if pool_under_pressure():
                logger.warning(
                    "Platform activation worker: skip tick (DB pool under pressure)"
                )
            else:
                n = await _tick_async()
                if n > 0:
                    logger.info(
                        "Platform activation worker: processed %d item(s) this tick", n
                    )
        except Exception as e:
            logger.warning(
                "Platform activation worker tick failed: %s", e, exc_info=True
            )
        try:
            await asyncio.wait_for(stop_ev.wait(), timeout=interval_minutes * 60.0)
        except asyncio.TimeoutError:
            pass
