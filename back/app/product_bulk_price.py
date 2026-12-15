"""Bulk percent price adjust for tenant products (preview + confirm)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, Field
from sqlmodel import Session, select

from . import models

RoundingMode = Literal["none", "ending_95", "ending_99", "ending_00", "step_10", "step_50"]


class ProductBulkPriceAdjustRequest(BaseModel):
    """Apply percent change, then optional charm / step rounding."""

    percent: float = Field(..., description="Percent change, e.g. 10 for +10%, -5 for -5%")
    rounding: RoundingMode = "step_10"
    product_ids: list[int] | None = Field(
        default=None,
        description="If set, only these product ids (must belong to the tenant)",
    )


class ProductBulkPriceAdjustRow(BaseModel):
    product_id: int
    name: str
    old_price_cents: int
    new_price_cents: int
    changed: bool
    skipped: bool = False
    skip_reason: str | None = None


class ProductBulkPriceAdjustPreview(BaseModel):
    items: list[ProductBulkPriceAdjustRow]
    summary: dict[str, int]


class ProductBulkPriceAdjustResult(BaseModel):
    updated: int
    skipped: int
    product_ids: list[int]


def adjust_price_cents(old_cents: int, percent: float, rounding: RoundingMode) -> int:
    """Return new price in cents after percent and rounding. May be <= 0 (caller skips)."""
    if old_cents < 0:
        old_cents = 0
    factor = Decimal("1") + (Decimal(str(percent)) / Decimal("100"))
    raw = Decimal(old_cents) * factor
    return apply_rounding_cents(raw, rounding)


def apply_rounding_cents(raw: Decimal | float | int, rounding: RoundingMode) -> int:
    d = raw if isinstance(raw, Decimal) else Decimal(str(raw))
    if rounding == "none":
        return int(d.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if rounding == "step_10":
        return _round_to_step(d, 10)
    if rounding == "step_50":
        return _round_to_step(d, 50)
    if rounding == "ending_00":
        return _round_to_ending(d, 0)
    if rounding == "ending_99":
        return _round_to_ending(d, 99)
    if rounding == "ending_95":
        return _round_to_ending(d, 95)
    # default: nearest ten cents (2.70, 3.10, …)
    return _round_to_step(d, 10)


def _round_to_step(raw: Decimal, step: int) -> int:
    """Nearest multiple of ``step`` cents (half up)."""
    if step <= 0:
        return int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    result = int((raw / Decimal(step)).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * step)
    return max(step, result) if result <= 0 else result


def _round_to_ending(raw: Decimal, ending: int) -> int:
    """Nearest price whose cents part equals ``ending`` (e.g. 395, 495 for ending 95)."""
    if ending < 0 or ending > 99:
        raise ValueError("ending must be 0..99")
    units = ((raw - Decimal(ending)) / Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    result = int(units) * 100 + ending
    if result <= 0:
        # Keep a positive charm price when possible
        return ending if ending > 0 else 100
    return result


def build_preview(
    session: Session,
    tenant_id: int,
    body: ProductBulkPriceAdjustRequest,
) -> ProductBulkPriceAdjustPreview:
    products = _load_products(session, tenant_id, body.product_ids)
    items: list[ProductBulkPriceAdjustRow] = []
    changed = 0
    skipped = 0
    for product in products:
        old = int(product.price_cents or 0)
        new = adjust_price_cents(old, body.percent, body.rounding)
        if new <= 0:
            items.append(
                ProductBulkPriceAdjustRow(
                    product_id=product.id,  # type: ignore[arg-type]
                    name=product.name,
                    old_price_cents=old,
                    new_price_cents=old,
                    changed=False,
                    skipped=True,
                    skip_reason="price_must_be_positive",
                )
            )
            skipped += 1
            continue
        is_changed = new != old
        if is_changed:
            changed += 1
        else:
            skipped += 1
        items.append(
            ProductBulkPriceAdjustRow(
                product_id=product.id,  # type: ignore[arg-type]
                name=product.name,
                old_price_cents=old,
                new_price_cents=new,
                changed=is_changed,
                skipped=not is_changed,
                skip_reason=None if is_changed else "unchanged",
            )
        )
    return ProductBulkPriceAdjustPreview(
        items=items,
        summary={
            "total": len(items),
            "changed": changed,
            "skipped": skipped,
        },
    )


def confirm_adjust(
    session: Session,
    tenant_id: int,
    body: ProductBulkPriceAdjustRequest,
) -> ProductBulkPriceAdjustResult:
    preview = build_preview(session, tenant_id, body)
    updated_ids: list[int] = []
    skipped = 0
    by_id = {
        p.id: p
        for p in _load_products(session, tenant_id, body.product_ids)
    }
    for row in preview.items:
        if row.skipped or not row.changed:
            skipped += 1
            continue
        product = by_id.get(row.product_id)
        if product is None:
            skipped += 1
            continue
        product.price_cents = row.new_price_cents
        session.add(product)
        updated_ids.append(row.product_id)
    session.commit()
    return ProductBulkPriceAdjustResult(
        updated=len(updated_ids),
        skipped=skipped,
        product_ids=updated_ids,
    )


def _load_products(
    session: Session,
    tenant_id: int,
    product_ids: list[int] | None,
) -> list[models.Product]:
    stmt = select(models.Product).where(models.Product.tenant_id == tenant_id)
    if product_ids is not None:
        if not product_ids:
            return []
        stmt = stmt.where(models.Product.id.in_(product_ids))
    rows = list(session.exec(stmt).all())
    rows.sort(key=lambda p: ((p.name or "").lower(), p.id or 0))
    return rows
