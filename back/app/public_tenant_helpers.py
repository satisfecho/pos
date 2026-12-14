"""Shared public-tenant helpers (#635 / docs/0124 slice 12).

Used by ``public_tenant_routes`` and remaining ``main`` handlers (tenant settings,
staff waiting-list, register URL normalize).
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import HTTPException
from pydantic import BaseModel as _BaseModel
from sqlmodel import Session, select

from . import models
from .api_errors import api_error_payload
from .contact_validation import normalize_email_address, normalize_phone_e164
from .settings import settings

_TAKE_AWAY_TABLE_NAMES = ("take away", "home ordering", "takeaway", "take-away")


class TenantSummary(_BaseModel):
    """Public tenant info for landing page / tenant picker / book page."""

    id: int
    name: str
    logo_filename: str | None = None
    header_background_filename: str | None = None
    description: str | None = None
    phone: str | None = None
    email: str | None = None
    whatsapp: str | None = None
    address: str | None = None
    city: str | None = None
    public_slug: str | None = None
    custom_domain: str | None = None
    public_layout_template: str = "menu_first"
    storefront_nav_about: bool = True
    storefront_nav_book: bool = True
    storefront_nav_waitlist: bool = True
    opening_hours: str | None = None
    public_background_color: str | None = None
    public_primary_color: str | None = None
    take_away_table_token: str | None = None  # Token for take-away/home ordering if a table is configured
    # Reservation rules (for book page and reservation view)
    reservation_prepayment_cents: int | None = None
    reservation_prepayment_text: str | None = None
    reservation_cancellation_policy: str | None = None
    reservation_arrival_tolerance_minutes: int | None = None
    reservation_dress_code: str | None = None
    public_google_review_url: str | None = None
    public_google_maps_url: str | None = None
    public_openstreetmap_url: str | None = None
    # Restaurant website (http(s) only; normalized)
    website: str | None = None
    # Effective legal links: tenant URL if set, else PUBLIC_* from server config
    terms_of_service_url: str | None = None
    privacy_policy_url: str | None = None
    # IANA timezone (e.g. Europe/Madrid) for public book page date/time UX
    timezone: str | None = None
    # Optional cap on guests per slot (for UI max party hint)
    reservation_max_guests_per_slot: int | None = None
    # Guest birthday capture (public book): show optional month/day + marketing consent when enabled
    guest_birthday_capture_enabled: bool = True
    guest_birthday_marketing_enabled: bool = False
    guest_birthday_consent_text: str | None = None
    # SMS marketing consent on public book (#592)
    sms_marketing_enabled: bool = False
    sms_consent_text: str | None = None
    # Public careers / Trabaja con nosotros (#447)
    careers_enabled: bool = False
    careers_why_text: str | None = None
    careers_retention_days: int = 180



def _mask_tenant_secret_fields(tenant_dict: dict) -> None:
    """Redact payment and SMTP secrets in tenant settings API responses."""
    for key in (
        "stripe_secret_key",
        "stripe_webhook_secret",
        "revolut_merchant_secret",
        "revolut_webhook_secret",
        "fiscal_aeat_api_secret",
        "tse_api_secret",
    ):
        val = tenant_dict.get(key)
        if val:
            tenant_dict[key] = (
                f"{val[:7]}...{val[-4:]}" if len(str(val)) > 11 else "***"
            )
    if tenant_dict.get("smtp_password"):
        tenant_dict["smtp_password"] = "********"
    enc_wa = tenant_dict.pop("whatsapp_twilio_auth_token_encrypted", None)
    tenant_dict.pop("whatsapp_twilio_auth_token", None)
    tenant_dict["whatsapp_twilio_auth_token_set"] = bool((enc_wa or "").strip())



def _take_away_table_token(session: Session, tenant_id: int) -> str | None:
    """Return token of the first active table named 'Take away' or 'Home ordering' (case-insensitive) for tenant."""
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == tenant_id).where(models.Table.is_active == True)
    ).all()
    for t in tables:
        if t and getattr(t, "name", None) and (t.name or "").strip().lower() in _TAKE_AWAY_TABLE_NAMES:
            return t.token
    return None


def _config_public_http_url(raw: str | None) -> str | None:
    """Normalize optional legal URL from app settings (env)."""
    if not raw or not isinstance(raw, str):
        return None
    s = raw.replace("\x00", "").strip()
    return _normalize_public_http_url(s) if s else None


def _public_url_from_app_base(suffix: str) -> str | None:
    """If PUBLIC_APP_BASE_URL is a valid http(s) URL, return it joined with suffix (e.g. /terms)."""
    raw = settings.public_app_base_url
    if not raw or not isinstance(raw, str):
        return None
    base = _normalize_public_http_url(raw.replace("\x00", "").strip())
    if not base:
        return None
    path = suffix if suffix.startswith("/") else f"/{suffix}"
    return base.rstrip("/") + path


def _global_terms_url() -> str | None:
    explicit = _config_public_http_url(settings.public_terms_of_service_url)
    if explicit:
        return explicit
    return _public_url_from_app_base("/terms")


def _global_privacy_url() -> str | None:
    explicit = _config_public_http_url(settings.public_privacy_policy_url)
    if explicit:
        return explicit
    return _public_url_from_app_base("/privacy")


def _legal_urls_effective(tenant: models.Tenant) -> tuple[str | None, str | None]:
    g_tos = _global_terms_url()
    g_priv = _global_privacy_url()
    t_tos = _normalize_public_http_url(tenant.public_terms_of_service_url)
    t_priv = _normalize_public_http_url(tenant.public_privacy_policy_url)
    return (t_tos or g_tos, t_priv or g_priv)


def _public_layout_summary_kwargs(t: models.Tenant) -> dict:
    from .public_layout import public_layout_api_fields

    return public_layout_api_fields(t)


def _tenant_to_summary(t: models.Tenant, session: Session) -> TenantSummary:
    take_away_token = _take_away_table_token(session, t.id)
    tos, priv = _legal_urls_effective(t)
    return TenantSummary(
        id=t.id,
        name=t.name,
        logo_filename=t.logo_filename,
        header_background_filename=t.header_background_filename,
        description=t.description,
        phone=t.phone,
        email=t.email,
        whatsapp=t.whatsapp,
        address=t.address,
        city=getattr(t, "city", None),
        public_slug=getattr(t, "public_slug", None),
        # Public surfaces only advertise verified BYOD hosts (#574)
        custom_domain=(
            getattr(t, "custom_domain", None)
            if getattr(t, "custom_domain_verified_at", None) is not None
            else None
        ),
        **_public_layout_summary_kwargs(t),
        opening_hours=t.opening_hours,
        public_background_color=t.public_background_color,
        public_primary_color=getattr(t, "public_primary_color", None),
        take_away_table_token=take_away_token,
        reservation_prepayment_cents=t.reservation_prepayment_cents,
        reservation_prepayment_text=t.reservation_prepayment_text,
        reservation_cancellation_policy=t.reservation_cancellation_policy,
        reservation_arrival_tolerance_minutes=t.reservation_arrival_tolerance_minutes,
        reservation_dress_code=t.reservation_dress_code,
        public_google_review_url=t.public_google_review_url,
        public_google_maps_url=t.public_google_maps_url,
        public_openstreetmap_url=t.public_openstreetmap_url,
        website=_normalize_public_http_url(t.website),
        terms_of_service_url=tos,
        privacy_policy_url=priv,
        timezone=t.timezone,
        reservation_max_guests_per_slot=t.reservation_max_guests_per_slot,
        guest_birthday_capture_enabled=bool(
            getattr(t, "guest_birthday_capture_enabled", True)
        ),
        guest_birthday_marketing_enabled=bool(
            getattr(t, "guest_birthday_marketing_enabled", False)
        ),
        guest_birthday_consent_text=getattr(t, "guest_birthday_consent_text", None),
        sms_marketing_enabled=bool(getattr(t, "sms_marketing_enabled", False)),
        sms_consent_text=getattr(t, "sms_consent_text", None),
        careers_enabled=bool(getattr(t, "careers_enabled", False)),
        careers_why_text=(getattr(t, "careers_why_text", None) or None)
        if bool(getattr(t, "careers_enabled", False))
        else None,
        careers_retention_days=int(getattr(t, "careers_retention_days", 180) or 180)
        if bool(getattr(t, "careers_enabled", False))
        else 180,
    )


def _normalize_public_http_url(raw: str | None) -> str | None:
    """Allow only http(s) URLs for public tenant links (review, maps); bounded length."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        return None
    s = raw.replace("\x00", "").strip()
    if not s:
        return None
    if len(s) > 2048:
        s = s[:2048]
    low = s.lower()
    if not (low.startswith("https://") or low.startswith("http://")):
        return None
    return s



