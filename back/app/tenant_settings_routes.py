"""Tenant settings / opening-hours / kitchen stations / logo HTTP (#647 / docs/0124 slice 13).

Paths stay under ``/tenant/...``. Permission-gated via ``SETTINGS_READ`` /
``SETTINGS_UPDATE``. Behaviour matches the previous handlers in ``main.py``.
Shared raster/product image helpers stay in ``main`` (lazy-imported for logo upload).
"""

from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel as _BaseModel, Field
from sqlalchemy import exists, or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from . import models, security
from . import dish_ready_alert as dish_ready_alert_svc
from . import email_service as email_svc
from . import sms_marketing as sms_marketing_svc
from . import staff_otp_policy as staff_otp_policy_svc
from . import strict_must_pay as strict_must_pay_svc
from . import tenant_activity as tenant_activity_svc
from .api_errors import api_error_payload
from .clock_qr_util import (
    clock_qr_tokens_equal,
    decrypt_clock_qr_token_from_storage,
    encrypt_clock_qr_token_for_storage,
    generate_clock_qr_token,
    hash_clock_qr_token,
)
from .db import get_session, release_db_session
from .fiscal_invoice_service import assert_fiscal_mode_allowed
from .kitchen_stations_util import normalize_display_route, validate_kitchen_station_belongs
from .opening_hours_effective import effective_weekly_json_preview
from .permissions import (
    Permission,
    normalize_unmark_paid_roles,
    require_permission,
    unmark_roles_are_managers_only,
)
from .public_tenant_helpers import _mask_tenant_secret_fields, _normalize_public_http_url
from .rate_limits import _rate_limit_key_user, limiter
from .reservation_email_template import MAX_BODY_LEN, MAX_SUBJECT_LEN
from .settings import settings
from .svg_sanitize import SvgSanitizeError, sanitize_svg
from .tenant_currency import (
    apply_tenant_currency_api_dict,
    normalize_tenant_currency_fields,
    sync_tenant_currency_symbol_from_code,
)
from .tenant_ui_modules import merge_tenant_ui_modules_patch, resolve_tenant_ui_modules
from .tse_service import assert_tse_mode_allowed
from .whatsapp_credentials import encrypt_whatsapp_auth_token
from .contact_validation import normalize_email_address

# Same upload roots/limits as main (product image routes still live there).
UPLOADS_DIR = Path(__file__).parent.parent / "uploads"
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/avif"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024

router = APIRouter()


def get_file_size(file_path: Path) -> int | None:
    from app.main import get_file_size as _fn

    return _fn(file_path)


def format_file_size(size_bytes: int | None) -> str:
    from app.main import format_file_size as _fn

    return _fn(size_bytes)


def optimize_image(image_data: bytes, content_type: str) -> bytes:
    from app.main import optimize_image as _fn

    return _fn(image_data, content_type)


def _infer_content_type_from_filename(filename: str | None) -> str | None:
    from app.main import _infer_content_type_from_filename as _fn

    return _fn(filename)


def _tip_presets_from_request(raw: Any) -> list[int]:
    from app.main import _tip_presets_from_request as _fn

    return _fn(raw)


def _parse_reservation_date(s: str) -> date:
    from app.main import _parse_reservation_date as _fn

    return _fn(s)


# ============ TENANT SETTINGS ============


def _attach_platform_readiness_to_tenant_dict(
    tenant_dict: dict, tenant: models.Tenant
) -> None:
    """Add non-secret platform readiness flags for Settings UX (#466, #468)."""
    from . import fiscal_invoice_service as fiscal_svc
    from . import livekit_reservation as lk_res
    from . import tse_service as tse_svc
    from .fiscal_providers import live_credentials_ready as fiscal_creds_ready
    from .tse_providers import live_credentials_ready as tse_creds_ready

    tenant_dict["reservation_agent_platform_configured"] = (
        lk_res.livekit_reservation_agent_configured()
    )
    tenant_dict["reservation_agent_platform_allowlisted"] = (
        lk_res.livekit_reservation_agent_allowlist_allows(tenant.id)
    )

    fiscal_unlock = bool(getattr(settings, "fiscal_live_unlock", False))
    fiscal_creds = bool(fiscal_creds_ready())
    tenant_dict["fiscal_live_unlock"] = fiscal_unlock
    tenant_dict["fiscal_middleware_credentials_ready"] = fiscal_creds
    tenant_dict["fiscal_live_platform_ready"] = bool(fiscal_svc.live_mode_allowed())

    tse_unlock = bool(getattr(settings, "tse_live_unlock", False))
    tse_creds = bool(tse_creds_ready())
    tenant_dict["tse_live_unlock"] = tse_unlock
    tenant_dict["tse_provider_credentials_ready"] = tse_creds
    tenant_dict["tse_live_platform_ready"] = bool(tse_svc.live_mode_allowed())


