"""Tenant public layout template on verified custom domains (#595).

Default stays menu-first (Host ``/`` → public menu). Owners may opt into a
simple storefront home with optional About / Book / Waitlist nav. Flags are
stored on the tenant; they only change guest chrome on a **verified** custom
Host. Platform marketing at ``satisfecho.de`` is unchanged.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import models

LAYOUT_MENU_FIRST = "menu_first"
LAYOUT_STOREFRONT = "storefront"
VALID_PUBLIC_LAYOUT_TEMPLATES = frozenset({LAYOUT_MENU_FIRST, LAYOUT_STOREFRONT})


def normalize_public_layout_template(raw: str | None) -> str:
    mode = (raw or "").strip().lower()
    if mode in VALID_PUBLIC_LAYOUT_TEMPLATES:
        return mode
    return LAYOUT_MENU_FIRST


def tenant_public_layout_template(tenant: "models.Tenant | None") -> str:
    if tenant is None:
        return LAYOUT_MENU_FIRST
    return normalize_public_layout_template(getattr(tenant, "public_layout_template", None))


def _nav_flag(tenant: "models.Tenant | None", attr: str, default: bool = True) -> bool:
    if tenant is None:
        return default
    val = getattr(tenant, attr, default)
    if val is None:
        return default
    return bool(val)


def tenant_storefront_nav_about(tenant: "models.Tenant | None") -> bool:
    return _nav_flag(tenant, "storefront_nav_about", True)


def tenant_storefront_nav_book(tenant: "models.Tenant | None") -> bool:
    return _nav_flag(tenant, "storefront_nav_book", True)


def tenant_storefront_nav_waitlist(tenant: "models.Tenant | None") -> bool:
    return _nav_flag(tenant, "storefront_nav_waitlist", True)


def public_menu_path_for_tenant(tenant: "models.Tenant") -> str:
    slug = (getattr(tenant, "public_slug", None) or "").strip() or str(tenant.id)
    return f"/public-menu/{slug}"


def storefront_home_path_for_tenant(tenant: "models.Tenant") -> str:
    slug = (getattr(tenant, "public_slug", None) or "").strip() or str(tenant.id)
    return f"/site/{slug}"


def root_path_for_tenant(tenant: "models.Tenant") -> str:
    if tenant_public_layout_template(tenant) == LAYOUT_STOREFRONT:
        return storefront_home_path_for_tenant(tenant)
    return public_menu_path_for_tenant(tenant)


def public_layout_api_fields(tenant: "models.Tenant | None") -> dict[str, Any]:
    """Normalized layout fields for settings and public payloads."""
    return {
        "public_layout_template": tenant_public_layout_template(tenant),
        "storefront_nav_about": tenant_storefront_nav_about(tenant),
        "storefront_nav_book": tenant_storefront_nav_book(tenant),
        "storefront_nav_waitlist": tenant_storefront_nav_waitlist(tenant),
    }


def apply_public_layout_api_dict(d: dict, tenant: "models.Tenant | None") -> None:
    d.update(public_layout_api_fields(tenant))
