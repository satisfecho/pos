"""Owner/admin setup checklist (#463): computed tenant readiness + per-user dismiss."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session

from . import models
from .email_service import smtp_credentials_configured
from .onboarding import tenant_has_products


def _tenant_smtp_ready(tenant: models.Tenant) -> bool:
    """Email can be attempted (tenant SMTP or platform global fallback)."""
    return smtp_credentials_configured(tenant)


def _tenant_stripe_configured(tenant: models.Tenant) -> bool:
    secret = (tenant.stripe_secret_key or "").strip()
    pub = (tenant.stripe_publishable_key or "").strip()
    return bool(secret and pub)


def _tenant_revolut_configured(tenant: models.Tenant) -> bool:
    return bool((tenant.revolut_merchant_secret or "").strip())


def _payments_ready(tenant: models.Tenant) -> dict[str, Any]:
    stripe = _tenant_stripe_configured(tenant)
    revolut = _tenant_revolut_configured(tenant)
    cash_ack = bool(getattr(tenant, "cash_only_payments_ack", False))
    return {
        "stripe": stripe,
        "revolut": revolut,
        "cash_only_ack": cash_ack,
        "done": stripe or revolut or cash_ack,
    }


def build_onboarding_checklist(
    session: Session,
    tenant: models.Tenant,
    user: models.User,
) -> dict[str, Any]:
    """Return checklist payload for owner/admin (tenant-scoped readiness)."""
    tid = tenant.id
    assert tid is not None

    has_products = tenant_has_products(session, tid)
    payments = _payments_ready(tenant)
    smtp_done = _tenant_smtp_ready(tenant)
    review_url = (tenant.public_google_review_url or "").strip()
    slug = (tenant.public_slug or "").strip()

    items: list[dict[str, Any]] = [
        {
            "id": "smtp",
            "critical": True,
            "done": smtp_done,
            "link": "/settings#email",
        },
        {
            "id": "products",
            "critical": True,
            "done": has_products,
            "link": "/products",
            "meta": {"has_products": has_products},
        },
        {
            "id": "payments",
            "critical": True,
            "done": payments["done"],
            "link": "/settings#payments",
            "meta": {
                "stripe": payments["stripe"],
                "revolut": payments["revolut"],
                "cash_only_ack": payments["cash_only_ack"],
            },
        },
        {
            "id": "google_review",
            "critical": False,
            "done": bool(review_url),
            "link": "/settings#contact",
        },
        {
            "id": "public_slug",
            "critical": False,
            "done": bool(slug),
            "link": "/settings#contact",
            "meta": {"public_slug": slug or None},
        },
    ]

    all_critical_done = all(i["done"] for i in items if i["critical"])
    dismissed_at = getattr(user, "onboarding_checklist_dismissed_at", None)
    dismissed = dismissed_at is not None

    return {
        "dismissed": dismissed,
        "dismissed_at": dismissed_at.isoformat() if dismissed_at else None,
        "all_critical_done": all_critical_done,
        "show_on_home": (not dismissed) and (not all_critical_done),
        "cash_only_payments_ack": payments["cash_only_ack"],
        "items": items,
    }


def dismiss_onboarding_checklist(user: models.User) -> datetime:
    now = datetime.now(timezone.utc)
    user.onboarding_checklist_dismissed_at = now
    return now


def undismiss_onboarding_checklist(user: models.User) -> None:
    user.onboarding_checklist_dismissed_at = None