@router.get("/tenant/settings")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def get_tenant_settings(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get tenant/business profile settings."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Get logo file size if exists
    logo_size = None
    if tenant.logo_filename:
        logo_path = (
            UPLOADS_DIR / str(current_user.tenant_id) / "logo" / tenant.logo_filename
        )
        logo_size = get_file_size(logo_path)

    # Convert tenant to dict and add file size (ensure id is present for client logo URL)
    # Exclude relationship to avoid serialization issues (users list)
    tenant_dict = tenant.model_dump(exclude={"users"})
    tenant_dict["id"] = tenant.id
    tenant_dict["logo_size_bytes"] = logo_size
    tenant_dict["logo_size_formatted"] = format_file_size(logo_size)

    _mask_tenant_secret_fields(tenant_dict)

    apply_tenant_currency_api_dict(tenant_dict)
    tenant_dict["ui_modules"] = resolve_tenant_ui_modules(tenant.ui_modules)
    from .staff_home import tenant_staff_home_mode
    from .waiter_floor_settings import tenant_waiter_floor_recent_orders_limit

    tenant_dict["staff_home_mode"] = tenant_staff_home_mode(tenant)
    tenant_dict["waiter_floor_recent_orders_limit"] = tenant_waiter_floor_recent_orders_limit(
        tenant
    )
    from .public_layout import apply_public_layout_api_dict

    apply_public_layout_api_dict(tenant_dict, tenant)

    tenant_dict.pop("clock_qr_token_hash", None)
    tenant_dict.pop("clock_qr_token_encrypted", None)
    tenant_dict["clock_qr_active"] = bool(tenant.clock_qr_token_hash)
    tenant_dict["clock_qr_downloadable"] = bool(
        tenant.clock_qr_token_hash and (tenant.clock_qr_token_encrypted or "").strip()
    )

    _attach_platform_readiness_to_tenant_dict(tenant_dict, tenant)

    # BYOD ownership UX (#574): status + challenge instructions for Settings
    from .tenant_custom_domain import (
        WELL_KNOWN_PATH,
        custom_domain_status,
        custom_domain_txt_name,
    )

    status = custom_domain_status(tenant)
    tenant_dict["custom_domain_status"] = status
    domain = (tenant.custom_domain or "").strip()
    challenge = (getattr(tenant, "custom_domain_challenge", None) or "").strip() or None
    tenant_dict["custom_domain_challenge"] = challenge
    tenant_dict["custom_domain_txt_name"] = (
        custom_domain_txt_name(domain) if domain else None
    )
    tenant_dict["custom_domain_http_path"] = WELL_KNOWN_PATH if domain else None
    verified_at = getattr(tenant, "custom_domain_verified_at", None)
    tenant_dict["custom_domain_verified_at"] = (
        verified_at.isoformat() if verified_at is not None else None
    )

    return tenant_dict


@router.put("/tenant/settings")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def update_tenant_settings(
    request: Request,
    response: Response,
    tenant_update: models.TenantUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update tenant/business profile settings."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    cash_before = tenant_activity_svc.snapshot_cash_settings(tenant)

    # Update fields if provided (convert empty strings to None)
    if tenant_update.name is not None:
        tenant.name = (
            tenant_update.name.strip()
            if isinstance(tenant_update.name, str)
            else tenant_update.name
        )
    if tenant_update.business_type is not None:
        tenant.business_type = (
            tenant_update.business_type if tenant_update.business_type else None
        )
    if tenant_update.description is not None:
        tenant.description = (
            tenant_update.description.strip() if tenant_update.description else None
        )
    if tenant_update.phone is not None:
        tenant.phone = tenant_update.phone.strip() if tenant_update.phone else None
    if tenant_update.whatsapp is not None:
        tenant.whatsapp = (
            tenant_update.whatsapp.strip() if tenant_update.whatsapp else None
        )
    if tenant_update.email is not None:
        tenant.email = tenant_update.email.strip() if tenant_update.email else None
    if tenant_update.address is not None:
        tenant.address = (
            tenant_update.address.strip() if tenant_update.address else None
        )
    if tenant_update.city is not None:
        tenant.city = (
            tenant_update.city.strip()[:120] if tenant_update.city else None
        )
    if tenant_update.public_slug is not None:
        from .tenant_public_slug import normalize_public_slug

        raw_slug = (
            tenant_update.public_slug.strip()
            if isinstance(tenant_update.public_slug, str)
            else ""
        )
        if not raw_slug:
            # Empty clears so ensure can regenerate from name+city below
            tenant.public_slug = None
        else:
            norm = normalize_public_slug(raw_slug)
            if not norm:
                raise HTTPException(
                    status_code=400,
                    detail="public_slug must be a URL-safe slug (letters, numbers, hyphens)",
                )
            taken = session.exec(
                select(models.Tenant).where(
                    models.Tenant.public_slug == norm,
                    models.Tenant.id != tenant.id,
                )
            ).first()
            if taken:
                raise HTTPException(
                    status_code=400,
                    detail="public_slug is already in use by another restaurant",
                )
            tenant.public_slug = norm
    if tenant_update.custom_domain is not None:
        from .tenant_custom_domain import (
            CustomDomainError,
            assign_custom_domain_pending,
            clear_custom_domain,
            normalize_custom_domain,
        )

        raw_domain = (
            tenant_update.custom_domain.strip()
            if isinstance(tenant_update.custom_domain, str)
            else ""
        )
        if not raw_domain:
            clear_custom_domain(tenant)
        else:
            try:
                norm_domain = normalize_custom_domain(raw_domain)
            except CustomDomainError as exc:
                raise HTTPException(status_code=400, detail=exc.message) from exc
            if not norm_domain:
                clear_custom_domain(tenant)
            else:
                taken = session.exec(
                    select(models.Tenant).where(
                        models.Tenant.custom_domain == norm_domain,
                        models.Tenant.id != tenant.id,
                    )
                ).first()
                if taken:
                    raise HTTPException(
                        status_code=400,
                        detail="custom_domain is already in use by another restaurant",
                    )
                assign_custom_domain_pending(tenant, norm_domain)
    if tenant_update.website is not None:
        tenant.website = (
            tenant_update.website.strip() if tenant_update.website else None
        )
    if tenant_update.tax_id is not None:
        tenant.tax_id = (
            tenant_update.tax_id.strip() if tenant_update.tax_id else None
        )
    if tenant_update.cif is not None:
        tenant.cif = (
            tenant_update.cif.strip() if tenant_update.cif else None
        )
    if tenant_update.ccc is not None:
        tenant.ccc = (
            tenant_update.ccc.strip() if tenant_update.ccc else None
        )
    if tenant_update.opening_hours is not None:
        tenant.opening_hours = (
            tenant_update.opening_hours.strip() if tenant_update.opening_hours else None
        )
    if tenant_update.immediate_payment_required is not None:
        tenant.immediate_payment_required = tenant_update.immediate_payment_required
    if tenant_update.strict_must_pay_to_close is not None:
        tenant.strict_must_pay_to_close = bool(tenant_update.strict_must_pay_to_close)
    if tenant_update.inventory_allow_negative_stock is not None:
        tenant.inventory_allow_negative_stock = bool(
            tenant_update.inventory_allow_negative_stock
        )
    if tenant_update.strict_must_pay_dine_in is not None:
        tenant.strict_must_pay_dine_in = bool(tenant_update.strict_must_pay_dine_in)
    if tenant_update.strict_must_pay_takeaway is not None:
        tenant.strict_must_pay_takeaway = bool(tenant_update.strict_must_pay_takeaway)
    if tenant_update.strict_must_pay_delivery is not None:
        tenant.strict_must_pay_delivery = bool(tenant_update.strict_must_pay_delivery)
    if tenant_update.strict_must_pay_allow_override is not None:
        tenant.strict_must_pay_allow_override = bool(
            tenant_update.strict_must_pay_allow_override
        )
    if tenant_update.unmark_paid_roles is not None:
        roles = normalize_unmark_paid_roles(tenant_update.unmark_paid_roles, managers_only=True)
        # Reject unknown roles outside the candidate set (already filtered); require owner.
        tenant.unmark_paid_roles = sorted(roles)
        tenant.unmark_paid_managers_only = unmark_roles_are_managers_only(roles)
    elif tenant_update.unmark_paid_managers_only is not None:
        # Legacy boolean: map to role list.
        managers_only = bool(tenant_update.unmark_paid_managers_only)
        tenant.unmark_paid_managers_only = managers_only
        tenant.unmark_paid_roles = sorted(
            normalize_unmark_paid_roles(None, managers_only=managers_only)
        )
    if tenant_update.delete_paid_orders_owner_only is not None:
        tenant.delete_paid_orders_owner_only = bool(
            tenant_update.delete_paid_orders_owner_only
        )
    if tenant_update.require_staff_otp is not None:
        want = bool(tenant_update.require_staff_otp)
        if want and not (
            getattr(current_user, "otp_enabled", False)
            and getattr(current_user, "otp_secret", None)
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=api_error_payload(
                    "otp_enforce_requires_own_otp",
                    request.headers.get("accept-language", "en")[:5] or "en",
                ),
            )
        tenant.require_staff_otp = want
    # Use model_fields_set so explicit null clears the default (None alone is the unset default).
    if "default_tax_id" in tenant_update.model_fields_set:
        if tenant_update.default_tax_id:
            tax = session.get(models.Tax, tenant_update.default_tax_id)
            if not tax or tax.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=400, detail="Invalid default tax")
        tenant.default_tax_id = tenant_update.default_tax_id or None

    if tenant_update.currency_code is not None:
        currency_code = (
            tenant_update.currency_code.strip().upper()
            if isinstance(tenant_update.currency_code, str)
            else None
        )
        if currency_code:
            if len(currency_code) != 3 or not currency_code.isalpha():
                raise HTTPException(
                    status_code=400,
                    detail="currency_code must be a 3-letter ISO code (e.g. EUR)",
                )
            tenant.currency_code = currency_code
        else:
            tenant.currency_code = None

    # Legacy currency symbol (still accepted; not used for Stripe anymore if currency_code is set)
    if tenant_update.currency is not None:
        tenant.currency = (
            tenant_update.currency.strip()
            if isinstance(tenant_update.currency, str)
            and tenant_update.currency.strip()
            else None
        )

    if tenant.currency_code:
        sym = sync_tenant_currency_symbol_from_code(tenant.currency_code)
        if sym is not None:
            tenant.currency = sym

    if tenant_update.default_language is not None:
        lang = (
            tenant_update.default_language.strip()
            if isinstance(tenant_update.default_language, str)
            else None
        )
        tenant.default_language = lang or None

    if tenant_update.timezone is not None:
        tz_val = (
            tenant_update.timezone.strip()
            if isinstance(tenant_update.timezone, str)
            else None
        )
        if tz_val:
            try:
                ZoneInfo(tz_val)
            except (KeyError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid timezone: {tz_val}. Use IANA format (e.g. America/Mazatlan)",
                )
            tenant.timezone = tz_val
        else:
            tenant.timezone = None

    if tenant_update.country_code is not None:
        cc_raw = (
            tenant_update.country_code.strip().upper()
            if isinstance(tenant_update.country_code, str)
            else None
        )
        if cc_raw:
            if len(cc_raw) != 2 or not cc_raw.isalpha():
                raise HTTPException(
                    status_code=400,
                    detail="country_code must be a 2-letter ISO 3166-1 code (e.g. ES, IN)",
                )
            tenant.country_code = cc_raw
        else:
            tenant.country_code = None

    if tenant_update.stripe_secret_key is not None:
        # Only update if a non-empty value is provided
        # Empty string or None means don't change the existing value
        if (
            tenant_update.stripe_secret_key
            and isinstance(tenant_update.stripe_secret_key, str)
            and tenant_update.stripe_secret_key.strip()
        ):
            tenant.stripe_secret_key = tenant_update.stripe_secret_key.strip()
        # If empty/None, we don't update (keep existing value)
    if tenant_update.stripe_publishable_key is not None:
        tenant.stripe_publishable_key = (
            tenant_update.stripe_publishable_key.strip()
            if isinstance(tenant_update.stripe_publishable_key, str)
            and tenant_update.stripe_publishable_key.strip()
            else None
        )
    if tenant_update.revolut_merchant_secret is not None:
        if (
            isinstance(tenant_update.revolut_merchant_secret, str)
            and tenant_update.revolut_merchant_secret.strip()
        ):
            tenant.revolut_merchant_secret = tenant_update.revolut_merchant_secret.strip()
        # Empty = don't change (same as Stripe secret)
    if tenant_update.stripe_webhook_secret is not None:
        if (
            isinstance(tenant_update.stripe_webhook_secret, str)
            and tenant_update.stripe_webhook_secret.strip()
        ):
            tenant.stripe_webhook_secret = tenant_update.stripe_webhook_secret.strip()
    if tenant_update.revolut_webhook_secret is not None:
        if (
            isinstance(tenant_update.revolut_webhook_secret, str)
            and tenant_update.revolut_webhook_secret.strip()
        ):
            tenant.revolut_webhook_secret = tenant_update.revolut_webhook_secret.strip()
    if tenant_update.stripe_crypto_enabled is not None:
        tenant.stripe_crypto_enabled = bool(tenant_update.stripe_crypto_enabled)
    if tenant_update.cash_only_payments_ack is not None:
        tenant.cash_only_payments_ack = bool(tenant_update.cash_only_payments_ack)

    if tenant_update.fiscal_mode is not None:
        fm = tenant_update.fiscal_mode.strip().lower() if isinstance(tenant_update.fiscal_mode, str) else ""
        if fm in ("off", "test", "live"):
            assert_fiscal_mode_allowed(fm)
            tenant.fiscal_mode = fm
        elif fm == "":
            tenant.fiscal_mode = "off"
        else:
            raise HTTPException(status_code=400, detail="fiscal_mode must be off, test, or live")
    if tenant_update.fiscal_invoice_series is not None:
        s = tenant_update.fiscal_invoice_series.strip() if isinstance(tenant_update.fiscal_invoice_series, str) else ""
        if s:
            if len(s) > 32:
                raise HTTPException(status_code=400, detail="fiscal_invoice_series too long")
            tenant.fiscal_invoice_series = s
        else:
            tenant.fiscal_invoice_series = "VF"
    if tenant_update.fiscal_aeat_api_secret is not None:
        if isinstance(tenant_update.fiscal_aeat_api_secret, str) and tenant_update.fiscal_aeat_api_secret.strip():
            tenant.fiscal_aeat_api_secret = tenant_update.fiscal_aeat_api_secret.strip()[:512]
        # Empty = keep existing

    if tenant_update.precuenta_print_disclaimer_mode is not None:
        pdm = (
            tenant_update.precuenta_print_disclaimer_mode.strip().lower()
            if isinstance(tenant_update.precuenta_print_disclaimer_mode, str)
            else ""
        )
        if pdm in ("auto", "on", "off"):
            tenant.precuenta_print_disclaimer_mode = pdm
        elif pdm == "":
            tenant.precuenta_print_disclaimer_mode = "auto"
        else:
            raise HTTPException(
                status_code=400,
                detail="precuenta_print_disclaimer_mode must be auto, on, or off",
            )
    if tenant_update.thermal_paper_mm is not None:
        from .print_service import normalize_thermal_paper_mm

        tenant.thermal_paper_mm = normalize_thermal_paper_mm(
            tenant_update.thermal_paper_mm
        )
    if tenant_update.thermal_print_protocol is not None:
        from .print_service import normalize_thermal_print_protocol

        raw_proto = (
            tenant_update.thermal_print_protocol.strip().lower()
            if isinstance(tenant_update.thermal_print_protocol, str)
            else ""
        )
        if raw_proto and raw_proto not in ("escpos", "plain"):
            raise HTTPException(
                status_code=400,
                detail="thermal_print_protocol must be escpos or plain",
            )
        tenant.thermal_print_protocol = normalize_thermal_print_protocol(
            raw_proto or "escpos"
        )
    if tenant_update.receipt_merge_identical_items is not None:
        tenant.receipt_merge_identical_items = bool(
            tenant_update.receipt_merge_identical_items
        )
    if tenant_update.kitchen_ticket_layout is not None:
        from .print_service import normalize_kitchen_ticket_layout

        raw_layout = (
            tenant_update.kitchen_ticket_layout.strip().lower()
            if isinstance(tenant_update.kitchen_ticket_layout, str)
            else ""
        )
        if raw_layout and raw_layout not in ("classic", "compact"):
            raise HTTPException(
                status_code=400,
                detail="kitchen_ticket_layout must be classic or compact",
            )
        tenant.kitchen_ticket_layout = normalize_kitchen_ticket_layout(
            raw_layout or "classic"
        )
    if tenant_update.mcp_enabled is not None:
        from . import mcp_service as mcp_svc

        if not mcp_svc.can_manage_mcp_keys(current_user, tenant):
            raise HTTPException(
                status_code=403,
                detail="Only owner (or admin when allowed) may change MCP settings",
            )
        tenant.mcp_enabled = bool(tenant_update.mcp_enabled)
    if tenant_update.mcp_admin_may_manage_keys is not None:
        if current_user.role != models.UserRole.owner:
            raise HTTPException(
                status_code=403,
                detail="Only owner may change who can manage MCP keys",
            )
        tenant.mcp_admin_may_manage_keys = bool(tenant_update.mcp_admin_may_manage_keys)
    if tenant_update.dish_ready_alert_enabled is not None:
        tenant.dish_ready_alert_enabled = bool(tenant_update.dish_ready_alert_enabled)
    if tenant_update.dish_ready_alert_sound is not None:
        tenant.dish_ready_alert_sound = dish_ready_alert_svc.normalize_dish_ready_sound(
            tenant_update.dish_ready_alert_sound
        )
    if tenant_update.dish_ready_alert_vibrate is not None:
        tenant.dish_ready_alert_vibrate = bool(tenant_update.dish_ready_alert_vibrate)
    if tenant_update.dish_ready_alert_broadcast is not None:
        tenant.dish_ready_alert_broadcast = bool(tenant_update.dish_ready_alert_broadcast)
    if tenant_update.fiscal_country is not None:
        fc = (
            tenant_update.fiscal_country.strip().upper()
            if isinstance(tenant_update.fiscal_country, str)
            else ""
        )
        if fc == "":
            tenant.fiscal_country = None
        elif len(fc) == 2 and fc.isalpha():
            tenant.fiscal_country = fc
        else:
            raise HTTPException(
                status_code=400,
                detail="fiscal_country must be a 2-letter ISO code (e.g. DE, ES) or empty",
            )
    if tenant_update.tse_mode is not None:
        tm = tenant_update.tse_mode.strip().lower() if isinstance(tenant_update.tse_mode, str) else ""
        if tm in ("off", "test", "live"):
            assert_tse_mode_allowed(tm)
            tenant.tse_mode = tm
        elif tm == "":
            tenant.tse_mode = "off"
        else:
            raise HTTPException(status_code=400, detail="tse_mode must be off, test, or live")
    if tenant_update.tse_client_id is not None:
        cid = (
            tenant_update.tse_client_id.strip()
            if isinstance(tenant_update.tse_client_id, str)
            else ""
        )
        tenant.tse_client_id = cid[:128] if cid else None
    if tenant_update.tse_api_secret is not None:
        if isinstance(tenant_update.tse_api_secret, str) and tenant_update.tse_api_secret.strip():
            tenant.tse_api_secret = tenant_update.tse_api_secret.strip()[:512]
        # Empty = keep existing

    # Per-tenant SMTP / email (optional; fallback to global config)
    if tenant_update.smtp_host is not None:
        tenant.smtp_host = (
            tenant_update.smtp_host.strip()
            if isinstance(tenant_update.smtp_host, str) and tenant_update.smtp_host.strip()
            else None
        )
    if tenant_update.smtp_port is not None:
        tenant.smtp_port = tenant_update.smtp_port if tenant_update.smtp_port > 0 else None
    if tenant_update.smtp_use_tls is not None:
        tenant.smtp_use_tls = tenant_update.smtp_use_tls
    if tenant_update.smtp_user is not None:
        tenant.smtp_user = (
            tenant_update.smtp_user.strip()
            if isinstance(tenant_update.smtp_user, str) and tenant_update.smtp_user.strip()
            else None
        )
    if tenant_update.smtp_password is not None and isinstance(tenant_update.smtp_password, str):
        # Only update if non-empty (empty = keep existing)
        if tenant_update.smtp_password.strip():
            tenant.smtp_password = tenant_update.smtp_password.strip()
    if tenant_update.whatsapp_content_sid is not None:
        tenant.whatsapp_content_sid = (
            tenant_update.whatsapp_content_sid.strip()[:64]
            if isinstance(tenant_update.whatsapp_content_sid, str)
            and tenant_update.whatsapp_content_sid.strip()
            else None
        )
    if tenant_update.whatsapp_twilio_account_sid is not None:
        tenant.whatsapp_twilio_account_sid = (
            tenant_update.whatsapp_twilio_account_sid.strip()[:64]
            if isinstance(tenant_update.whatsapp_twilio_account_sid, str)
            and tenant_update.whatsapp_twilio_account_sid.strip()
            else None
        )
    if tenant_update.whatsapp_twilio_from is not None:
        tenant.whatsapp_twilio_from = (
            tenant_update.whatsapp_twilio_from.strip()[:32]
            if isinstance(tenant_update.whatsapp_twilio_from, str)
            and tenant_update.whatsapp_twilio_from.strip()
            else None
        )
    if tenant_update.whatsapp_twilio_auth_token is not None and isinstance(
        tenant_update.whatsapp_twilio_auth_token, str
    ):
        if tenant_update.whatsapp_twilio_auth_token.strip():
            tenant.whatsapp_twilio_auth_token_encrypted = encrypt_whatsapp_auth_token(
                tenant_update.whatsapp_twilio_auth_token.strip()
            )
    if tenant_update.email_from is not None:
        tenant.email_from = (
            tenant_update.email_from.strip()
            if isinstance(tenant_update.email_from, str) and tenant_update.email_from.strip()
            else None
        )
    if tenant_update.email_from_name is not None:
        tenant.email_from_name = (
            tenant_update.email_from_name.strip()
            if isinstance(tenant_update.email_from_name, str)
            and tenant_update.email_from_name.strip()
            else None
        )

    if tenant_update.reservation_confirmation_email_subject is not None:
        raw = tenant_update.reservation_confirmation_email_subject
        if isinstance(raw, str):
            s = raw.replace("\x00", "").strip()
            tenant.reservation_confirmation_email_subject = s[:MAX_SUBJECT_LEN] if s else None
        else:
            tenant.reservation_confirmation_email_subject = None
    if tenant_update.reservation_confirmation_email_body is not None:
        raw = tenant_update.reservation_confirmation_email_body
        if isinstance(raw, str):
            s = raw.replace("\x00", "").strip()
            tenant.reservation_confirmation_email_body = s[:MAX_BODY_LEN] if s else None
        else:
            tenant.reservation_confirmation_email_body = None

    if tenant_update.public_background_color is not None:
        val = (
            tenant_update.public_background_color.strip()
            if isinstance(tenant_update.public_background_color, str)
            else None
        )
        if val:
            if not val.startswith("#"):
                val = "#" + val
            if len(val) <= 20 and all(c in "0123456789abcdefABCDEF#" for c in val):
                tenant.public_background_color = val
            else:
                tenant.public_background_color = None
        else:
            tenant.public_background_color = None

    if tenant_update.public_primary_color is not None:
        val = (
            tenant_update.public_primary_color.strip()
            if isinstance(tenant_update.public_primary_color, str)
            else None
        )
        if val:
            if not val.startswith("#"):
                val = "#" + val
            if len(val) <= 20 and all(c in "0123456789abcdefABCDEF#" for c in val):
                tenant.public_primary_color = val
            else:
                tenant.public_primary_color = None
        else:
            tenant.public_primary_color = None

    if tenant_update.public_google_review_url is not None:
        tenant.public_google_review_url = _normalize_public_http_url(
            tenant_update.public_google_review_url
        )
    if tenant_update.public_google_maps_url is not None:
        tenant.public_google_maps_url = _normalize_public_http_url(
            tenant_update.public_google_maps_url
        )
    if tenant_update.public_openstreetmap_url is not None:
        tenant.public_openstreetmap_url = _normalize_public_http_url(
            tenant_update.public_openstreetmap_url
        )
    if tenant_update.public_terms_of_service_url is not None:
        tenant.public_terms_of_service_url = _normalize_public_http_url(
            tenant_update.public_terms_of_service_url
        )
    if tenant_update.public_privacy_policy_url is not None:
        tenant.public_privacy_policy_url = _normalize_public_http_url(
            tenant_update.public_privacy_policy_url
        )

    # Reservation options (pre-payment, policies, reminders)
    if tenant_update.reservation_prepayment_cents is not None:
        v = tenant_update.reservation_prepayment_cents
        tenant.reservation_prepayment_cents = v if v >= 0 else None
    if tenant_update.reservation_prepayment_text is not None:
        tenant.reservation_prepayment_text = (
            tenant_update.reservation_prepayment_text.strip()
            if isinstance(tenant_update.reservation_prepayment_text, str)
            and tenant_update.reservation_prepayment_text.strip()
            else None
        )
    if tenant_update.reservation_cancellation_policy is not None:
        tenant.reservation_cancellation_policy = (
            tenant_update.reservation_cancellation_policy.strip()
            if isinstance(tenant_update.reservation_cancellation_policy, str)
            and tenant_update.reservation_cancellation_policy.strip()
            else None
        )
    if tenant_update.reservation_arrival_tolerance_minutes is not None:
        v = tenant_update.reservation_arrival_tolerance_minutes
        tenant.reservation_arrival_tolerance_minutes = v if v >= 0 else None
    if tenant_update.reservation_average_table_turn_minutes is not None:
        v = tenant_update.reservation_average_table_turn_minutes
        if v <= 0:
            tenant.reservation_average_table_turn_minutes = None
        elif v > 24 * 60:
            raise HTTPException(
                status_code=400,
                detail="reservation_average_table_turn_minutes must be between 1 and 1440",
            )
        else:
            tenant.reservation_average_table_turn_minutes = v
    if tenant_update.reservation_slot_minutes is not None:
        v = tenant_update.reservation_slot_minutes
        if v <= 0:
            tenant.reservation_slot_minutes = None
        elif v < 5 or v > 120:
            raise HTTPException(
                status_code=400,
                detail="reservation_slot_minutes must be between 5 and 120, or 0 to use default (15)",
            )
        else:
            tenant.reservation_slot_minutes = int(v)
    if tenant_update.reservation_max_guests_per_slot is not None:
        v = tenant_update.reservation_max_guests_per_slot
        if v is None or v <= 0:
            tenant.reservation_max_guests_per_slot = None
        elif v > 500:
            raise HTTPException(
                status_code=400,
                detail="reservation_max_guests_per_slot must be between 1 and 500, or 0 to clear",
            )
        else:
            tenant.reservation_max_guests_per_slot = int(v)
    if tenant_update.reservation_walk_in_tables_reserved is not None:
        w = tenant_update.reservation_walk_in_tables_reserved
        tenant.reservation_walk_in_tables_reserved = max(0, int(w))
    if tenant_update.reservation_dress_code is not None:
        tenant.reservation_dress_code = (
            tenant_update.reservation_dress_code.strip()
            if isinstance(tenant_update.reservation_dress_code, str)
            and tenant_update.reservation_dress_code.strip()
            else None
        )
    if tenant_update.reservation_reminder_24h_enabled is not None:
        tenant.reservation_reminder_24h_enabled = tenant_update.reservation_reminder_24h_enabled
    if tenant_update.reservation_reminder_2h_enabled is not None:
        tenant.reservation_reminder_2h_enabled = tenant_update.reservation_reminder_2h_enabled
    if tenant_update.reservation_agent_enabled is not None:
        tenant.reservation_agent_enabled = bool(tenant_update.reservation_agent_enabled)
    if tenant_update.reservation_agent_chat_enabled is not None:
        tenant.reservation_agent_chat_enabled = bool(
            tenant_update.reservation_agent_chat_enabled
        )
    if tenant_update.reservation_agent_voice_enabled is not None:
        tenant.reservation_agent_voice_enabled = bool(
            tenant_update.reservation_agent_voice_enabled
        )
    if tenant_update.post_visit_thank_you_email_enabled is not None:
        tenant.post_visit_thank_you_email_enabled = bool(
            tenant_update.post_visit_thank_you_email_enabled
        )
    if tenant_update.daily_owner_digest_enabled is not None:
        tenant.daily_owner_digest_enabled = bool(tenant_update.daily_owner_digest_enabled)
    if tenant_update.daily_owner_digest_send_time is not None:
        from .owner_digest import normalize_send_time

        tenant.daily_owner_digest_send_time = normalize_send_time(
            tenant_update.daily_owner_digest_send_time
        )
    if tenant_update.daily_owner_digest_include_unpaid is not None:
        tenant.daily_owner_digest_include_unpaid = bool(
            tenant_update.daily_owner_digest_include_unpaid
        )
    if tenant_update.daily_owner_digest_include_low_stock is not None:
        tenant.daily_owner_digest_include_low_stock = bool(
            tenant_update.daily_owner_digest_include_low_stock
        )
    if tenant_update.daily_owner_digest_extra_emails is not None:
        raw_extra = tenant_update.daily_owner_digest_extra_emails
        if isinstance(raw_extra, str):
            stripped = raw_extra.replace("\x00", "").strip()
            tenant.daily_owner_digest_extra_emails = stripped[:2000] if stripped else None
        else:
            tenant.daily_owner_digest_extra_emails = None
    if tenant_update.guest_birthday_capture_enabled is not None:
        tenant.guest_birthday_capture_enabled = bool(
            tenant_update.guest_birthday_capture_enabled
        )
    if tenant_update.guest_birthday_marketing_enabled is not None:
        tenant.guest_birthday_marketing_enabled = bool(
            tenant_update.guest_birthday_marketing_enabled
        )
    if tenant_update.guest_birthday_consent_text is not None:
        raw_consent = tenant_update.guest_birthday_consent_text
        if isinstance(raw_consent, str):
            stripped = raw_consent.strip()
            tenant.guest_birthday_consent_text = stripped or None
        else:
            tenant.guest_birthday_consent_text = None

    if tenant_update.sms_marketing_enabled is not None:
        tenant.sms_marketing_enabled = bool(tenant_update.sms_marketing_enabled)
    if tenant_update.sms_win_back_enabled is not None:
        tenant.sms_win_back_enabled = bool(tenant_update.sms_win_back_enabled)
        if tenant.sms_win_back_enabled:
            tenant.sms_marketing_enabled = True
    if tenant_update.sms_win_back_days is not None:
        tenant.sms_win_back_days = sms_marketing_svc.clamp_win_back_days(
            tenant_update.sms_win_back_days
        )
    if tenant_update.sms_consent_text is not None:
        raw_sms_consent = tenant_update.sms_consent_text
        if isinstance(raw_sms_consent, str):
            stripped_sms = raw_sms_consent.replace("\x00", "").strip()
            tenant.sms_consent_text = stripped_sms[:2000] if stripped_sms else None
        else:
            tenant.sms_consent_text = None
    if tenant_update.sms_twilio_from is not None:
        raw_from = tenant_update.sms_twilio_from
        if isinstance(raw_from, str) and raw_from.strip():
            tenant.sms_twilio_from = raw_from.strip()[:32]
        else:
            tenant.sms_twilio_from = None

    if tenant_update.careers_enabled is not None:
        tenant.careers_enabled = bool(tenant_update.careers_enabled)
    if tenant_update.careers_why_text is not None:
        raw_why = tenant_update.careers_why_text
        if isinstance(raw_why, str):
            s = raw_why.replace("\x00", "").strip()
            tenant.careers_why_text = s[:8000] if s else None
        else:
            tenant.careers_why_text = None
    if tenant_update.careers_retention_days is not None:
        try:
            days = int(tenant_update.careers_retention_days)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="careers_retention_days must be an integer")
        if days < 30 or days > 730:
            raise HTTPException(
                status_code=400,
                detail="careers_retention_days must be between 30 and 730",
            )
        tenant.careers_retention_days = days

    # Satisfecho Delivery fee + coverage
    if tenant_update.delivery_fee_cents is not None:
        fee = int(tenant_update.delivery_fee_cents)
        if fee < 0:
            raise HTTPException(status_code=400, detail="delivery_fee_cents must be non-negative")
        tenant.delivery_fee_cents = fee
    if tenant_update.delivery_auto_assign_enabled is not None:
        tenant.delivery_auto_assign_enabled = bool(
            tenant_update.delivery_auto_assign_enabled
        )
    if tenant_update.delivery_radius_meters is not None:
        r = int(tenant_update.delivery_radius_meters)
        if r < 0:
            raise HTTPException(
                status_code=400, detail="delivery_radius_meters must be non-negative"
            )
        # 0 clears radius restriction
        tenant.delivery_radius_meters = r if r > 0 else None
    if tenant_update.delivery_postal_codes is not None:
        from app.delivery_order_service import (
            parse_delivery_postal_codes,
            serialize_delivery_postal_codes,
        )

        raw = tenant_update.delivery_postal_codes
        if isinstance(raw, str) and raw.strip() == "":
            tenant.delivery_postal_codes = None
        else:
            # Accept JSON array string or newline/comma-separated list for convenience
            codes: list[str] = []
            if isinstance(raw, str):
                stripped = raw.strip()
                if stripped.startswith("["):
                    codes = parse_delivery_postal_codes(stripped)
                else:
                    parts = re.split(r"[\n,;]+", stripped)
                    codes = [p for p in parts if p.strip()]
            tenant.delivery_postal_codes = serialize_delivery_postal_codes(codes)

    if tenant_update.tip_preset_percents is not None:
        tenant.tip_preset_percents = _tip_presets_from_request(
            tenant_update.tip_preset_percents
        )
    if tenant_update.tip_tax_rate_percent is not None:
        tenant.tip_tax_rate_percent = max(
            0, min(100, int(tenant_update.tip_tax_rate_percent))
        )
    if tenant_update.tip_entry_mode is not None:
        m = (tenant_update.tip_entry_mode or "preset").strip().lower()
        if m not in ("preset", "overpayment"):
            raise HTTPException(
                status_code=400,
                detail="tip_entry_mode must be preset or overpayment",
            )
        tenant.tip_entry_mode = m

    if tenant_update.price_display_mode is not None:
        from .price_display import (
            PRICE_DISPLAY_EXCLUSIVE,
            PRICE_DISPLAY_INCLUSIVE,
            normalize_price_display_mode,
        )

        raw_mode = (tenant_update.price_display_mode or "").strip().lower()
        if raw_mode not in (PRICE_DISPLAY_INCLUSIVE, PRICE_DISPLAY_EXCLUSIVE):
            raise HTTPException(
                status_code=400,
                detail="price_display_mode must be inclusive or exclusive",
            )
        tenant.price_display_mode = normalize_price_display_mode(raw_mode)

    if tenant_update.staff_home_mode is not None:
        from .staff_home import (
            VALID_STAFF_HOME_MODES,
            normalize_staff_home_mode,
        )

        raw_home = (tenant_update.staff_home_mode or "").strip().lower()
        if raw_home not in VALID_STAFF_HOME_MODES:
            raise HTTPException(
                status_code=400,
                detail="staff_home_mode must be dashboard, tables_canvas, or waiter_floor",
            )
        tenant.staff_home_mode = normalize_staff_home_mode(raw_home)

    if tenant_update.public_layout_template is not None:
        from .public_layout import (
            VALID_PUBLIC_LAYOUT_TEMPLATES,
            normalize_public_layout_template,
        )

        raw_layout = (tenant_update.public_layout_template or "").strip().lower()
        if raw_layout not in VALID_PUBLIC_LAYOUT_TEMPLATES:
            raise HTTPException(
                status_code=400,
                detail="public_layout_template must be menu_first or storefront",
            )
        tenant.public_layout_template = normalize_public_layout_template(raw_layout)

    if tenant_update.storefront_nav_about is not None:
        tenant.storefront_nav_about = bool(tenant_update.storefront_nav_about)
    if tenant_update.storefront_nav_book is not None:
        tenant.storefront_nav_book = bool(tenant_update.storefront_nav_book)
    if tenant_update.storefront_nav_waitlist is not None:
        tenant.storefront_nav_waitlist = bool(tenant_update.storefront_nav_waitlist)

    if tenant_update.waiter_floor_recent_orders_limit is not None:
        from .waiter_floor_settings import clamp_waiter_floor_recent_orders_limit

        tenant.waiter_floor_recent_orders_limit = clamp_waiter_floor_recent_orders_limit(
            tenant_update.waiter_floor_recent_orders_limit
        )

    if tenant_update.billing_customer_import_match is not None:
        from .billing_customers_csv_import import (
            VALID_MATCH_MODES,
            normalize_match_mode,
        )

        raw_match = (tenant_update.billing_customer_import_match or "").strip().lower()
        if raw_match not in VALID_MATCH_MODES:
            raise HTTPException(
                status_code=400,
                detail="billing_customer_import_match must be email_then_tax_id or tax_id_then_email",
            )
        tenant.billing_customer_import_match = normalize_match_mode(raw_match)

    # Kitchen/Bar display timer thresholds (minutes)
    if tenant_update.kitchen_display_timer_yellow_minutes is not None:
        tenant.kitchen_display_timer_yellow_minutes = max(0, tenant_update.kitchen_display_timer_yellow_minutes)
    if tenant_update.kitchen_display_timer_orange_minutes is not None:
        tenant.kitchen_display_timer_orange_minutes = max(0, tenant_update.kitchen_display_timer_orange_minutes)
    if tenant_update.kitchen_display_timer_red_minutes is not None:
        tenant.kitchen_display_timer_red_minutes = max(0, tenant_update.kitchen_display_timer_red_minutes)

    if tenant_update.ui_modules is not None:
        if not isinstance(tenant_update.ui_modules, dict):
            raise HTTPException(status_code=400, detail="ui_modules must be an object")
        tenant.ui_modules = merge_tenant_ui_modules_patch(
            tenant.ui_modules, tenant_update.ui_modules
        )

    # Venue GPS (clock QR location verify, public order location checks, etc.)
    if tenant_update.latitude is not None:
        lat = float(tenant_update.latitude)
        if not math.isfinite(lat) or lat < -90.0 or lat > 90.0:
            raise HTTPException(
                status_code=400,
                detail="latitude must be a finite number between -90 and 90",
            )
        tenant.latitude = lat
    if tenant_update.longitude is not None:
        lon = float(tenant_update.longitude)
        if not math.isfinite(lon) or lon < -180.0 or lon > 180.0:
            raise HTTPException(
                status_code=400,
                detail="longitude must be a finite number between -180 and 180",
            )
        tenant.longitude = lon
    if tenant_update.location_radius_meters is not None:
        r = tenant_update.location_radius_meters
        if r < 0:
            raise HTTPException(
                status_code=400,
                detail="location_radius_meters must be non-negative",
            )
        tenant.location_radius_meters = int(r)
    if tenant_update.location_check_enabled is not None:
        tenant.location_check_enabled = tenant_update.location_check_enabled

    if tenant_update.clock_qr_location_verify is not None:
        tenant.clock_qr_location_verify = tenant_update.clock_qr_location_verify

    from .tenant_public_slug import ensure_tenant_public_slug

    ensure_tenant_public_slug(session, tenant)

    cash_after = tenant_activity_svc.snapshot_cash_settings(tenant)
    cash_changed = tenant_activity_svc.diff_cash_settings(cash_before, cash_after)
    if cash_changed and current_user.tenant_id is not None:
        keys = ", ".join(sorted(cash_changed.keys()))
        tenant_activity_svc.record_activity(
            session,
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action=tenant_activity_svc.ACTION_CASH_SETTINGS_CHANGE,
            summary=f"Cash/security settings changed: {keys}",
            payload={"changes": cash_changed},
        )

    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    # Get logo file size if exists
    logo_size = None
    if tenant.logo_filename:
        logo_path = (
            UPLOADS_DIR / str(current_user.tenant_id) / "logo" / tenant.logo_filename
        )
        logo_size = get_file_size(logo_path)

    # Convert tenant to dict and add file size (ensure id for client logo URL)
    # Exclude relationship to avoid serialization issues (users list)
    tenant_dict = tenant.model_dump(exclude={"users"})
    tenant_dict["id"] = tenant.id
    tenant_dict["logo_size_bytes"] = logo_size
    tenant_dict["logo_size_formatted"] = format_file_size(logo_size)

    _mask_tenant_secret_fields(tenant_dict)

    apply_tenant_currency_api_dict(tenant_dict)
    tenant_dict["ui_modules"] = resolve_tenant_ui_modules(tenant.ui_modules)
    from .staff_home import tenant_staff_home_mode
    from .waiter_floor_settings import tenant_waiter_floor_recent_orders_limit

    tenant_dict["staff_home_mode"] = tenant_staff_home_mode(tenant)
    tenant_dict["waiter_floor_recent_orders_limit"] = tenant_waiter_floor_recent_orders_limit(
        tenant
    )
    from .public_layout import apply_public_layout_api_dict

    apply_public_layout_api_dict(tenant_dict, tenant)

    tenant_dict.pop("clock_qr_token_hash", None)
    tenant_dict.pop("clock_qr_token_encrypted", None)
    tenant_dict["clock_qr_active"] = bool(tenant.clock_qr_token_hash)
    tenant_dict["clock_qr_downloadable"] = bool(
        tenant.clock_qr_token_hash and (tenant.clock_qr_token_encrypted or "").strip()
    )

    _attach_platform_readiness_to_tenant_dict(tenant_dict, tenant)

    from .tenant_custom_domain import (
        WELL_KNOWN_PATH,
        custom_domain_status,
        custom_domain_txt_name,
    )

    domain = (tenant.custom_domain or "").strip()
    challenge = (getattr(tenant, "custom_domain_challenge", None) or "").strip() or None
    tenant_dict["custom_domain_status"] = custom_domain_status(tenant)
    tenant_dict["custom_domain_challenge"] = challenge
    tenant_dict["custom_domain_txt_name"] = (
        custom_domain_txt_name(domain) if domain else None
    )
    tenant_dict["custom_domain_http_path"] = WELL_KNOWN_PATH if domain else None
    verified_at = getattr(tenant, "custom_domain_verified_at", None)
    tenant_dict["custom_domain_verified_at"] = (
        verified_at.isoformat() if verified_at is not None else None
    )

    return tenant_dict


