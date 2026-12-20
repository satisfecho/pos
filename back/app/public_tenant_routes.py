"""Public tenants / resolve-host / public waiting-list (+ related public surfaces) (#635 / docs/0124 slice 12).

Paths and rate limits match the previous handlers in ``main.py``. Shared helpers live in
``public_tenant_helpers``; staff-menu / delivery-payment / reservation floor helpers stay in
``main`` (lazy-imported where needed).
"""

from __future__ import annotations

import csv
import logging
from datetime import datetime, timedelta, timezone
from io import StringIO
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from sqlmodel import Session, select

from . import models, security
from .api_errors import api_error_payload
from .contact_validation import normalize_email_address, normalize_phone_e164
from .db import get_session
from .language_service import get_requested_language as _get_requested_language
from .permissions import Permission, require_permission
from .public_tenant_helpers import (
    TenantSummary,
    _global_privacy_url,
    _global_terms_url,
    _tenant_to_summary,
    _waiting_list_create_fields,
    _waiting_list_entry_to_dict,
)
from .rate_limits import (
    _rate_limit_key,
    _rate_limit_key_user,
    limiter,
    public_menu_ip_limit,
)
from .settings import settings

logger = logging.getLogger(__name__)

router = APIRouter()


def _client_ip_from_request(request: Request) -> str | None:
    from app.main import _client_ip_from_request as _fn

    return _fn(request)


def _order_channel_value(order: models.Order) -> str:
    from app.main import _order_channel_value as _fn

    return _fn(order)


def _sign_public_delivery_order_token(order_id: int, tenant_id: int) -> str:
    from app.main import _sign_public_delivery_order_token as _fn

    return _fn(order_id, tenant_id)


def _verify_public_delivery_order_token(order_id: int, tenant_id: int, token: str) -> bool:
    from app.main import _verify_public_delivery_order_token as _fn

    return _fn(order_id, tenant_id, token)


def _tenant_stripe_crypto_configured(tenant: models.Tenant | None) -> bool:
    from app.main import _tenant_stripe_crypto_configured as _fn

    return _fn(tenant)


def _bookable_floors_for_public(session: Session, tenant_id: int):
    from app.main import _bookable_floors_for_public as _fn

    return _fn(session, tenant_id)


def _normalize_floor_seating_zone_value(raw: str | None) -> str:
    from app.main import _normalize_floor_seating_zone_value as _fn

    return _fn(raw)


def publish_reservation_update(tenant_id: int, reservation_data: dict) -> None:
    from app.main import publish_reservation_update as _fn

    return _fn(tenant_id, reservation_data)


