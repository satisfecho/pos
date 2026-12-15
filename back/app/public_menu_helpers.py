"""Shared public-menu / order-line helpers (#634 / docs/0124 slice 11).

Tax and geo helpers are used by public menu create-order and by public order
modify handlers that remain in ``main.py`` until a later slice. The TenantProduct
price NOT NULL guard is registered when this module is imported.
"""

from __future__ import annotations

import math
from datetime import date

from fastapi import HTTPException
from sqlalchemy import event
from sqlalchemy.exc import InvalidRequestError
from sqlmodel import Session, select

from . import models
from .product_pricing import price_cents_from_tenant_product_row

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the distance in meters between two GPS coordinates using Haversine formula."""
    import math
    R = 6371000  # Earth's radius in meters
    
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c

def _get_effective_tax(
    session: Session,
    tenant_id: int,
    product_tax_id: int | None,
    as_of: date | None = None,
) -> models.Tax | None:
    """
    Resolve the tax to apply for a product: product override or tenant default, valid at as_of date.
    Returns the Tax row or None (meaning 0% / exempt).
    """
    as_of = as_of or date.today()
    tax_id = product_tax_id
    if not tax_id:
        tenant = session.get(models.Tenant, tenant_id)
        if tenant and getattr(tenant, "default_tax_id", None):
            tax_id = tenant.default_tax_id
    if not tax_id:
        return None
    tax = session.get(models.Tax, tax_id)
    if not tax or tax.tenant_id != tenant_id:
        return None
    if tax.valid_from and as_of < tax.valid_from:
        return None
    if tax.valid_to is not None and as_of > tax.valid_to:
        return None
    return tax



# Alias: shared helper lives in product_pricing.py (#631)
price_cents_from_tenant_product_row = price_cents_from_tenant_product_row

def _finalize_menu_order_line_price_cents(
    session: Session,
    *,
    tenant_id: int,
    request_product_id: int,
    effective_product_id: int,
    line_tenant_product: models.TenantProduct | None,
    price_cents: int | None,
    product_name: str | None,
) -> int:
    """Ensure order lines never insert NULL price_cents (DB NOT NULL on orderitem)."""
    if price_cents is not None:
        return price_cents
    if line_tenant_product is not None:
        resolved = price_cents_from_tenant_product_row(session, line_tenant_product)
        if resolved is not None:
            return resolved
    p = session.get(models.Product, effective_product_id)
    if p is not None and p.price_cents is not None:
        return p.price_cents
    tp_by_request = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.id == request_product_id,
            models.TenantProduct.tenant_id == tenant_id,
        )
    ).first()
    if tp_by_request is not None:
        resolved = price_cents_from_tenant_product_row(session, tp_by_request)
        if resolved is not None:
            return resolved
    tp_linked = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.tenant_id == tenant_id,
            models.TenantProduct.product_id == effective_product_id,
            models.TenantProduct.is_active == True,
        )
    ).first()
    if tp_linked is not None:
        resolved = price_cents_from_tenant_product_row(session, tp_linked)
        if resolved is not None:
            return resolved
    raise HTTPException(
        status_code=400,
        detail=(
            f"Cannot add «{product_name or 'item'}»: no selling price is set. "
            "Set a price on the menu or product, or link a supplier price."
        ),
    )

def _tax_amount_cents_inclusive(price_cents: int, quantity: int, rate_percent: int) -> int:
    """Tax amount from tax-inclusive price. rate_percent e.g. 10, 21, 0."""
    if rate_percent <= 0:
        return 0
    total_incl = price_cents * quantity
    return round(total_incl * rate_percent / (100 + rate_percent))

@event.listens_for(Session, "before_flush")
def tenantproduct_price_cents_guard(
    session: Session, flush_context: object, instances: object | None
) -> None:
    """Never persist tenantproduct.price_cents = NULL (column is NOT NULL). Coalesce from provider/product."""
    for obj in session.new.union(session.dirty):
        if not isinstance(obj, models.TenantProduct):
            continue
        if obj.price_cents is not None:
            continue
        resolved = price_cents_from_tenant_product_row(session, obj)
        if resolved is not None:
            obj.price_cents = resolved
            continue
        raise InvalidRequestError(
            "tenantproduct.price_cents cannot be NULL; set a menu price or link a supplier/product price."
        )