@router.post("/tenant/settings/custom-domain/verify")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def verify_tenant_custom_domain(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """
    Check DNS TXT or HTTP well-known ownership proof for the pending custom_domain (#574).

    On success sets custom_domain_verified_at so resolve-host can route Host traffic.
    """
    from .tenant_custom_domain import (
        WELL_KNOWN_PATH,
        custom_domain_status,
        custom_domain_txt_name,
        verify_custom_domain_ownership,
    )

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not (tenant.custom_domain or "").strip():
        raise HTTPException(status_code=400, detail="No custom_domain set to verify")

    ok, method = verify_custom_domain_ownership(tenant)
    if not ok:
        raise HTTPException(
            status_code=400,
            detail=(
                "Ownership not verified. Add the DNS TXT record or serve the HTTP "
                "challenge file, then try again."
            ),
        )
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    domain = (tenant.custom_domain or "").strip()
    return {
        "ok": True,
        "method": method,
        "custom_domain": domain,
        "custom_domain_status": custom_domain_status(tenant),
        "custom_domain_verified_at": (
            tenant.custom_domain_verified_at.isoformat()
            if tenant.custom_domain_verified_at
            else None
        ),
        "custom_domain_txt_name": custom_domain_txt_name(domain) if domain else None,
        "custom_domain_http_path": WELL_KNOWN_PATH if domain else None,
    }


class TenantSmtpTestEmailBody(_BaseModel):
    """Optional override recipient for Settings → Email test send."""

    to_email: str | None = None


class TenantReservationConfirmationTestEmailBody(_BaseModel):
    """Optional recipient and unsaved subject/body draft for confirmation preview send."""

    to_email: str | None = None
    subject: str | None = None
    body: str | None = None


@router.post("/tenant/settings/test-email")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
async def tenant_settings_test_email(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
    body: TenantSmtpTestEmailBody = Body(default_factory=TenantSmtpTestEmailBody),
) -> dict:
    """Send one short SMTP test message to the current user (or optional to_email)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not email_svc.smtp_credentials_configured(tenant):
        raise HTTPException(
            status_code=400,
            detail="SMTP is not configured. Set credentials under Settings → Email, or configure server SMTP.",
        )
    to_raw = (body.to_email or current_user.email or "").strip()
    to_email = normalize_email_address(to_raw) if to_raw else None
    if not to_email:
        raise HTTPException(status_code=400, detail="Valid to_email required")
    from html import escape as _html_escape

    business = (tenant.name or "Satisfecho").strip() or "Satisfecho"
    subject = f"{business}: SMTP test"
    text = (
        f"This is a test email from {business} Settings → Email.\n"
        "If you received this, SMTP is working.\n"
    )
    html = (
        f"<p>This is a test email from <strong>{_html_escape(business)}</strong> "
        "Settings → Email.</p><p>If you received this, SMTP is working.</p>"
    )
    session.expunge(tenant)
    release_db_session(session)
    ok = await email_svc.send_email(
        to_email,
        subject,
        html,
        text_content=text,
        tenant=tenant,
    )
    if not ok:
        raise HTTPException(
            status_code=502,
            detail="Failed to send test email. Check SMTP host, port, TLS, and credentials.",
        )
    return {"ok": True, "to_email": to_email}


@router.post("/tenant/settings/test-reservation-confirmation-email")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
async def tenant_settings_test_reservation_confirmation_email(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
    body: TenantReservationConfirmationTestEmailBody = Body(
        default_factory=TenantReservationConfirmationTestEmailBody
    ),
) -> dict:
    """
    Send a sample reservation confirmation to check layout and {{placeholder}} replacement.

    Uses sample guest data. Optional subject/body apply the unsaved form draft (not persisted).
    """
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not email_svc.smtp_credentials_configured(tenant):
        raise HTTPException(
            status_code=400,
            detail="SMTP is not configured. Set credentials under Settings → Email, or configure server SMTP.",
        )
    to_raw = (body.to_email or current_user.email or "").strip()
    to_email = normalize_email_address(to_raw) if to_raw else None
    if not to_email:
        raise HTTPException(status_code=400, detail="Valid to_email required")
    draft_subject = body.subject
    draft_body = body.body
    session.expunge(tenant)
    release_db_session(session)
    ok = await email_svc.send_reservation_confirmation_preview(
        to_email,
        tenant,
        draft_subject=draft_subject,
        draft_body=draft_body,
        smtp_tenant=tenant,
    )
    if not ok:
        raise HTTPException(
            status_code=502,
            detail="Failed to send confirmation preview. Check SMTP host, port, TLS, and credentials.",
        )
    return {"ok": True, "to_email": to_email}


@router.post("/tenant/settings/clock-qr/regenerate")
def regenerate_tenant_clock_qr(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Generate a new venue clock QR token (plain token returned once)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    token = generate_clock_qr_token()
    tenant.clock_qr_token_hash = hash_clock_qr_token(token)
    tenant.clock_qr_token_encrypted = encrypt_clock_qr_token_for_storage(token)
    session.add(tenant)
    session.commit()
    return {"token": token, "clock_qr_active": True, "clock_qr_downloadable": True}


@router.get("/tenant/settings/clock-qr/token")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def get_tenant_clock_qr_token(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Return the venue clock QR plain token for printing (decrypted server-side; requires settings update)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not tenant.clock_qr_token_hash:
        raise HTTPException(status_code=404, detail="clock_qr_not_active")
    plain = decrypt_clock_qr_token_from_storage(tenant.clock_qr_token_encrypted)
    if not plain or not clock_qr_tokens_equal(tenant.clock_qr_token_hash, plain):
        raise HTTPException(
            status_code=409,
            detail="clock_qr_regenerate_required",
        )
    return {"token": plain, "clock_qr_active": True, "clock_qr_downloadable": True}


@router.delete("/tenant/settings/clock-qr")
def disable_tenant_clock_qr(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Disable venue QR requirement for clock actions."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tenant.clock_qr_token_hash = None
    tenant.clock_qr_token_encrypted = None
    session.add(tenant)
    session.commit()
    return {"status": "ok", "clock_qr_active": False, "clock_qr_downloadable": False}


def _validate_weekly_opening_hours_json(raw: str | None, *, required: bool) -> str | None:
    if raw is None or not str(raw).strip():
        if required:
            raise HTTPException(status_code=400, detail="opening_hours JSON is required")
        return None
    s = str(raw).strip()
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="opening_hours must be valid JSON") from None
    if not isinstance(obj, dict):
        raise HTTPException(status_code=400, detail="opening_hours must be a JSON object")
    return s


@router.get("/tenant/opening-hours/schedule")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_opening_hours_schedule(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """List baseline schedules and date overrides for the tenant (planned opening hours)."""
    tid = current_user.tenant_id
    baselines = session.exec(
        select(models.OpeningHoursBaselineSchedule)
        .where(models.OpeningHoursBaselineSchedule.tenant_id == tid)
        .order_by(models.OpeningHoursBaselineSchedule.effective_from.asc())
    ).all()
    overrides = session.exec(
        select(models.OpeningHoursDateOverride)
        .where(models.OpeningHoursDateOverride.tenant_id == tid)
        .order_by(models.OpeningHoursDateOverride.date_from.asc(), models.OpeningHoursDateOverride.id.asc())
    ).all()
    return {
        "baselines": [
            {
                "id": b.id,
                "effective_from": b.effective_from.isoformat(),
                "opening_hours": b.opening_hours,
                "note": b.note,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in baselines
            if b.id is not None
        ],
        "overrides": [
            {
                "id": o.id,
                "date_from": o.date_from.isoformat(),
                "date_to": o.date_to.isoformat(),
                "closed": o.closed,
                "opening_hours": o.opening_hours,
                "note": o.note,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in overrides
            if o.id is not None
        ],
    }


@router.post("/tenant/opening-hours/baselines")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_opening_hours_baseline(
    request: Request,
    response: Response,
    body: models.OpeningHoursBaselineCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Schedule a weekly opening-hours pattern from effective_from onward."""
    oh = _validate_weekly_opening_hours_json(body.opening_hours, required=True)
    row = models.OpeningHoursBaselineSchedule(
        tenant_id=current_user.tenant_id,
        effective_from=body.effective_from,
        opening_hours=oh or "",
        note=(body.note or "").strip() or None,
    )
    session.add(row)
    try:
        session.commit()
        session.refresh(row)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="A baseline for this effective_from date already exists.",
        ) from None
    return {"id": row.id}