def _waiting_list_create_fields(
    body: models.WaitingListEntryCreate,
    lang: str,
) -> tuple[str, str | None, str | None, int, bool, bool]:
    """Validate waiting-list create body: name, party, phone and/or email, notify prefs."""
    name = str(body.customer_name or "").replace("\x00", "").strip()
    if not name:
        raise HTTPException(status_code=400, detail=api_error_payload("customer_name_required", lang))
    if len(name) > 200:
        name = name[:200]

    party_size = int(body.party_size)
    if party_size < 1 or party_size > 99:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_party_size", lang))

    phone_raw = (body.customer_phone or "").strip()
    email_raw = (body.customer_email or "").strip()
    phone_e164: str | None = None
    email_norm: str | None = None
    if phone_raw:
        try:
            phone_e164 = normalize_phone_e164(phone_raw, settings.default_phone_country)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))
    if email_raw:
        try:
            email_norm = normalize_email_address(email_raw)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))
    if not phone_e164 and not email_norm:
        raise HTTPException(
            status_code=400, detail=api_error_payload("waiting_list_contact_required", lang)
        )

    notify_whatsapp = bool(body.notify_whatsapp)
    notify_email = bool(body.notify_email)
    if notify_whatsapp and not phone_e164:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("waiting_list_notify_whatsapp_needs_phone", lang),
        )
    if notify_email and not email_norm:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("waiting_list_notify_email_needs_email", lang),
        )
    return name, phone_e164, email_norm, party_size, notify_whatsapp, notify_email



