"""
WhatsApp sending via Twilio for reservation reminders.
Uses Twilio REST API; when configured, reminders can be sent via WhatsApp when customer_phone is present.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

import requests

from .phone_utils import normalize_phone_to_e164
from .settings import settings
from .whatsapp_credentials import decrypt_whatsapp_auth_token

if TYPE_CHECKING:
    from .models import Tenant

logger = logging.getLogger(__name__)

VIEW_OR_CHANGE_LINE = "View or change your reservation online"

# Twilio Content API variables for reservation reminders ({{1}}…{{6}} in Meta templates).
CONTENT_VAR_CUSTOMER_NAME = "1"
CONTENT_VAR_TENANT_NAME = "2"
CONTENT_VAR_DATE = "3"
CONTENT_VAR_TIME = "4"
CONTENT_VAR_PARTY_SIZE = "5"
CONTENT_VAR_VIEW_URL = "6"


@dataclass(frozen=True)
class TwilioWhatsAppConfig:
    account_sid: str
    auth_token: str
    from_number: str
    content_sid: str | None


def _normalize_from_number(raw: str) -> str:
    """Twilio WhatsApp 'From' must be whatsapp:+1234567890."""
    value = (raw or "").strip()
    if not value.startswith("whatsapp:"):
        value = ("whatsapp:" + value) if value.startswith("+") else ("whatsapp:+" + value)
    return value


def _to_number(e164: str) -> str:
    if e164.startswith("whatsapp:"):
        return e164
    return "whatsapp:" + e164 if e164.startswith("+") else "whatsapp:+" + e164


def resolve_twilio_whatsapp_config(tenant: Optional["Tenant"] = None) -> TwilioWhatsAppConfig | None:
    """Tenant SID+token+from when complete; otherwise platform TWILIO_*. ContentSid is independent."""
    content_sid = ""
    if tenant is not None:
        content_sid = (getattr(tenant, "whatsapp_content_sid", None) or "").strip()
    if not content_sid:
        content_sid = (settings.twilio_whatsapp_content_sid or "").strip()
    content = content_sid or None

    tenant_sid = ""
    tenant_from = ""
    tenant_token = None
    if tenant is not None:
        tenant_sid = (getattr(tenant, "whatsapp_twilio_account_sid", None) or "").strip()
        tenant_from = (getattr(tenant, "whatsapp_twilio_from", None) or "").strip()
        tenant_token = decrypt_whatsapp_auth_token(
            getattr(tenant, "whatsapp_twilio_auth_token_encrypted", None)
        )
    if tenant_sid and tenant_token and tenant_from:
        return TwilioWhatsAppConfig(
            account_sid=tenant_sid,
            auth_token=tenant_token,
            from_number=_normalize_from_number(tenant_from),
            content_sid=content,
        )

    plat_sid = (settings.twilio_account_sid or "").strip()
    plat_token = (settings.twilio_auth_token or "").strip()
    plat_from = (settings.twilio_whatsapp_from or "").strip()
    if plat_sid and plat_token and plat_from:
        return TwilioWhatsAppConfig(
            account_sid=plat_sid,
            auth_token=plat_token,
            from_number=_normalize_from_number(plat_from),
            content_sid=content,
        )
    return None


def reservation_reminder_whatsapp_body(
    customer_name: str,
    tenant_name: str,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    view_url: Optional[str] = None,
) -> str:
    body = (
        f"Hi {customer_name}, reminder: your reservation at {tenant_name} "
        f"on {reservation_date} at {reservation_time}, party of {party_size}. See you soon!"
    )
    url = (view_url or "").strip()
    if url:
        body = f"{body} {VIEW_OR_CHANGE_LINE}: {url}"
    return body


def reservation_reminder_content_variables(
    customer_name: str,
    tenant_name: str,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    view_url: Optional[str] = None,
) -> dict[str, str]:
    url = (view_url or "").strip()
    return {
        CONTENT_VAR_CUSTOMER_NAME: customer_name,
        CONTENT_VAR_TENANT_NAME: tenant_name,
        CONTENT_VAR_DATE: reservation_date,
        CONTENT_VAR_TIME: reservation_time,
        CONTENT_VAR_PARTY_SIZE: str(party_size),
        CONTENT_VAR_VIEW_URL: url,
    }


def build_reservation_reminder_twilio_data(
    cfg: TwilioWhatsAppConfig,
    e164: str,
    customer_name: str,
    tenant_name: str,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    view_url: Optional[str] = None,
) -> dict[str, str]:
    data: dict[str, str] = {
        "From": cfg.from_number,
        "To": _to_number(e164),
    }
    if cfg.content_sid:
        data["ContentSid"] = cfg.content_sid
        data["ContentVariables"] = json.dumps(
            reservation_reminder_content_variables(
                customer_name,
                tenant_name,
                reservation_date,
                reservation_time,
                party_size,
                view_url,
            ),
            separators=(",", ":"),
        )
        return data
    data["Body"] = reservation_reminder_whatsapp_body(
        customer_name,
        tenant_name,
        reservation_date,
        reservation_time,
        party_size,
        view_url,
    )
    return data


def _post_twilio_message(cfg: TwilioWhatsAppConfig, data: dict[str, str], log_label: str) -> bool:
    url = f"https://api.twilio.com/2010-04-01/Accounts/{cfg.account_sid}/Messages.json"
    try:
        resp = requests.post(url, auth=(cfg.account_sid, cfg.auth_token), data=data, timeout=15)
        if resp.status_code in (200, 201):
            logger.info("%s sent", log_label)
            return True
        logger.error(
            "Twilio WhatsApp %s failed: %s %s",
            log_label,
            resp.status_code,
            (resp.text or "")[:500],
        )
        return False
    except Exception as e:
        logger.exception("WhatsApp send error (%s): %s", log_label, e)
        return False


def send_reservation_reminder_whatsapp(
    to_phone: str,
    customer_name: str,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    tenant_name: str,
    default_country: str = "ES",
    tenant: Optional["Tenant"] = None,
    view_url: Optional[str] = None,
) -> bool:
    """
    Send a reservation reminder via Twilio WhatsApp.
    Uses ContentSid when tenant or env provides a template id; otherwise a plain Body.

    Returns True if sent successfully, False otherwise.
    """
    cfg = resolve_twilio_whatsapp_config(tenant)
    if cfg is None:
        logger.warning("WhatsApp (Twilio) not configured; skipping WhatsApp reminder")
        return False

    e164 = normalize_phone_to_e164(to_phone, default_country=default_country)
    if not e164:
        logger.warning("Could not normalize phone to E.164: %s", to_phone[:20])
        return False

    data = build_reservation_reminder_twilio_data(
        cfg,
        e164,
        customer_name,
        tenant_name,
        reservation_date,
        reservation_time,
        party_size,
        view_url,
    )
    return _post_twilio_message(cfg, data, "WhatsApp reminder")


async def send_reservation_reminder_whatsapp_async(
    to_phone: str,
    customer_name: str,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    tenant_name: str,
    default_country: str = "ES",
    tenant: Optional["Tenant"] = None,
    view_url: Optional[str] = None,
) -> bool:
    """Async wrapper: runs sync Twilio request in thread so it doesn't block the event loop."""
    return await asyncio.to_thread(
        send_reservation_reminder_whatsapp,
        to_phone,
        customer_name,
        reservation_date,
        reservation_time,
        party_size,
        tenant_name,
        default_country,
        tenant,
        view_url,
    )