@router.delete("/tenant/opening-hours/baselines/{baseline_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_opening_hours_baseline(
    baseline_id: int,
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Remove a planned baseline schedule row."""
    row = session.exec(
        select(models.OpeningHoursBaselineSchedule).where(
            models.OpeningHoursBaselineSchedule.id == baseline_id,
            models.OpeningHoursBaselineSchedule.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Baseline not found")
    session.delete(row)
    session.commit()
    return {"status": "ok"}


@router.post("/tenant/opening-hours/overrides")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_opening_hours_override(
    request: Request,
    response: Response,
    body: models.OpeningHoursOverrideCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Date-range override (closed or alternate weekly-style hours)."""
    if body.date_to < body.date_from:
        raise HTTPException(status_code=400, detail="date_to must be on or after date_from")
    oh: str | None = None
    if body.closed:
        if body.opening_hours is not None and str(body.opening_hours).strip():
            raise HTTPException(status_code=400, detail="closed overrides must not include opening_hours")
    else:
        oh = _validate_weekly_opening_hours_json(body.opening_hours, required=True)
    row = models.OpeningHoursDateOverride(
        tenant_id=current_user.tenant_id,
        date_from=body.date_from,
        date_to=body.date_to,
        closed=bool(body.closed),
        opening_hours=None if body.closed else oh,
        note=(body.note or "").strip() or None,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"id": row.id}


@router.delete("/tenant/opening-hours/overrides/{override_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_opening_hours_override(
    override_id: int,
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Remove a date-range override."""
    row = session.exec(
        select(models.OpeningHoursDateOverride).where(
            models.OpeningHoursDateOverride.id == override_id,
            models.OpeningHoursDateOverride.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Override not found")
    session.delete(row)
    session.commit()
    return {"status": "ok"}


@router.get("/tenant/opening-hours/effective-preview")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def preview_opening_hours_effective(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
    on_date: str = Query(..., description="Calendar date YYYY-MM-DD"),
) -> dict:
    """Weekly JSON effective for tenant settings preview on a calendar date."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    try:
        d = _parse_reservation_date(on_date.strip())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    preview = effective_weekly_json_preview(session, tenant, d)
    return {"date": d.isoformat(), "opening_hours": preview}


# Kitchen/Bar display timer settings (read/update by anyone with order access)
@router.get("/tenant/kitchen-display-settings")
def get_kitchen_display_settings(
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get kitchen/bar display timer thresholds and SLA expected-prep config (#450)."""
    from .kitchen_sla import settings_dict_from_tenant

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return settings_dict_from_tenant(tenant)


@router.put("/tenant/kitchen-display-settings")
def update_kitchen_display_settings(
    body: dict,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Update kitchen/bar display timer thresholds and SLA expected-prep config (#450)."""
    from .kitchen_sla import apply_settings_body, settings_dict_from_tenant

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    apply_settings_body(tenant, body if isinstance(body, dict) else {})
    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    return settings_dict_from_tenant(tenant)


# Kitchen / bar prep stations (KDS filtering, product mapping)
@router.get("/tenant/kitchen-stations")
def list_kitchen_stations(
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    rows = session.exec(
        select(models.KitchenStation)
        .where(models.KitchenStation.tenant_id == current_user.tenant_id)
        .order_by(models.KitchenStation.sort_order, models.KitchenStation.id)
    ).all()
    return [
        {
            "id": r.id,
            "tenant_id": r.tenant_id,
            "name": r.name,
            "sort_order": r.sort_order,
            "display_route": r.display_route,
        }
        for r in rows
    ]


@router.get("/tenant/kitchen-station-defaults")
def get_kitchen_station_defaults(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
) -> dict:
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return {
        "default_kitchen_station_id": tenant.default_kitchen_station_id,
        "default_bar_station_id": tenant.default_bar_station_id,
    }


@router.put("/tenant/kitchen-station-defaults")
def update_kitchen_station_defaults(
    body: models.KitchenStationDefaultsUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    data = body.model_dump(exclude_unset=True)
    if "default_kitchen_station_id" in data:
        val = data["default_kitchen_station_id"]
        if val:
            try:
                validate_kitchen_station_belongs(session, int(val), current_user.tenant_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid default kitchen station")
        tenant.default_kitchen_station_id = val
    if "default_bar_station_id" in data:
        val = data["default_bar_station_id"]
        if val:
            try:
                validate_kitchen_station_belongs(session, int(val), current_user.tenant_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid default bar station")
        tenant.default_bar_station_id = val
    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    return {
        "default_kitchen_station_id": tenant.default_kitchen_station_id,
        "default_bar_station_id": tenant.default_bar_station_id,
    }


@router.post("/tenant/kitchen-stations")
def create_kitchen_station(
    body: models.KitchenStationCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    try:
        route = normalize_display_route(body.display_route)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    row = models.KitchenStation(
        tenant_id=current_user.tenant_id,
        name=body.name.strip() or "Station",
        sort_order=int(body.sort_order),
        display_route=route,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "name": row.name,
        "sort_order": row.sort_order,
        "display_route": row.display_route,
    }


@router.put("/tenant/kitchen-stations/{station_id}")
def update_kitchen_station(
    station_id: int,
    body: models.KitchenStationUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    row = session.exec(
        select(models.KitchenStation).where(
            models.KitchenStation.id == station_id,
            models.KitchenStation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Station not found")
    if body.name is not None:
        row.name = body.name.strip() or row.name
    if body.sort_order is not None:
        row.sort_order = int(body.sort_order)
    if body.display_route is not None:
        try:
            row.display_route = normalize_display_route(body.display_route)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    session.add(row)
    session.commit()
    session.refresh(row)
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "name": row.name,
        "sort_order": row.sort_order,
        "display_route": row.display_route,
    }


@router.delete("/tenant/kitchen-stations/{station_id}")
def delete_kitchen_station(
    station_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    row = session.exec(
        select(models.KitchenStation).where(
            models.KitchenStation.id == station_id,
            models.KitchenStation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Station not found")
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if tenant:
        if tenant.default_kitchen_station_id == station_id:
            tenant.default_kitchen_station_id = None
            session.add(tenant)
        if tenant.default_bar_station_id == station_id:
            tenant.default_bar_station_id = None
            session.add(tenant)
    for p in session.exec(
        select(models.Product).where(
            models.Product.tenant_id == current_user.tenant_id,
            models.Product.kitchen_station_id == station_id,
        )
    ).all():
        p.kitchen_station_id = None
        session.add(p)
    session.delete(row)
    session.commit()
    return {"status": "deleted", "id": station_id}


@router.post("/tenant/logo")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_upload_per_hour', 10)}/hour",
    key_func=_rate_limit_key_user,
)
async def upload_tenant_logo(
    request: Request,
    response: Response,
    file: Annotated[UploadFile, File()],
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Upload a logo for the tenant/business."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Validate content type (logo allows SVG in addition to raster images)
    # Some clients do not send Content-Type for multipart file; infer from filename
    allowed_logo_types = ALLOWED_IMAGE_TYPES | {"image/svg+xml"}
    content_type = file.content_type or _infer_content_type_from_filename(file.filename)
    if content_type not in allowed_logo_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(sorted(allowed_logo_types))}",
        )

    # Read file and check size
    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {MAX_IMAGE_SIZE // (1024 * 1024)}MB",
        )

    is_svg = content_type == "image/svg+xml"
    if is_svg:
        # Sanitize SVG (no PIL re-encode); reject script-bearing / unsafe markup (#419)
        try:
            contents = sanitize_svg(contents)
        except SvgSanitizeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        contents = optimize_image(contents, content_type)

    # Create tenant logo directory
    tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "logo"
    tenant_dir.mkdir(parents=True, exist_ok=True)

    # Delete old logo if exists
    if tenant.logo_filename:
        old_path = tenant_dir / tenant.logo_filename
        if old_path.exists():
            old_path.unlink()

    # Generate unique filename
    ext = Path(file.filename or ("logo.svg" if is_svg else "logo.jpg")).suffix.lower()
    if is_svg:
        if ext != ".svg":
            ext = ".svg"
    elif ext not in [".jpg", ".jpeg", ".png", ".webp", ".avif"]:
        ext = ".jpg"
    new_filename = f"{uuid4()}{ext}"

    # Save file
    file_path = tenant_dir / new_filename
    file_path.write_bytes(contents)

    # Update tenant
    tenant.logo_filename = new_filename
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    # Get file size for response (ensure id for client logo URL)
    # Exclude relationship to avoid serialization issues (users list)
    logo_size = get_file_size(file_path)
    tenant_dict = tenant.model_dump(exclude={"users"})
    tenant_dict["id"] = tenant.id
    tenant_dict["logo_size_bytes"] = logo_size
    tenant_dict["logo_size_formatted"] = format_file_size(logo_size)

    # Don't expose full secret key - only show last 4 characters for verification
    _mask_tenant_secret_fields(tenant_dict)

    return tenant_dict


@router.delete("/tenant/logo")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_tenant_logo(
    request: Request,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Remove the tenant logo image."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    if tenant.logo_filename:
        tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "logo"
        path = tenant_dir / tenant.logo_filename
        if path.exists():
            path.unlink()
        tenant.logo_filename = None
        session.add(tenant)
        session.commit()
        session.refresh(tenant)

    tenant_dict = tenant.model_dump(mode="json", exclude={"users"})
    tenant_dict["id"] = tenant.id
    tenant_dict["logo_size_bytes"] = None
    tenant_dict["logo_size_formatted"] = format_file_size(None)

    _mask_tenant_secret_fields(tenant_dict)
    return JSONResponse(content=tenant_dict)


@router.post("/tenant/header-background")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_upload_per_hour', 10)}/hour",
    key_func=_rate_limit_key_user,
)
async def upload_tenant_header_background(
    request: Request,
    file: Annotated[UploadFile, File()],
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Upload a header background image for public-facing pages (book, menu, reservation view)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    content_type = file.content_type or _infer_content_type_from_filename(file.filename)
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(sorted(ALLOWED_IMAGE_TYPES))}",
        )

    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {MAX_IMAGE_SIZE // (1024 * 1024)}MB",
        )

    contents = optimize_image(contents, content_type)

    tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "header"
    tenant_dir.mkdir(parents=True, exist_ok=True)

    if tenant.header_background_filename:
        old_path = tenant_dir / tenant.header_background_filename
        if old_path.exists():
            old_path.unlink()

    ext = Path(file.filename or "header.jpg").suffix.lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".avif"]:
        ext = ".jpg"
    new_filename = f"{uuid4()}{ext}"

    file_path = tenant_dir / new_filename
    file_path.write_bytes(contents)

    tenant.header_background_filename = new_filename
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    tenant_dict = tenant.model_dump(mode="json", exclude={"users"})
    tenant_dict["id"] = tenant.id
    _mask_tenant_secret_fields(tenant_dict)
    return JSONResponse(content=tenant_dict)


@router.delete("/tenant/header-background")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_tenant_header_background(
    request: Request,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Remove the tenant header background image."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    if tenant.header_background_filename:
        tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "header"
        path = tenant_dir / tenant.header_background_filename
        if path.exists():
            path.unlink()
        tenant.header_background_filename = None
        session.add(tenant)
        session.commit()
        session.refresh(tenant)

    tenant_dict = tenant.model_dump(mode="json", exclude={"users"})
    tenant_dict["id"] = tenant.id
    _mask_tenant_secret_fields(tenant_dict)
    return JSONResponse(content=tenant_dict)

