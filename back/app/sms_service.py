"""
SMS sending via Twilio for marketing win-back (#592).

Reuses platform TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN (and optional per-tenant
WhatsApp Twilio credentials). SMS From is TWILIO_SMS_FROM or tenant.sms_twilio_from.
Distinct from WhatsApp (whatsapp: prefix) and from waitlist paging (#579).
"""

from __future__ import annotations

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


@dataclass(frozen=True)
class TwilioSmsConfig:
    account_sid: str
    auth_token: str
    from_number: str


def _normalize_sms_from(raw: str) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    if value.startswith("whatsapp:"):
        value = value[len("whatsapp:") :].strip()
    if value and not value.startswith("+"):
        value = "+" + value
    return value


def resolve_twilio_sms_config(tenant: Optional["Tenant"] = None) -> TwilioSmsConfig | None:
    """
    Resolve Twilio credentials + SMS From number.

    Credentials: complete tenant WhatsApp Twilio set, else platform TWILIO_*.
    From: tenant.sms_twilio_from when set, else TWILIO_SMS_FROM.
    """
    tenant_sid = ""
    tenant_token = None
    if tenant is not None:
        tenant_sid = (getattr(tenant, "whatsapp_twilio_account_sid", None) or "").strip()
        tenant_token = decrypt_whatsapp_auth_token(
            getattr(tenant, "whatsapp_twilio_auth_token_encrypted", None)
        )

    sms_from = ""
    if tenant is not None:
        sms_from = _normalize_sms_from(getattr(tenant, "sms_twilio_from", None) or "")
    if not sms_from:
        sms_from = _normalize_sms_from(settings.twilio_sms_from or "")

    if tenant_sid and tenant_token and sms_from:
        return TwilioSmsConfig(
            account_sid=tenant_sid,
            auth_token=tenant_token,
            from_number=sms_from,
        )

    plat_sid = (settings.twilio_account_sid or "").strip()
    plat_token = (settings.twilio_auth_token or "").strip()
    if plat_sid and plat_token and sms_from:
        return TwilioSmsConfig(
            account_sid=plat_sid,
            auth_token=plat_token,
            from_number=sms_from,
        )
    return None


def is_sms_configured(tenant: Optional["Tenant"] = None) -> bool:
    return resolve_twilio_sms_config(tenant) is not None


def win_back_sms_body(
    customer_name: str,
    tenant_name: str,
    *,
    unsubscribe_url: str | None = None,
) -> str:
    name = (customer_name or "").strip() or "there"
    restaurant = (tenant_name or "").strip() or "us"
    body = (
        f"Hi {name}, we miss you at {restaurant}! "
        f"Come back soon - we would love to see you again."
    )
    url = (unsubscribe_url or "").strip()
    if url:
        body = f"{body} Stop SMS: {url}"
    # Keep under typical single-segment SMS when possible; Twilio accepts longer.
    return body[:480]


def send_sms(
    to_phone: str,
    body: str,
    *,
    default_country: str = "ES",
    tenant: Optional["Tenant"] = None,
    log_label: str = "SMS",
) -> bool:
    """Send a plain SMS via Twilio. Returns True on HTTP 200/201."""
    cfg = resolve_twilio_sms_config(tenant)
    if cfg is None:
        logger.warning("%s skipped: Twilio SMS not configured", log_label)
        return False

    e164 = normalize_phone_to_e164(to_phone, default_country=default_country)
    if not e164:
        logger.warning("%s skipped: could not normalize phone", log_label)
        return False

    text = (body or "").strip()
    if not text:
        logger.warning("%s skipped: empty body", log_label)
        return False

    url = f"https://api.twilio.com/2010-04-01/Accounts/{cfg.account_sid}/Messages.json"
    data = {"From": cfg.from_number, "To": e164, "Body": text}
    try:
        resp = requests.post(
            url, auth=(cfg.account_sid, cfg.auth_token), data=data, timeout=15
        )
        if resp.status_code in (200, 201):
            logger.info("%s sent to %s…", log_label, e164[:6])
            return True
        logger.error(
            "Twilio SMS %s failed: %s %s",
            log_label,
            resp.status_code,
            (resp.text or "")[:500],
        )
        return False
    except Exception as e:
        logger.exception("SMS send error (%s): %s", log_label, e)
        return False
