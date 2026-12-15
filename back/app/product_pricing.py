"""Shared product / tenant-product selling-price helpers.

Used by staff product routes and menu / order line pricing in ``main.py``.
"""

from __future__ import annotations

from sqlmodel import Session

from . import models


def price_cents_from_tenant_product_row(
    session: Session, tp: models.TenantProduct
) -> int | None:
    """Resolve selling price when tenant_product.price_cents is missing (legacy NULL rows)."""
    if tp.price_cents is not None:
        return tp.price_cents
    if tp.provider_product_id:
        pp = session.get(models.ProviderProduct, tp.provider_product_id)
        if pp is not None and pp.price_cents is not None:
            return pp.price_cents
    if tp.product_id:
        p = session.get(models.Product, tp.product_id)
        if p is not None and p.price_cents is not None:
            return p.price_cents
    return None