@router.get("/public/tenants", response_model=list[TenantSummary])
@public_menu_ip_limit()
def list_public_tenants(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> list:
    """List all tenants (id, name, logo, description, phone, email). Public, no authentication."""
    tenants = session.exec(select(models.Tenant).order_by(models.Tenant.name)).all()
    return [_tenant_to_summary(t, session) for t in tenants]


@router.post("/public/register-visit")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute",
    key_func=_rate_limit_key,
)
def public_register_visit(
    request: Request,
    body: models.RegisterPageVisitBody,
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Anonymous /register page hit for conversion metrics (no PII)."""
    from .signup_attribution import attribution_dict_from_params, record_register_visit

    attrs = attribution_dict_from_params(
        referrer=body.referrer,
        referrer_host=body.referrer_host,
        utm_source=body.utm_source,
        utm_medium=body.utm_medium,
        utm_campaign=body.utm_campaign,
        landing_path=body.landing_path,
    )
    row = record_register_visit(session, attrs)
    return JSONResponse(
        content={
            "status": "ok",
            "id": row.id,
            "source_category": row.source_category,
        }
    )


@router.get("/public/legal-urls")
@public_menu_ip_limit()
def get_public_legal_urls(
    request: Request,
    response: Response,
) -> dict[str, str | None]:
    """Product-wide terms and privacy URLs from server config (for landing/auth when no tenant context)."""
    return {
        "terms_of_service_url": _global_terms_url(),
        "privacy_policy_url": _global_privacy_url(),
    }


@router.get("/public/resolve-host")
@public_menu_ip_limit()
def resolve_public_host(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
    host: str | None = None,
) -> dict:
    """
    Resolve HTTP Host (or ``?host=`` for tests) to a tenant custom domain (#570/#574).

    Returns tenant id, public_slug, custom_domain, and public_menu_path when matched.
    Platform hosts, unknown Hosts, soft-deleted tenants, and **unverified** claims return 404.
    """
    from .tenant_custom_domain import (
        is_platform_host,
        normalize_custom_domain,
        resolve_tenant_by_host,
        strip_host_port,
    )
    from .tenant_public_slug import ensure_tenant_public_slug

    raw_host = (host or "").strip()
    if not raw_host:
        # Prefer X-Forwarded-Host (first hop) when behind HAProxy/nginx
        xf = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
        raw_host = xf or (request.headers.get("host") or "")
    raw_host = strip_host_port(raw_host)

    if is_platform_host(raw_host):
        raise HTTPException(status_code=404, detail="not a custom domain host")

    tenant = resolve_tenant_by_host(session, raw_host)
    if not tenant:
        raise HTTPException(status_code=404, detail="no tenant for host")

    had_slug = (tenant.public_slug or "").strip()
    ensure_tenant_public_slug(session, tenant)
    if (tenant.public_slug or "").strip() != had_slug:
        session.commit()

    slug = (tenant.public_slug or "").strip() or str(tenant.id)
    domain = getattr(tenant, "custom_domain", None) or normalize_custom_domain(raw_host)
    from .public_layout import public_layout_api_fields, root_path_for_tenant

    payload = {
        "tenant_id": tenant.id,
        "name": tenant.name,
        "public_slug": tenant.public_slug,
        "custom_domain": domain,
        "public_menu_path": f"/public-menu/{slug}",
        "root_path": root_path_for_tenant(tenant),
    }
    payload.update(public_layout_api_fields(tenant))
    return payload


@router.get("/.well-known/satisfecho-domain-verification")
@public_menu_ip_limit()
def public_custom_domain_verification(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
    host: str | None = None,
) -> PlainTextResponse:
    """
    HTTP ownership challenge body for BYOD (#574).

    Looks up Host (or ``?host=``) among tenants with a pending/verified custom_domain
    and returns the challenge token as text/plain.
    """
    from .tenant_custom_domain import lookup_tenant_for_well_known, strip_host_port

    raw_host = (host or "").strip()
    if not raw_host:
        xf = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
        raw_host = xf or (request.headers.get("host") or "")
    raw_host = strip_host_port(raw_host)

    tenant = lookup_tenant_for_well_known(session, raw_host)
    if not tenant:
        raise HTTPException(status_code=404, detail="no challenge for host")
    token = (getattr(tenant, "custom_domain_challenge", None) or "").strip()
    if not token:
        raise HTTPException(status_code=404, detail="no challenge for host")
    return PlainTextResponse(token, media_type="text/plain; charset=utf-8")


@router.get("/public/tenants/{tenant_ref}")
@public_menu_ip_limit()
def get_public_tenant(
    request: Request,
    response: Response,
    tenant_ref: str,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> JSONResponse:
    """Get one tenant's public info for book page (name, logo, phone, email, whatsapp, opening_hours). Public, no authentication.

    ``tenant_ref`` may be the numeric id or ``public_slug`` (name-city).
    """
    from .tenant_public_slug import ensure_tenant_public_slug, resolve_tenant_by_ref

    tenant = resolve_tenant_by_ref(session, tenant_ref)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    had_slug = (tenant.public_slug or "").strip()
    ensure_tenant_public_slug(session, tenant)
    if (tenant.public_slug or "").strip() != had_slug:
        session.commit()
    summary = _tenant_to_summary(tenant, session)
    # Return explicit JSON so whatsapp is always present (same tenant as /tenant/settings)
    body = {
        "id": summary.id,
        "name": summary.name,
        "logo_filename": summary.logo_filename,
        "header_background_filename": summary.header_background_filename,
        "description": summary.description,
        "phone": summary.phone,
        "email": summary.email,
        "whatsapp": summary.whatsapp,
        "address": summary.address,
        "city": summary.city,
        "public_slug": summary.public_slug,
        "custom_domain": summary.custom_domain,
        "public_layout_template": summary.public_layout_template,
        "storefront_nav_about": summary.storefront_nav_about,
        "storefront_nav_book": summary.storefront_nav_book,
        "storefront_nav_waitlist": summary.storefront_nav_waitlist,
        "opening_hours": summary.opening_hours,
        "public_background_color": summary.public_background_color,
        "public_primary_color": summary.public_primary_color,
        "take_away_table_token": summary.take_away_table_token,
        "reservation_prepayment_cents": summary.reservation_prepayment_cents,
        "reservation_prepayment_text": summary.reservation_prepayment_text,
        "reservation_cancellation_policy": summary.reservation_cancellation_policy,
        "reservation_arrival_tolerance_minutes": summary.reservation_arrival_tolerance_minutes,
        "reservation_dress_code": summary.reservation_dress_code,
        "public_google_review_url": summary.public_google_review_url,
        "public_google_maps_url": summary.public_google_maps_url,
        "public_openstreetmap_url": summary.public_openstreetmap_url,
        "website": summary.website,
        "terms_of_service_url": summary.terms_of_service_url,
        "privacy_policy_url": summary.privacy_policy_url,
        "timezone": summary.timezone,
        "reservation_max_guests_per_slot": summary.reservation_max_guests_per_slot,
        "guest_birthday_capture_enabled": summary.guest_birthday_capture_enabled,
        "guest_birthday_marketing_enabled": summary.guest_birthday_marketing_enabled,
        "guest_birthday_consent_text": summary.guest_birthday_consent_text,
        "sms_marketing_enabled": summary.sms_marketing_enabled,
        "sms_consent_text": summary.sms_consent_text,
        "careers_enabled": summary.careers_enabled,
        "careers_why_text": summary.careers_why_text,
        "careers_retention_days": summary.careers_retention_days,
    }
    return JSONResponse(content=body)


@router.get(
    "/public/tenants/{tenant_ref}/menu",
    summary="Public tenant menu for marketing websites",
    tags=["Public"],
)
@public_menu_ip_limit()
def get_public_tenant_menu(
    request: Request,
    response: Response,
    tenant_ref: str,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """
    Read-only grouped menu for a tenant (no auth).

    Used by external marketing sites. Reuses product visibility rules from
    ``GET /menu/{table_token}`` (active catalog items, availability window).
    ``tenant_ref`` may be numeric id or ``public_slug``.
    """
    from .public_tenant_menu import build_public_tenant_menu
    from .tenant_public_slug import resolve_tenant_by_ref

    tenant = resolve_tenant_by_ref(session, tenant_ref)
    if tenant is None or tenant.id is None:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    body = build_public_tenant_menu(session, tenant.id, lang)
    if body is None:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    return body


@router.get(
    "/public/tenants/{tenant_id}/satisfecho-delivery-config",
    summary="Public Satisfecho Delivery fee and coverage config",
    tags=["Public"],
)
@public_menu_ip_limit()
def get_public_satisfecho_delivery_config(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
) -> dict:
    """Unauthenticated: fee + coverage hints for public checkout (no secrets)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    from app.delivery_order_service import (
        parse_delivery_postal_codes,
        tenant_delivery_fee_cents,
    )
    from app.price_display import tenant_price_display_mode

    postal = parse_delivery_postal_codes(getattr(tenant, "delivery_postal_codes", None))
    radius = getattr(tenant, "delivery_radius_meters", None)
    has_center = tenant.latitude is not None and tenant.longitude is not None
    radius_active = (
        radius is not None and int(radius) > 0 and has_center
    )
    return {
        "delivery_fee_cents": tenant_delivery_fee_cents(tenant),
        "delivery_radius_meters": int(radius) if radius_active else None,
        "postal_codes_required": bool(postal),
        "postal_codes": postal if postal else [],
        "restaurant_latitude": float(tenant.latitude) if radius_active else None,
        "restaurant_longitude": float(tenant.longitude) if radius_active else None,
        "currency_code": tenant.currency_code,
        "currency": tenant.currency,
        "price_display_mode": tenant_price_display_mode(tenant),
    }


@router.get(
    "/public/orders/{order_id}/delivery-status",
    summary="Public Satisfecho Delivery order track status",
    tags=["Public"],
)
@public_menu_ip_limit()
def get_public_delivery_order_status(
    request: Request,
    response: Response,
    order_id: int,
    public_order_token: str,
    session: Session = Depends(get_session),
) -> dict:
    """Token-gated coarse live status for customer track page (no maps)."""
    order = session.exec(
        select(models.Order).where(models.Order.id == order_id)
    ).first()
    if (
        not order
        or order.deleted_at is not None
        or _order_channel_value(order) != models.OrderChannel.satisfecho_delivery.value
        or order.table_id is not None
    ):
        raise HTTPException(status_code=404, detail="Order not found")
    if not _verify_public_delivery_order_token(
        order.id, order.tenant_id, (public_order_token or "").strip()
    ):
        raise HTTPException(status_code=404, detail="Order not found")

    items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    from app.delivery_order_service import (
        customer_delivery_track_status,
        order_delivery_fee_cents,
    )

    subtotal = sum((item.price_cents or 0) * item.quantity for item in items)
    fee = order_delivery_fee_cents(order)
    tenant = session.get(models.Tenant, order.tenant_id)
    return {
        "order_id": order.id,
        "tenant_id": order.tenant_id,
        "tenant_name": tenant.name if tenant else None,
        "status": customer_delivery_track_status(order, list(items)),
        "order_status": order.status.value if hasattr(order.status, "value") else str(order.status),
        "paid": order.paid_at is not None,
        "delivery_address": order.delivery_address,
        "subtotal_cents": subtotal,
        "delivery_fee_cents": fee,
        "total_cents": subtotal + fee,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_hint": order.paid_at.isoformat() if order.paid_at else (
            order.created_at.isoformat() if order.created_at else None
        ),
    }


@router.post(
    "/public/tenants/{tenant_id}/satisfecho-delivery",
    summary="Public Satisfecho Delivery checkout create",
    tags=["Public"],
)
@public_menu_ip_limit()
def create_public_satisfecho_delivery_order(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.PublicSatisfechoDeliveryOrderCreate,
    customer: Annotated[
        models.Customer | None, Depends(security.get_current_customer_optional)
    ] = None,
    session: Session = Depends(get_session),
) -> dict:
    """
    Public Satisfecho Delivery checkout (no table). Guests need no auth; when a
    verified end-user customer cookie is present, the new order gets customer_id (#585).
    Kitchen is notified only after successful payment (via public_order_token pay endpoints).
    """
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not body.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")
    address = (body.delivery_address or "").strip()
    if not address:
        raise HTTPException(status_code=400, detail="delivery_address is required")
    raw_phone = (body.customer_phone or "").strip()
    if not raw_phone:
        raise HTTPException(status_code=400, detail="customer_phone is required")
    try:
        phone = normalize_phone_e164(raw_phone, settings.default_phone_country)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid customer_phone")

    from app.delivery_order_service import (
        create_satisfecho_delivery_order,
        order_delivery_fee_cents,
        tenant_delivery_fee_cents,
        validate_delivery_coverage,
    )

    coverage_err = validate_delivery_coverage(
        tenant,
        postal_code=body.postal_code,
        delivery_latitude=body.delivery_latitude,
        delivery_longitude=body.delivery_longitude,
    )
    if coverage_err == "postal_code_required":
        raise HTTPException(status_code=400, detail="postal_code is required for delivery")
    if coverage_err == "outside_delivery_zone":
        raise HTTPException(
            status_code=400, detail="Address is outside the delivery zone"
        )
    if coverage_err == "delivery_location_required":
        raise HTTPException(
            status_code=400,
            detail="Delivery location is required to check delivery radius",
        )
    if coverage_err == "delivery_location_invalid":
        raise HTTPException(status_code=400, detail="Invalid delivery location")
    if coverage_err == "outside_delivery_radius":
        raise HTTPException(
            status_code=400, detail="Address is outside the delivery radius"
        )
    if coverage_err:
        raise HTTPException(status_code=400, detail=str(coverage_err))

    lines = [
        {"product_id": it.product_id, "quantity": it.quantity, "notes": it.notes}
        for it in body.items
    ]
    fee = tenant_delivery_fee_cents(tenant)
    from app.customer_order_link import verified_customer_id

    order, outcome = create_satisfecho_delivery_order(
        session,
        tenant_id=tenant_id,
        lines=lines,
        delivery_address=address,
        customer_phone=phone,
        customer_name=body.customer_name,
        notes=body.notes,
        courier_user_id=None,
        notify_kitchen=False,
        delivery_fee_cents=fee,
        delivery_latitude=body.delivery_latitude,
        delivery_longitude=body.delivery_longitude,
        customer_id=verified_customer_id(customer),
    )
    if not order:
        detail = outcome.get("detail", "create_failed")
        if detail == "delivery_address_required":
            raise HTTPException(status_code=400, detail="delivery_address is required")
        if detail == "no_lines":
            raise HTTPException(status_code=400, detail="Order must have at least one item")
        if str(detail).startswith("product_not_found"):
            raise HTTPException(
                status_code=400, detail=f"Product not found: {detail.split(':', 1)[-1]}"
            )
        raise HTTPException(status_code=400, detail=str(detail))

    items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    subtotal_cents = sum((item.price_cents or 0) * item.quantity for item in items)
    delivery_fee = order_delivery_fee_cents(order)
    total_cents = subtotal_cents + delivery_fee
    revolut_configured = bool(
        (tenant.revolut_merchant_secret and tenant.revolut_merchant_secret.strip())
        or (settings.revolut_merchant_secret and settings.revolut_merchant_secret.strip())
    )
    stripe_key = tenant.stripe_publishable_key or settings.stripe_publishable_key or None

    return {
        "id": order.id,
        "status": order.status.value,
        "order_channel": _order_channel_value(order),
        "delivery_address": order.delivery_address,
        "customer_phone": order.customer_phone,
        "customer_name": order.customer_name,
        "notes": order.notes,
        "table_id": order.table_id,
        "subtotal_cents": subtotal_cents,
        "delivery_fee_cents": delivery_fee,
        "total_cents": total_cents,
        "public_order_token": _sign_public_delivery_order_token(order.id, tenant_id),
        "stripe_publishable_key": stripe_key,
        "revolut_configured": revolut_configured,
        "stripe_crypto_configured": _tenant_stripe_crypto_configured(tenant),
        "created_at": order.created_at.isoformat() if order.created_at else None,
    }


@router.get("/public/tenants/{tenant_id}/reservation-agent")
@public_menu_ip_limit()
def get_public_reservation_agent_status(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Public: whether LiveKit reservation agent (voice + chat) is enabled for this tenant."""
    from . import livekit_reservation as lk_res

    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    tenant_toggle = bool(getattr(tenant, "reservation_agent_enabled", False))
    enabled = lk_res.livekit_reservation_agent_enabled_for_tenant(
        tenant_id, tenant_toggle=tenant_toggle
    )
    channels = lk_res.reservation_agent_channels(
        enabled=enabled,
        chat_enabled=bool(getattr(tenant, "reservation_agent_chat_enabled", True)),
        voice_enabled=bool(getattr(tenant, "reservation_agent_voice_enabled", True)),
    )
    # Master on but both channels off → treat as unavailable for guests
    if enabled and not channels:
        enabled = False
    return {
        "enabled": enabled,
        "channels": channels if enabled else [],
        "actions": ["availability", "create", "cancel_by_token"] if enabled else [],
    }


@router.post("/public/tenants/{tenant_id}/reservation-agent/session")
@public_menu_ip_limit()
def create_public_reservation_agent_session(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Public: mint a LiveKit guest token for the reservation agent room.

    Allowed when platform LiveKit is configured, env allowlist permits the tenant
    (empty allowlist = all), and the tenant Settings toggle is on (#466).
    The optional LiveKit Agents worker joins the same room and calls existing public
    reservation APIs (availability / create / cancel-by-token). No second booking store.
    """
    from . import livekit_reservation as lk_res

    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    tenant_toggle = bool(getattr(tenant, "reservation_agent_enabled", False))
    enabled = lk_res.livekit_reservation_agent_enabled_for_tenant(
        tenant_id, tenant_toggle=tenant_toggle
    )
    channels = lk_res.reservation_agent_channels(
        enabled=enabled,
        chat_enabled=bool(getattr(tenant, "reservation_agent_chat_enabled", True)),
        voice_enabled=bool(getattr(tenant, "reservation_agent_voice_enabled", True)),
    )
    if not enabled or not channels:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "reservation_agent_unavailable",
                "message": "Reservation agent is not enabled for this tenant",
            },
        )
    room_name = lk_res.new_reservation_agent_room_name(tenant_id)
    identity = lk_res.guest_identity_for_room(room_name)
    try:
        token = lk_res.mint_livekit_guest_token(
            room_name=room_name,
            identity=identity,
            name="Guest",
            ttl_seconds=settings.livekit_reservation_agent_token_ttl_seconds,
        )
    except ValueError:
        raise HTTPException(
            status_code=503,
            detail={"error": "livekit_not_configured", "message": "LiveKit is not configured"},
        )
    return {
        "url": (settings.livekit_url or "").strip(),
        "token": token,
        "room_name": room_name,
        "identity": identity,
        "tenant_id": tenant_id,
        "channels": channels,
        "actions": ["availability", "create", "cancel_by_token"],
    }


@router.get("/public/tenants/{tenant_id}/reservation-book-zones")
@public_menu_ip_limit()
def get_public_reservation_book_zones(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Public: active floors/zones that have at least one table (for /book location selector)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    floors = _bookable_floors_for_public(session, tenant_id)
    return {
        "floors": [
            {
                "id": f.id,
                "name": f.name,
                "sort_order": f.sort_order,
                "seating_zone": _normalize_floor_seating_zone_value(getattr(f, "seating_zone", None)),
            }
            for f in floors
            if f.id is not None
        ]
    }


def _lookup_host_tenant_id(request: Request, session: Session) -> int | None:
    """When Host is a verified custom domain, scope printed-name lookup to that tenant."""
    from .tenant_custom_domain import (
        is_platform_host,
        resolve_tenant_by_host,
        strip_host_port,
    )

    xf = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
    raw_host = strip_host_port(xf or (request.headers.get("host") or ""))
    if not raw_host or is_platform_host(raw_host):
        return None
    tenant = resolve_tenant_by_host(session, raw_host)
    if tenant is None or tenant.id is None:
        return None
    return int(tenant.id)


def _printed_name_lookup_payload(rows: list) -> dict:
    """Non-secret hints for printed-name matches. Never includes table tokens."""
    choices = [
        {
            "tenant_id": tenant.id,
            "tenant_name": tenant.name,
            "table_name": table.name,
        }
        for table, tenant in rows
    ]
    choices.sort(key=lambda c: (str(c["tenant_name"]).casefold(), str(c["table_name"]).casefold()))
    unique = len(choices) == 1
    payload: dict = {
        "table_token": None,
        "ambiguous": not unique,
        "qr_required": True,
        "choices": [] if unique else choices,
    }
    if unique:
        payload["tenant_id"] = choices[0]["tenant_id"]
        payload["tenant_name"] = choices[0]["tenant_name"]
        payload["table_name"] = choices[0]["table_name"]
    return payload


@router.get("/public/table-lookup")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute",
    key_func=_rate_limit_key,
)
def public_table_lookup(
    request: Request,
    response: Response,
    q: str = Query(
        ...,
        min_length=1,
        max_length=80,
        description="Menu URL token (from QR) or printed table name, e.g. T01",
    ),
    session: Session = Depends(get_session),
) -> dict:
    """Confirm a presented table token, or return QR-required hints for a printed name (#653).

    Printed-name matches never include menu capability tokens. Custom-domain Host
    scopes name lookup to that tenant when the product can do so safely.
    """
    from sqlalchemy import func

    raw = str(q).replace("\x00", "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Query required")

    by_token = session.exec(select(models.Table).where(models.Table.token == raw)).first()
    if by_token:
        return {
            "table_token": by_token.token,
            "ambiguous": False,
            "qr_required": False,
            "choices": [],
        }

    key = raw.casefold()
    stmt = (
        select(models.Table, models.Tenant)
        .join(models.Tenant, models.Table.tenant_id == models.Tenant.id)
        .where(func.lower(func.trim(models.Table.name)) == key)
    )
    host_tenant_id = _lookup_host_tenant_id(request, session)
    if host_tenant_id is not None:
        stmt = stmt.where(models.Table.tenant_id == host_tenant_id)
    rows = list(session.exec(stmt).all())
    if not rows:
        raise HTTPException(status_code=404, detail="Table not found")
    return _printed_name_lookup_payload(rows)


@router.get("/public/demo-table")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute",
    key_func=_rate_limit_key,
)
def public_demo_table(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> dict:
    """Public demo ordering token for tenant 1 table Take Away only (landing demo)."""
    from sqlalchemy import func

    table = session.exec(
        select(models.Table)
        .where(
            models.Table.tenant_id == 1,
            func.lower(func.trim(models.Table.name)) == "take away",
        )
        .order_by(models.Table.is_active.desc())
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    return {"table_token": table.token}


@router.post("/public/tenants/{tenant_id}/guest-feedback")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_guest_feedback_per_hour', 15)}/hour",
    key_func=_rate_limit_key,
)
def submit_public_guest_feedback(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.GuestFeedbackCreate,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Anonymous guest feedback (rating + optional comment and contact). Optional reservation_token must match this tenant."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))

    comment = None
    if body.comment is not None and str(body.comment).strip():
        comment = str(body.comment).replace("\x00", "").strip()[:4000]

    cname = None
    if body.contact_name is not None and str(body.contact_name).strip():
        cname = str(body.contact_name).replace("\x00", "").strip()[:200]

    cemail = None
    if body.contact_email is not None and str(body.contact_email).strip():
        try:
            cemail = normalize_email_address(body.contact_email)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))

    cphone = None
    if body.contact_phone is not None and str(body.contact_phone).strip():
        try:
            cphone = normalize_phone_e164(body.contact_phone, settings.default_phone_country)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))

    reservation_id = None
    if body.reservation_token is not None and str(body.reservation_token).strip():
        tok = str(body.reservation_token).strip()[:128]
        res = session.exec(
            select(models.Reservation).where(
                models.Reservation.tenant_id == tenant_id,
                models.Reservation.token == tok,
            )
        ).first()
        if not res:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_reservation_token", lang))
        reservation_id = res.id

    client_ip = _client_ip_from_request(request)
    user_agent = (request.headers.get("user-agent") or "")[:512]

    row = models.GuestFeedback(
        tenant_id=tenant_id,
        rating=body.rating,
        comment=comment,
        contact_name=cname,
        contact_email=cemail,
        contact_phone=cphone,
        reservation_id=reservation_id,
        client_ip=client_ip,
        client_user_agent=user_agent or None,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"ok": True, "id": row.id}


