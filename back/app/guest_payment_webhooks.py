"""Signed inbound Stripe / Revolut webhooks for guest order payments (#596).

Platform SaaS billing stays on POST /saas/webhook. These routes are tenant-scoped
and must not log secrets, card data, or raw webhook bodies.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

import requests
import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from app import loyalty_service as loyalty_svc
from app import models
from app import order_payment_service as order_pay_svc
from app.db import get_session
from app.rate_limits import public_menu_ip_limit
from app.settings import settings

logger = logging.getLogger(__name__)

public_router = APIRouter()

REVOLUT_API_BASE = "https://merchant.revolut.com/api/1.0"
REVOLUT_API_VERSION = "2024-05-01"
REVOLUT_PAID_STATES = frozenset({"COMPLETED", "AUTHORISED", "CAPTURED"})
REVOLUT_PAID_EVENTS = frozenset({"ORDER_COMPLETED", "ORDER_AUTHORISED"})
REVOLUT_TIMESTAMP_TOLERANCE_SEC = 300


def stripe_metadata_get(metadata: Any, key: str, default: Any = None) -> Any:
    """Read a key from Stripe metadata (plain dict or stripe-python StripeObject)."""
    if metadata is None:
        return default
    to_dict = getattr(metadata, "to_dict", None)
    if callable(to_dict):
        try:
            as_dict = to_dict()
            if isinstance(as_dict, dict):
                return as_dict.get(key, default)
        except Exception:
            pass
    if isinstance(metadata, dict):
        return metadata.get(key, default)
    return getattr(metadata, key, default)


def _obj_get(obj: Any, key: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def tenant_payment_currency(tenant: models.Tenant | None) -> str:
    """ISO 4217 lower-case currency used for guest Stripe/Revolut charges."""
    if tenant is None:
        return (settings.stripe_currency or "eur").strip().lower()
    code = getattr(tenant, "currency_code", None)
    if code and isinstance(code, str) and code.strip():
        return code.strip().lower()
    return (settings.stripe_currency or "eur").strip().lower()


def _order_channel_value(order: models.Order) -> str:
    ch = getattr(order, "order_channel", None)
    if ch is None:
        if getattr(order, "delivery_integration_id", None):
            return models.OrderChannel.marketplace.value
        return models.OrderChannel.table.value
    return ch.value if hasattr(ch, "value") else str(ch)


def _guest_order_payable_total_cents(session: Session, order: models.Order) -> int:
    return order_pay_svc.order_due_cents(session, order, include_tip=False)


def _guest_display_name(session: Session, order: models.Order) -> tuple[models.Table | None, str]:
    table = None
    if order.table_id is not None:
        table = session.get(models.Table, order.table_id)
    if table is not None:
        return table, table.name or "Table"
    if _order_channel_value(order) == models.OrderChannel.satisfecho_delivery.value:
        return None, "Satisfecho Delivery"
    return None, "Order"


def _notify_order_paid(
    session: Session,
    order: models.Order,
    *,
    table: models.Table | None,
    display_name: str,
    was_unpaid: bool,
) -> None:
    from app.main import publish_order_update

    if (
        was_unpaid
        and table is None
        and _order_channel_value(order) == models.OrderChannel.satisfecho_delivery.value
    ):
        from app.delivery_order_service import publish_satisfecho_delivery_order

        publish_satisfecho_delivery_order(session, order)

    publish_order_update(
        order.tenant_id,
        {
            "type": "order_paid",
            "order_id": order.id,
            "table_name": display_name,
            "status": order.status.value,
        },
        table_id=order.table_id,
    )


def apply_succeeded_stripe_intent(
    session: Session,
    *,
    order: models.Order,
    intent: Any,
) -> dict[str, Any]:
    """Record a succeeded PaymentIntent as a payment leg. Idempotent per intent id."""
    payment_intent_id = str(_obj_get(intent, "id") or "").strip()
    if not payment_intent_id:
        raise HTTPException(status_code=400, detail="Payment mismatch: missing PaymentIntent id")

    intent_status = str(_obj_get(intent, "status") or "")
    if intent_status != "succeeded":
        raise HTTPException(status_code=400, detail="Payment not completed")

    metadata = _obj_get(intent, "metadata")
    intent_order_id = stripe_metadata_get(metadata, "order_id")
    if not intent_order_id or str(intent_order_id) != str(order.id):
        raise HTTPException(
            status_code=400,
            detail="Payment mismatch: Payment does not belong to this order",
        )

    meta_tenant = stripe_metadata_get(metadata, "tenant_id")
    if meta_tenant is not None and str(meta_tenant).strip() and str(meta_tenant) != str(order.tenant_id):
        raise HTTPException(
            status_code=400,
            detail="Payment mismatch: tenant does not match",
        )

    tenant = session.get(models.Tenant, order.tenant_id)
    expected_currency = tenant_payment_currency(tenant)
    raw_currency = _obj_get(intent, "currency")
    if isinstance(raw_currency, str) and raw_currency.strip():
        if raw_currency.strip().lower() != expected_currency:
            raise HTTPException(
                status_code=400,
                detail="Payment mismatch: currency does not match tenant currency",
            )

    existing_leg = order_pay_svc.find_payment_by_stripe_intent(
        session, order_id=order.id, stripe_payment_intent_id=payment_intent_id
    )
    table, display_name = _guest_display_name(session, order)
    if existing_leg is not None:
        recon = order_pay_svc.reconciliation_dict(session, order)
        return {
            "status": "paid" if order.paid_at else "partial",
            "order_id": order.id,
            "amount_remaining_cents": recon.get("amount_remaining_cents"),
            "payment": order_pay_svc.payment_to_dict(session, existing_leg),
            "duplicate": True,
            "table": table,
            "display_name": display_name,
        }

    if order.paid_at or order.status == models.OrderStatus.paid:
        raise HTTPException(status_code=400, detail="Order is already paid")

    recon_before = order_pay_svc.reconciliation_dict(session, order)
    remaining = int(recon_before.get("amount_remaining_cents") or 0)
    if remaining <= 0:
        remaining = _guest_order_payable_total_cents(session, order)

    intent_amount = int(_obj_get(intent, "amount") or 0)
    split_pay = str(stripe_metadata_get(metadata, "split_pay") or "0") == "1"
    meta_ids_raw = stripe_metadata_get(metadata, "order_item_ids") or ""
    guest_sid = stripe_metadata_get(metadata, "guest_session_id")
    line_ids: list[int] | None = None
    if meta_ids_raw:
        try:
            line_ids = [int(x) for x in str(meta_ids_raw).split(",") if str(x).strip()]
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail="Payment mismatch: invalid order_item_ids metadata"
            ) from exc

    if intent_amount < 1 or intent_amount > remaining:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Payment mismatch: Amount {intent_amount} is not valid for "
                f"remaining balance {remaining}"
            ),
        )
    if not split_pay and intent_amount != remaining:
        total_cents = _guest_order_payable_total_cents(session, order)
        if intent_amount != total_cents and intent_amount != remaining:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Payment mismatch: Amount {intent_amount} does not match "
                    f"order total {total_cents}"
                ),
            )

    pay_kind = stripe_metadata_get(metadata, "pay_kind")
    settlement_method = "crypto" if pay_kind == "crypto" else "stripe"
    was_unpaid = order.paid_at is None
    use_guest = str(guest_sid) if (guest_sid and not line_ids) else None
    payment, recon = order_pay_svc.record_payment(
        session,
        order=order,
        amount_cents=int(intent_amount) if not line_ids and not use_guest else None,
        payment_method=settlement_method,
        paid_by_user_id=None,
        payer_label=(f"Guest {str(guest_sid)[:8]}" if guest_sid else None),
        stripe_payment_intent_id=payment_intent_id,
        order_item_ids=line_ids,
        guest_session_id=use_guest,
        settle_if_covered=True,
        note=f"Stripe {payment_intent_id}",
    )

    if order.paid_at:
        order.bill_requested_at = None
        order.notes = f"{order.notes or ''}\n[PAID: {payment_intent_id}]".strip()
        session.add(order)
        session.commit()
        session.refresh(order)
        try:
            if loyalty_svc.award_on_order_paid(session, order):
                session.commit()
        except Exception:
            logger.exception("loyalty award failed after stripe confirm order_id=%s", order.id)

        _notify_order_paid(
            session, order, table=table, display_name=display_name, was_unpaid=was_unpaid
        )
        return {
            "status": "paid",
            "order_id": order.id,
            "amount_remaining_cents": 0,
            "payment": order_pay_svc.payment_to_dict(session, payment),
            "duplicate": False,
            "table": table,
            "display_name": display_name,
        }

    from app.main import publish_order_update

    publish_order_update(
        order.tenant_id,
        {
            "type": "order_payment_recorded",
            "order_id": order.id,
            "table_name": display_name,
            "amount_cents": payment.amount_cents,
            "amount_remaining_cents": recon.get("amount_remaining_cents"),
        },
        table_id=order.table_id,
    )
    return {
        "status": "partial",
        "order_id": order.id,
        "amount_remaining_cents": recon.get("amount_remaining_cents"),
        "payment": order_pay_svc.payment_to_dict(session, payment),
        "duplicate": False,
        "table": table,
        "display_name": display_name,
    }


def revolut_retrieve_order(secret: str, revolut_order_id: str) -> dict:
    url = f"{REVOLUT_API_BASE}/order/{revolut_order_id}"
    headers = {
        "Authorization": f"Bearer {secret}",
        "Revolut-Api-Version": REVOLUT_API_VERSION,
    }
    resp = requests.get(url, headers=headers, timeout=10)
    resp.raise_for_status()
    return resp.json()


def _revolut_amount_and_currency(rev_order: dict) -> tuple[int | None, str | None]:
    raw = rev_order.get("order_amount")
    if raw is None:
        raw = rev_order.get("amount")
    if isinstance(raw, dict):
        value = raw.get("value")
        currency = raw.get("currency")
        try:
            amount = int(value) if value is not None else None
        except (TypeError, ValueError):
            amount = None
        cur = str(currency).strip().lower() if currency else None
        return amount, cur
    if raw is not None:
        try:
            return int(raw), None
        except (TypeError, ValueError):
            return None, None
    return None, None


def apply_completed_revolut_order(
    session: Session,
    *,
    order: models.Order,
    tenant: models.Tenant,
    rev_order: dict,
) -> dict[str, Any]:
    """Mark order paid from a verified Revolut Merchant order. Idempotent if already paid."""
    table, display_name = _guest_display_name(session, order)
    revolut_id = str(
        rev_order.get("id") or rev_order.get("order_id") or order.revolut_order_id or ""
    ).strip()

    if order.paid_at or order.status == models.OrderStatus.paid:
        return {
            "status": "paid",
            "order_id": order.id,
            "duplicate": True,
            "table": table,
            "display_name": display_name,
        }

    state = (rev_order.get("state") or rev_order.get("status") or "").upper()
    if state not in REVOLUT_PAID_STATES:
        raise HTTPException(
            status_code=400,
            detail=f"Revolut order not completed (state: {state})",
        )

    total_cents = _guest_order_payable_total_cents(session, order)
    rev_amount, rev_currency = _revolut_amount_and_currency(rev_order)
    if rev_amount is not None and int(rev_amount) != total_cents:
        raise HTTPException(
            status_code=400,
            detail="Payment amount does not match order total",
        )
    expected_currency = tenant_payment_currency(tenant)
    if rev_currency and rev_currency != expected_currency:
        raise HTTPException(
            status_code=400,
            detail="Payment mismatch: currency does not match tenant currency",
        )

    ext_ref = str(rev_order.get("merchant_order_ext_ref") or "").strip()
    if ext_ref and ext_ref.isdigit() and int(ext_ref) != int(order.id):
        raise HTTPException(
            status_code=400,
            detail="Payment mismatch: Revolut order does not belong to this order",
        )

    was_unpaid = order.status != models.OrderStatus.paid and order.paid_at is None
    order.payment_method = "revolut"
    order.paid_at = datetime.now(timezone.utc)
    order.bill_requested_at = None
    if revolut_id:
        order.revolut_order_id = revolut_id
    order.notes = f"{order.notes or ''}\n[PAID: Revolut {order.revolut_order_id}]".strip()
    order.status = order_pay_svc.status_after_full_payment(session, order)
    session.add(order)
    session.flush()
    order_pay_svc.ensure_full_payment_leg(
        session,
        order=order,
        payment_method="revolut",
        paid_by_user_id=None,
    )
    session.commit()

    try:
        session.refresh(order)
        if loyalty_svc.award_on_order_paid(session, order):
            session.commit()
    except Exception:
        logger.exception("loyalty award failed after revolut confirm order_id=%s", order.id)

    _notify_order_paid(
        session, order, table=table, display_name=display_name, was_unpaid=was_unpaid
    )
    return {
        "status": "paid",
        "order_id": order.id,
        "duplicate": False,
        "table": table,
        "display_name": display_name,
    }


def resolve_guest_webhook_secret(
    tenant: models.Tenant | None,
    *,
    provider: str,
) -> str:
    """Tenant-scoped signing secret with platform fallback (not SaaS webhook secret)."""
    if provider == "stripe":
        tenant_secret = (getattr(tenant, "stripe_webhook_secret", None) or "").strip() if tenant else ""
        platform = (getattr(settings, "stripe_webhook_secret", None) or "").strip()
        return tenant_secret or platform
    tenant_secret = (getattr(tenant, "revolut_webhook_secret", None) or "").strip() if tenant else ""
    platform = (getattr(settings, "revolut_webhook_secret", None) or "").strip()
    return tenant_secret or platform


def construct_guest_stripe_event(payload: bytes, sig_header: str, wh_secret: str) -> Any:
    if not wh_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "webhook_not_configured",
                "message": "Guest Stripe webhook secret is not configured.",
            },
        )
    if not sig_header:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "missing_signature", "message": "Stripe-Signature header required."},
        )
    try:
        return stripe.Webhook.construct_event(payload, sig_header, wh_secret)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_payload", "message": "Invalid webhook payload."},
        ) from e
    except stripe.error.SignatureVerificationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_signature", "message": "Webhook signature verification failed."},
        ) from e


def verify_revolut_webhook_signature(
    payload: bytes,
    timestamp_header: str,
    signature_header: str,
    secret: str,
    *,
    now_ms: int | None = None,
) -> None:
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "webhook_not_configured",
                "message": "Guest Revolut webhook secret is not configured.",
            },
        )
    if not timestamp_header or not signature_header:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "missing_signature", "message": "Revolut signature headers required."},
        )
    try:
        ts_int = int(timestamp_header)
    except (TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_timestamp", "message": "Invalid Revolut timestamp."},
        ) from e
    # Header is milliseconds (Revolut docs example).
    ts_sec = ts_int / 1000.0 if ts_int > 10_000_000_000 else float(ts_int)
    now = (now_ms / 1000.0) if now_ms is not None else time.time()
    if abs(now - ts_sec) > REVOLUT_TIMESTAMP_TOLERANCE_SEC:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "stale_timestamp", "message": "Webhook timestamp outside tolerance."},
        )

    payload_to_sign = f"v1.{timestamp_header}.{payload.decode('utf-8')}"
    digest = hmac.new(secret.encode("utf-8"), payload_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    expected = f"v1={digest}"
    candidates = [part.strip() for part in signature_header.split(",") if part.strip()]
    if not any(hmac.compare_digest(expected, c) for c in candidates):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_signature", "message": "Webhook signature verification failed."},
        )


def _load_tenant(session: Session, tenant_id: int) -> models.Tenant:
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenant


def process_guest_stripe_event(
    session: Session, tenant: models.Tenant, event: Any
) -> dict[str, Any]:
    event_type = str(_obj_get(event, "type") or "")
    if event_type != "payment_intent.succeeded":
        return {"handled": False, "reason": "ignored_type", "type": event_type}

    intent = _obj_get(_obj_get(event, "data"), "object") or {}
    metadata = _obj_get(intent, "metadata")
    meta_tid = stripe_metadata_get(metadata, "tenant_id")
    if meta_tid is not None and str(meta_tid).strip() and str(meta_tid) != str(tenant.id):
        logger.warning("guest stripe webhook tenant mismatch tenant_id=%s", tenant.id)
        return {"handled": False, "reason": "tenant_mismatch", "type": event_type}

    order_id_raw = stripe_metadata_get(metadata, "order_id")
    if not order_id_raw or not str(order_id_raw).isdigit():
        return {"handled": False, "reason": "missing_order_id", "type": event_type}

    order = session.exec(
        select(models.Order).where(
            models.Order.id == int(order_id_raw),
            models.Order.tenant_id == tenant.id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        return {"handled": False, "reason": "order_not_found", "type": event_type}

    try:
        result = apply_succeeded_stripe_intent(session, order=order, intent=intent)
    except HTTPException as exc:
        logger.warning(
            "guest stripe webhook settle refused tenant_id=%s order_id=%s",
            tenant.id,
            order.id,
        )
        return {
            "handled": False,
            "reason": "settle_rejected",
            "type": event_type,
            "detail": str(exc.detail) if exc.detail else "rejected",
        }

    return {
        "handled": True,
        "type": event_type,
        "order_id": result.get("order_id"),
        "status": result.get("status"),
        "duplicate": bool(result.get("duplicate")),
    }


def process_guest_revolut_event(
    session: Session, tenant: models.Tenant, payload: dict[str, Any]
) -> dict[str, Any]:
    event_type = str(payload.get("event") or "").upper()
    if event_type not in REVOLUT_PAID_EVENTS:
        return {"handled": False, "reason": "ignored_type", "type": event_type}

    revolut_id = str(payload.get("order_id") or "").strip()
    ext_ref = str(payload.get("merchant_order_ext_ref") or "").strip()
    order: models.Order | None = None
    if revolut_id:
        order = session.exec(
            select(models.Order).where(
                models.Order.tenant_id == tenant.id,
                models.Order.revolut_order_id == revolut_id,
            )
        ).first()
    if order is None and ext_ref.isdigit():
        order = session.exec(
            select(models.Order).where(
                models.Order.id == int(ext_ref),
                models.Order.tenant_id == tenant.id,
            )
        ).first()
    if not order or order.deleted_at is not None:
        return {"handled": False, "reason": "order_not_found", "type": event_type}

    revolut_secret = (
        (tenant.revolut_merchant_secret or "").strip()
        or (settings.revolut_merchant_secret or "").strip()
    )
    if not revolut_secret:
        raise HTTPException(
            status_code=400, detail="Revolut is not configured for this tenant"
        )

    lookup_id = revolut_id or (order.revolut_order_id or "")
    if not lookup_id:
        return {"handled": False, "reason": "missing_revolut_order_id", "type": event_type}

    try:
        rev_order = revolut_retrieve_order(revolut_secret, lookup_id)
    except requests.RequestException:
        logger.exception("Revolut retrieve order failed for webhook tenant_id=%s", tenant.id)
        raise HTTPException(status_code=502, detail="Revolut request failed") from None

    try:
        result = apply_completed_revolut_order(
            session, order=order, tenant=tenant, rev_order=rev_order
        )
    except HTTPException as exc:
        logger.warning(
            "guest revolut webhook settle refused tenant_id=%s order_id=%s",
            tenant.id,
            order.id,
        )
        return {
            "handled": False,
            "reason": "settle_rejected",
            "type": event_type,
            "detail": str(exc.detail) if exc.detail else "rejected",
        }

    return {
        "handled": True,
        "type": event_type,
        "order_id": result.get("order_id"),
        "status": result.get("status"),
        "duplicate": bool(result.get("duplicate")),
    }


@public_router.post("/public/webhooks/stripe/{tenant_id}")
@public_menu_ip_limit()
async def guest_stripe_payment_webhook(
    request: Request,
    tenant_id: int,
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Signed Stripe PaymentIntent webhook for guest orders (not SaaS billing)."""
    payload = await request.body()
    sig = request.headers.get("stripe-signature") or request.headers.get("Stripe-Signature") or ""
    tenant = _load_tenant(session, tenant_id)
    secret = resolve_guest_webhook_secret(tenant, provider="stripe")
    event = construct_guest_stripe_event(payload, sig, secret)
    result = process_guest_stripe_event(session, tenant, event)
    return JSONResponse(content={"received": True, **result})


@public_router.post("/public/webhooks/revolut/{tenant_id}")
@public_menu_ip_limit()
async def guest_revolut_payment_webhook(
    request: Request,
    tenant_id: int,
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Signed Revolut Merchant order webhook for guest checkout payments."""
    payload = await request.body()
    ts = request.headers.get("Revolut-Request-Timestamp") or request.headers.get(
        "revolut-request-timestamp"
    ) or ""
    sig = request.headers.get("Revolut-Signature") or request.headers.get("revolut-signature") or ""
    tenant = _load_tenant(session, tenant_id)
    secret = resolve_guest_webhook_secret(tenant, provider="revolut")
    verify_revolut_webhook_signature(payload, ts, sig, secret)
    try:
        body = json.loads(payload.decode("utf-8") or "{}")
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_payload", "message": "Invalid webhook payload."},
        ) from e
    if not isinstance(body, dict):
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_payload", "message": "Invalid webhook payload."},
        )
    result = process_guest_revolut_event(session, tenant, body)
    return JSONResponse(content={"received": True, **result})
