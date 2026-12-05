"""KDS course pacing: hold / fire helpers (#511)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import models

COURSE_MIN = 1
COURSE_MAX = 9


def normalize_course(raw: int | None) -> int:
    """Clamp course to 1..9; invalid/missing → 1."""
    try:
        n = int(raw) if raw is not None else COURSE_MIN
    except (TypeError, ValueError):
        return COURSE_MIN
    if n < COURSE_MIN:
        return COURSE_MIN
    if n > COURSE_MAX:
        return COURSE_MAX
    return n


def tenant_course_pacing_enabled(tenant: "models.Tenant | None") -> bool:
    return bool(tenant and getattr(tenant, "course_pacing_enabled", False))


def product_course(product: "models.Product | None") -> int:
    if product is None:
        return COURSE_MIN
    return normalize_course(getattr(product, "course", None))


def initial_item_held(
    *,
    tenant: "models.Tenant | None",
    product: "models.Product | None",
    skip_kitchen: bool,
) -> bool:
    """
    Later courses start held when pacing is on.
    Ready-made / skip-kitchen lines never hold (they skip KDS).
    """
    if skip_kitchen or not tenant_course_pacing_enabled(tenant):
        return False
    return product_course(product) > COURSE_MIN


def line_pacing_fields(
    *,
    tenant: "models.Tenant | None",
    product: "models.Product | None",
    skip_kitchen: bool,
) -> tuple[int, bool]:
    """Return (course, held) for a new order line."""
    course = product_course(product)
    held = initial_item_held(tenant=tenant, product=product, skip_kitchen=skip_kitchen)
    return course, held