@router.post("/public/tenants/{tenant_id}/waiting-list")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_waiting_list_per_hour', 10)}/hour",
    key_func=_rate_limit_key,
)
def submit_public_waiting_list(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.WaitingListEntryCreate,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Public waiting-list signup: name, party size, phone and/or email (no login)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))

    name, phone_e164, email_norm, party_size, notify_whatsapp, notify_email = (
        _waiting_list_create_fields(body, lang)
    )
    # Public waitlist stays same-day walk-in (ignore preferred_date from clients).

    client_ip = _client_ip_from_request(request)
    user_agent = (request.headers.get("user-agent") or "")[:512]
    now = datetime.now(timezone.utc)

    row = models.WaitingListEntry(
        tenant_id=tenant_id,
        customer_name=name,
        customer_phone=phone_e164,
        customer_email=email_norm,
        party_size=party_size,
        status=models.WaitingListStatus.waiting,
        notify_whatsapp=notify_whatsapp,
        notify_email=notify_email,
        preferred_date=None,
        client_ip=client_ip,
        client_user_agent=user_agent or None,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    out = _waiting_list_entry_to_dict(row, include_client_tech=False)
    publish_reservation_update(tenant_id, {"type": "waiting_list_update", "entry": out})
    return out


def _guest_feedback_to_dict(session: Session, gf: models.GuestFeedback) -> dict:
    out: dict = {
        "id": gf.id,
        "created_at": gf.created_at.isoformat() if gf.created_at else None,
        "rating": gf.rating,
        "comment": gf.comment,
        "contact_name": gf.contact_name,
        "contact_email": gf.contact_email,
        "contact_phone": gf.contact_phone,
        "reservation_id": gf.reservation_id,
        "client_ip": gf.client_ip,
        "client_user_agent": gf.client_user_agent,
    }
    if gf.reservation_id:
        r = session.get(models.Reservation, gf.reservation_id)
        if r and r.tenant_id == gf.tenant_id:
            out["reservation_date"] = str(r.reservation_date)
            out["reservation_time"] = str(r.reservation_time)
            out["reservation_customer_name"] = r.customer_name
    return out


@router.get("/tenant/guest-feedback")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_tenant_guest_feedback(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    limit: int = Query(200, ge=1, le=500),
) -> list[dict]:
    """List guest feedback for the current tenant (newest first)."""
    rows = session.exec(
        select(models.GuestFeedback)
        .where(models.GuestFeedback.tenant_id == current_user.tenant_id)
        .order_by(models.GuestFeedback.created_at.desc())
        .limit(limit)
    ).all()
    return [_guest_feedback_to_dict(session, gf) for gf in rows]


def _guest_feedback_cutoff(days: int | None) -> datetime | None:
    """UTC lower bound for created_at when days is set; None means all time."""
    if days is None:
        return None
    return datetime.now(timezone.utc) - timedelta(days=int(days))


def _guest_feedback_rows_for_tenant(
    session: Session,
    tenant_id: int,
    *,
    days: int | None = None,
    limit: int | None = None,
) -> list[models.GuestFeedback]:
    q = select(models.GuestFeedback).where(models.GuestFeedback.tenant_id == tenant_id)
    cutoff = _guest_feedback_cutoff(days)
    if cutoff is not None:
        q = q.where(models.GuestFeedback.created_at >= cutoff)
    q = q.order_by(models.GuestFeedback.created_at.desc())
    if limit is not None:
        q = q.limit(limit)
    return list(session.exec(q).all())


def _guest_feedback_summary_payload(rows: list[models.GuestFeedback], days: int | None) -> dict:
    """Aggregate counts / averages / daily trend from in-memory rows (tenant-scoped)."""
    rating_counts = {str(i): 0 for i in range(1, 6)}
    total = len(rows)
    rating_sum = 0
    with_comment = 0
    with_contact = 0
    by_day_map: dict[str, list[int]] = {}

    for gf in rows:
        r = int(gf.rating)
        if 1 <= r <= 5:
            rating_counts[str(r)] = rating_counts.get(str(r), 0) + 1
            rating_sum += r
        if gf.comment and str(gf.comment).strip():
            with_comment += 1
        if gf.contact_name or gf.contact_email or gf.contact_phone:
            with_contact += 1
        if gf.created_at:
            day_key = gf.created_at.astimezone(timezone.utc).date().isoformat()
            by_day_map.setdefault(day_key, []).append(r)

    by_day = [
        {
            "date": day,
            "count": len(ratings),
            "average_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        }
        for day, ratings in sorted(by_day_map.items())
    ]

    return {
        "days": days,
        "total_count": total,
        "average_rating": round(rating_sum / total, 2) if total else None,
        "rating_counts": rating_counts,
        "with_comment_count": with_comment,
        "with_contact_count": with_contact,
        "by_day": by_day,
    }


@router.get("/tenant/guest-feedback/summary")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def guest_feedback_summary(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    days: int = Query(90, ge=1, le=730, description="Lookback window in days (UTC)"),
) -> dict:
    """Staff analytics: averages, star histogram, and daily counts for the lookback window."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    rows = _guest_feedback_rows_for_tenant(session, current_user.tenant_id, days=days)
    return _guest_feedback_summary_payload(rows, days)


@router.get("/tenant/guest-feedback/export")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def export_tenant_guest_feedback(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    days: int | None = Query(
        None,
        ge=1,
        le=730,
        description="Optional lookback window in days (UTC). Omit for all rows (capped).",
    ),
    limit: int = Query(5000, ge=1, le=10000),
) -> StreamingResponse:
    """CSV export of guest feedback for the current tenant (UTF-8 BOM for Excel)."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    rows = _guest_feedback_rows_for_tenant(
        session, current_user.tenant_id, days=days, limit=limit
    )
    # Oldest first for readable exports
    rows = list(reversed(rows))

    keys = [
        "id",
        "created_at",
        "rating",
        "comment",
        "contact_name",
        "contact_email",
        "contact_phone",
        "reservation_id",
        "reservation_date",
        "reservation_time",
        "reservation_customer_name",
    ]
    header = [
        "id",
        "created_at",
        "rating",
        "comment",
        "contact_name",
        "contact_email",
        "contact_phone",
        "reservation_id",
        "reservation_date",
        "reservation_time",
        "reservation_customer_name",
    ]
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    for gf in rows:
        d = _guest_feedback_to_dict(session, gf)
        writer.writerow([d.get(k) if d.get(k) is not None else "" for k in keys])

    payload = buf.getvalue().encode("utf-8-sig")
    fn = f"guest-feedback-{current_user.tenant_id}.csv"
    return StreamingResponse(
        iter([payload]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'},
    )