def is_whatsapp_configured(tenant: Optional["Tenant"] = None) -> bool:
    """Public helper for endpoints to decide whether to attempt WhatsApp send."""
    return resolve_twilio_whatsapp_config(tenant) is not None


def send_waiting_list_ready_whatsapp(
    to_phone: str,
    customer_name: str,
    party_size: int,
    tenant_name: str,
    default_country: str = "ES",
    tenant: Optional["Tenant"] = None,
) -> bool:
    """Notify a waiting-list guest via WhatsApp that a table is ready (#551)."""
    cfg = resolve_twilio_whatsapp_config(tenant)
    if cfg is None:
        logger.warning("WhatsApp (Twilio) not configured; skipping waiting-list notify")
        return False

    e164 = normalize_phone_to_e164(to_phone, default_country=default_country)
    if not e164:
        logger.warning("Could not normalize phone to E.164: %s", to_phone[:20])
        return False

    body = (
        f"Hi {customer_name}, your table is ready at {tenant_name} "
        f"for a party of {party_size}. Please come to the host stand."
    )
    data = {
        "From": cfg.from_number,
        "To": _to_number(e164),
        "Body": body,
    }
    return _post_twilio_message(cfg, data, "waiting-list notify")


async def send_waiting_list_ready_whatsapp_async(
    to_phone: str,
    customer_name: str,
    party_size: int,
    tenant_name: str,
    default_country: str = "ES",
    tenant: Optional["Tenant"] = None,
) -> bool:
    """Async wrapper for waiting-list WhatsApp notify."""
    return await asyncio.to_thread(
        send_waiting_list_ready_whatsapp,
        to_phone,
        customer_name,
        party_size,
        tenant_name,
        default_country,
        tenant,
    )