def _waiting_list_preferred_date_from_body(
    body: models.WaitingListEntryCreate, lang: str
) -> date | None:
    """Optional preferred_date for multi-day host calendar (#579)."""
    raw = getattr(body, "preferred_date", None)
    if raw is None or raw == "":
        return None
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    try:
        from app.main import _parse_reservation_date

        return _parse_reservation_date(str(raw))
    except ValueError:
        raise HTTPException(
            status_code=400, detail=api_error_payload("invalid_reservation_datetime", lang)
        )


def _waiting_list_entry_to_dict(
    entry: models.WaitingListEntry, include_client_tech: bool = False
) -> dict:
    pref = getattr(entry, "preferred_date", None)
    out = {
        "id": entry.id,
        "tenant_id": entry.tenant_id,
        "customer_name": entry.customer_name,
        "customer_phone": entry.customer_phone,
        "customer_email": entry.customer_email,
        "party_size": entry.party_size,
        "status": entry.status.value,
        "notify_whatsapp": bool(getattr(entry, "notify_whatsapp", False)),
        "notify_email": bool(getattr(entry, "notify_email", False)),
        "notified_at": entry.notified_at.isoformat() if entry.notified_at else None,
        "preferred_date": pref.isoformat() if pref else None,
        "table_id": getattr(entry, "table_id", None),
        "seated_at": (
            entry.seated_at.isoformat()
            if getattr(entry, "seated_at", None)
            else None
        ),
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "updated_at": entry.updated_at.isoformat() if entry.updated_at else None,
        "deleted_at": entry.deleted_at.isoformat() if getattr(entry, "deleted_at", None) else None,
    }
    if include_client_tech:
        out["client_ip"] = entry.client_ip
        out["client_user_agent"] = entry.client_user_agent
        out["deleted_by_user_id"] = getattr(entry, "deleted_by_user_id", None)
    return out


