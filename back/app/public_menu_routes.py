"""Public menu + draft cart + call waiter (#634 / docs/0124 slice 11).

Paths stay under ``/menu/{table_token}*``. Rate limits and auth match the previous
handlers in ``main.py``. Shared helpers live in ``public_menu_helpers``; staff-menu
token / Redis / publish helpers stay in ``main`` (lazy-imported where needed).
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel as _BaseModel, Field
from sqlalchemy import exists, or_
from sqlmodel import Session, select

from . import models, security
from . import order_payment_service as order_pay_svc
from . import promo_service as promo_svc
from . import table_cart as table_cart_svc
from .api_errors import api_error_payload
from .contact_validation import normalize_email_address
from .course_pacing import line_pacing_fields
from .db import get_session
from .inventory_service import deduct_inventory_for_order
from .kitchen_stations_util import initial_order_item_status, product_skips_kitchen
from .language_service import get_requested_language as _get_requested_language
from .line_modifiers import line_modifiers_equal, validate_and_normalize_line_modifiers
from .messages import get_message
from .order_discounts import order_level_discount_cents
from .order_notes import normalize_order_note, order_notes_equal
from .product_customization import (
    choice_options_is_multi,
    customization_dicts_equal,
    validate_and_normalize_customization_answers,
)
from .product_pricing import price_cents_from_tenant_product_row as _price_cents_from_tenant_product_row
from .provider_images import provider_product_stored_image_path
from .public_menu_helpers import (
    _finalize_menu_order_line_price_cents,
    _get_effective_tax,
    _tax_amount_cents_inclusive,
    haversine_distance,
)
from .rate_limits import limiter, rate_limit_key as _rate_limit_key
from .settings import settings
from .tenant_currency import normalize_tenant_currency_fields
from .translation_service import TranslationService
logger = logging.getLogger(__name__)

router = APIRouter()



def _is_take_away_table(table: models.Table) -> bool:
    from app.main import _is_take_away_table as _fn

    return _fn(table)


def _verify_staff_menu_token(table_token: str, token: str) -> bool:
    from app.main import _verify_staff_menu_token as _fn

    return _fn(table_token, token)


def _staff_display_name_from_access(
    session: Session, tenant_id: int | None, table_token: str, staff_access: str | None
):
    from app.main import _staff_display_name_from_access as _fn

    return _fn(session, tenant_id, table_token, staff_access)


def _tenant_stripe_crypto_configured(tenant: models.Tenant | None) -> bool:
    from app.main import _tenant_stripe_crypto_configured as _fn

    return _fn(tenant)


def get_redis():
    from app.main import get_redis as _fn

    return _fn()


def publish_order_update(tenant_id: int, order_data: dict, table_id: int | None = None) -> None:
    from app.main import publish_order_update as _fn

    return _fn(tenant_id, order_data, table_id=table_id)


def get_pin_client_key(request: Request, session_id: str | None) -> str:
    from app.main import get_pin_client_key as _fn

    return _fn(request, session_id)


def recompute_order_status_preserving_payment(order, items) -> None:
    from app.main import recompute_order_status_preserving_payment as _fn

    return _fn(order, items)


def compute_order_status_from_items(items):
    """Lazy import: lives in main to avoid circular imports (same as courier_routes)."""
    from app.main import compute_order_status_from_items as _fn

    return _fn(items)


def _pin_limits():
    from app.main import (
        PIN_ATTEMPT_WINDOW_SECONDS,
        PIN_LOCKOUT_SECONDS,
        PIN_MAX_ATTEMPTS,
    )

    return PIN_MAX_ATTEMPTS, PIN_ATTEMPT_WINDOW_SECONDS, PIN_LOCKOUT_SECONDS


# ============ PUBLIC MENU ============


@router.get("/menu/{table_token}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def get_menu(
    request: Request,
    table_token: str,
    staff_access: str | None = Query(None, description="Staff link token: when valid, PIN is not required"),
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    """Public endpoint - get menu for a table by its token."""
    if staff_access and not _verify_staff_menu_token(table_token, staff_access):
        logger.warning("Menu staff_access token invalid or expired for table_token=%s", table_token[:8] + "...")
    # Use raw SQL to avoid SQLAlchemy model issues
    from sqlalchemy import text

    try:
        result = session.execute(
            text("""
            SELECT id, tenant_id, name, token, is_active, order_pin, active_order_id
            FROM "table"
            WHERE token = :token
        """),
            {"token": table_token},
        )
        table_row = result.fetchone()
        logger.debug("get_menu table query token=%s row=%s", table_token[:8] + "...", table_row)
    except Exception as e:
        logger.exception("get_menu table query failed: %s", e)
        raise HTTPException(
            status_code=500,
            detail=api_error_payload("database_error", lang),
        )

    if not table_row:
        logger.debug("get_menu: no table for token prefix=%s", table_token[:8] + "...")
        raise HTTPException(status_code=404, detail=api_error_payload("table_not_found", lang))

    # Create a simple object with the needed attributes
    class TableData:
        def __init__(self, id, tenant_id, name, token, is_active, order_pin, active_order_id):
            self.id = id
            self.tenant_id = tenant_id
            self.name = name
            self.token = token
            self.is_active = is_active or False
            self.order_pin = order_pin
            self.active_order_id = active_order_id

    table = TableData(
        table_row[0],
        table_row[1],
        table_row[2],
        table_row[3],
        table_row[4],
        table_row[5],
        table_row[6],
    )

    # Guests see "table closed" when the session is inactive. Valid staff_access
    # (Start order / Open menu) may load the menu anyway; POST /order re-activates.
    staff_menu_ok = bool(
        staff_access and _verify_staff_menu_token(table_token, staff_access)
    )
    if not table.is_active and not staff_menu_ok:
        # Return tenant/table info so the frontend can show a branded "table closed" page
        tenant = session.exec(
            select(models.Tenant).where(models.Tenant.id == table.tenant_id)
        ).first()
        raise HTTPException(
            status_code=403,
            detail={
                "code": "TABLE_CLOSED",
                "message": get_message("table_currently_closed", lang),
                "table_name": table.name,
                "tenant_name": tenant.name if tenant else None,
                "tenant_logo": tenant.logo_filename if tenant else None,
                "tenant_header_background_filename": tenant.header_background_filename if tenant else None,
                "tenant_id": table.tenant_id,
                "tenant_public_background_color": tenant.public_background_color if tenant else None,
                "tenant_public_primary_color": getattr(tenant, "public_primary_color", None) if tenant else None,
            },
        )

    # Get products from TenantProduct (new catalog system) and Product (legacy)
    tenant_products = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.tenant_id == table.tenant_id,
            models.TenantProduct.is_active == True,
        )
    ).all()

    legacy_products = session.exec(
        select(models.Product).where(models.Product.tenant_id == table.tenant_id)
    ).all()

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == table.tenant_id)
    ).first()

    # Customer-facing: only show products available today (within available_from..available_until)
    try:
        tz = ZoneInfo(tenant.timezone) if tenant and tenant.timezone else timezone.utc
    except Exception:
        tz = timezone.utc
    today = datetime.now(tz).date()
    def _is_available(available_from, available_until):
        if available_from is not None and available_from > today:
            return False
        if available_until is not None and available_until < today:
            return False
        return True
    tenant_products = [tp for tp in tenant_products if _is_available(tp.available_from, tp.available_until)]
    legacy_products = [p for p in legacy_products if _is_available(p.available_from, p.available_until)]

    linked_legacy_product_ids = {
        tp.product_id for tp in tenant_products if tp.product_id is not None
    }

    # Load product questions for all effective product IDs (for customization e.g. doneness, spice level)
    effective_product_ids = [tp.product_id for tp in tenant_products if tp.product_id is not None]
    effective_product_ids.extend(
        lp.id for lp in legacy_products if lp.id not in linked_legacy_product_ids
    )
    questions_by_product: dict[int, list[dict]] = {}
    if effective_product_ids:
        product_questions = session.exec(
            select(models.ProductQuestion).where(
                models.ProductQuestion.tenant_id == table.tenant_id,
                models.ProductQuestion.product_id.in_(effective_product_ids),
            ).order_by(models.ProductQuestion.sort_order, models.ProductQuestion.id)
        ).all()
        for q in product_questions:
            questions_by_product.setdefault(q.product_id, []).append({
                "id": q.id,
                "type": q.type.value if hasattr(q.type, "value") else str(q.type),
                "label": q.label,
                "options": q.options,
                "required": q.required,
                "multi": (
                    choice_options_is_multi(q.options)
                    if q.type == models.ProductQuestionType.choice
                    else False
                ),
            })

    # Combine products from both sources
    products_list = []

    # Add TenantProducts (from catalog)
    for tp in tenant_products:
        # Get image from provider product if available, otherwise use tenant product image
        image_filename = tp.image_filename
        provider_product = None
        catalog_item = None

        # Get catalog item for description
        catalog_item = session.exec(
            select(models.ProductCatalog).where(
                models.ProductCatalog.id == tp.catalog_id
            )
        ).first()

        # Get provider product for detailed wine info
        if tp.provider_product_id:
            provider_product = session.exec(
                select(models.ProviderProduct).where(
                    models.ProviderProduct.id == tp.provider_product_id
                )
            ).first()
            if provider_product and provider_product.image_filename:
                provider = session.exec(
                    select(models.Provider).where(
                        models.Provider.id == provider_product.provider_id
                    )
                ).first()
                if provider:
                    stored = provider_product_stored_image_path(
                        provider.token, provider_product.image_filename
                    )
                    if stored:
                        image_filename = stored

        # Build product data with detailed wine information
        product_data = {
            "id": tp.id,
            "name": tp.name or "",
            "price_cents": tp.price_cents,
            "image_filename": image_filename,
            "tenant_id": tp.tenant_id,
            "ingredients": tp.ingredients,
            "tax_id": getattr(tp, "tax_id", None),
            "_source": "tenant_product",  # Indicate this is from TenantProduct table
        }

        # Get the actual product record to check for customized description / stock alert
        if tp.product_id:
            custom_product = session.get(models.Product, tp.product_id)
            if custom_product:
                if custom_product.description:
                    product_data["description"] = custom_product.description
                from .product_stock import product_stock_alert_payload

                product_data.update(product_stock_alert_payload(custom_product))

        # Add translations for tenant product
        if lang != "en":  # Only add if different from default
            display_name = TranslationService.get_translated_field(
                session,
                table.tenant_id,
                "tenant_product",
                tp.id,
                "name",
                lang,
                tp.name or "",
            )
            if display_name != (tp.name or ""):
                product_data["display_name"] = display_name

            if tp.ingredients:
                display_ingredients = TranslationService.get_translated_field(
                    session,
                    table.tenant_id,
                    "tenant_product",
                    tp.id,
                    "ingredients",
                    lang,
                    tp.ingredients,
                )
                if display_ingredients != tp.ingredients:
                    product_data["display_ingredients"] = display_ingredients

        # Add catalog category, subcategory and description
        # Use codes for internationalization
        if catalog_item:
            if catalog_item.category:
                from .category_codes import get_category_code

                product_data["category"] = catalog_item.category
                product_data["category_code"] = get_category_code(catalog_item.category)
            if catalog_item.subcategory:
                product_data["subcategory"] = catalog_item.subcategory
            if catalog_item.description and not product_data.get("description"):
                product_data["description"] = catalog_item.description

                # Add translated description if available
                if lang != "en":
                    display_description = TranslationService.get_translated_field(
                        session,
                        table.tenant_id,
                        "product_catalog",
                        catalog_item.id,
                        "description",
                        lang,
                        catalog_item.description,
                    )
                    if display_description != catalog_item.description:
                        product_data["display_description"] = display_description

        # Extract wine type - use API category ID first, but check description for conflicts
        wine_type = None
        description_wine_type = None

        # Get description text first to check for conflicts
        description_text = ""
        if provider_product and provider_product.detailed_description:
            description_text = provider_product.detailed_description.lower()
        elif catalog_item and catalog_item.description:
            description_text = catalog_item.description.lower()

        # Extract wine type from description
        if description_text:
            if "vino blanco" in description_text:
                description_wine_type = "White Wine"
            elif "vino tinto" in description_text:
                description_wine_type = "Red Wine"
            elif "espumoso" in description_text or "cava" in description_text:
                description_wine_type = "Sparkling Wine"
            elif "rosado" in description_text or "rosé" in description_text:
                description_wine_type = "Rosé Wine"

        # First, use the category ID from provider product (direct from API)
        category_wine_type = None
        if provider_product and provider_product.wine_category_id:
            from app.seeds.wine_import import get_category_name

            category_wine_type = get_category_name(
                provider_product.wine_category_id, None
            )
            # If we got a valid wine type, use it
            if category_wine_type and category_wine_type == "Wine":
                category_wine_type = None

        # If description explicitly contradicts category, trust description (more reliable)
        if description_wine_type and category_wine_type:
            if description_wine_type != category_wine_type:
                # Description contradicts category - trust description
                wine_type = description_wine_type
            else:
                # They match - use category (from API)
                wine_type = category_wine_type
        elif description_wine_type:
            # Only description available
            wine_type = description_wine_type
        elif category_wine_type:
            # Only category available
            wine_type = category_wine_type

        # If still no wine type, try subcategory as last resort
        if not wine_type and catalog_item and catalog_item.subcategory:
            # Subcategory format: "Red Wine - D.O. Empordà - Wine by Glass"
            # Extract first part before first " - "
            subcategory_parts = catalog_item.subcategory.split(" - ")
            first_part = subcategory_parts[0].strip()
            # Check if it's a known wine type
            wine_types = [
                "Red Wine",
                "White Wine",
                "Sparkling Wine",
                "Rosé Wine",
                "Sweet Wine",
                "Fortified Wine",
            ]
            if first_part in wine_types:
                wine_type = first_part
            # Also check for Spanish terms
            elif "Red" in first_part or "Tinto" in first_part or "Tintos" in first_part:
                wine_type = "Red Wine"
            elif (
                "White" in first_part
                or "Blanco" in first_part
                or "Blancos" in first_part
            ):
                wine_type = "White Wine"
            elif (
                "Sparkling" in first_part
                or "Espumoso" in first_part
                or "Cava" in first_part
            ):
                wine_type = "Sparkling Wine"
            elif "Rosé" in first_part or "Rosado" in first_part:
                wine_type = "Rosé Wine"

        # Now build subcategory_codes AFTER wine_type is determined
        # This ensures wine_type takes precedence over subcategory string
        subcategory_codes = []

        # First, extract all non-wine-type codes from subcategory (e.g., WINE_BY_GLASS)
        if catalog_item and catalog_item.subcategory:
            from .category_codes import (
                get_all_subcategory_codes,
                extract_wine_type_code,
            )

            all_codes = get_all_subcategory_codes(catalog_item.subcategory)
            # Remove wine type codes - we'll add the correct one based on wine_type
            wine_type_codes = [
                "WINE_RED",
                "WINE_WHITE",
                "WINE_SPARKLING",
                "WINE_ROSE",
                "WINE_SWEET",
                "WINE_FORTIFIED",
            ]
            for code in all_codes:
                if code not in wine_type_codes:
                    subcategory_codes.append(code)

        # Add the correct wine type code based on determined wine_type
        if wine_type:
            product_data["wine_type"] = wine_type
            from .category_codes import extract_wine_type_code

            wine_type_code = extract_wine_type_code(wine_type)
            if wine_type_code and wine_type_code not in subcategory_codes:
                subcategory_codes.append(wine_type_code)

        # Set subcategory_codes if we have any
        if subcategory_codes:
            product_data["subcategory_codes"] = subcategory_codes

        # Product customization questions (e.g. doneness, spice level)
        if tp.product_id is not None:
            product_data["questions"] = questions_by_product.get(tp.product_id, [])
        else:
            product_data["questions"] = []

        # Add detailed wine information from provider product
        if provider_product:
            if provider_product.detailed_description:
                product_data["detailed_description"] = (
                    provider_product.detailed_description
                )
            if provider_product.country:
                product_data["country"] = provider_product.country
            if provider_product.region:
                product_data["region"] = provider_product.region
            if provider_product.wine_style:
                product_data["wine_style"] = provider_product.wine_style
            if provider_product.vintage:
                product_data["vintage"] = provider_product.vintage
            if provider_product.winery:
                product_data["winery"] = provider_product.winery
            if provider_product.grape_variety:
                product_data["grape_variety"] = provider_product.grape_variety
            if provider_product.aromas:
                product_data["aromas"] = provider_product.aromas
            if provider_product.elaboration:
                product_data["elaboration"] = provider_product.elaboration

        products_list.append(product_data)

    # Add legacy Products (skip rows already represented via TenantProduct.product_id)
    for lp in legacy_products:
        if lp.id in linked_legacy_product_ids:
            continue
        from .product_stock import product_stock_alert_payload

        product_data = {
            "id": lp.id,
            "name": lp.name,
            "price_cents": lp.price_cents,
            "description": lp.description,
            "image_filename": lp.image_filename,
            "tenant_id": lp.tenant_id,
            "ingredients": lp.ingredients,
            "category": lp.category,
            "subcategory": lp.subcategory,
            "tax_id": getattr(lp, "tax_id", None),
            "_source": "product",
            **product_stock_alert_payload(lp),
        }

        # Add translations for legacy product
        if lang != "en":
            display_name = TranslationService.get_translated_field(
                session, table.tenant_id, "product", lp.id, "name", lang, lp.name or ""
            )
            if display_name != (lp.name or ""):
                product_data["display_name"] = display_name

            if lp.ingredients:
                display_ingredients = TranslationService.get_translated_field(
                    session,
                    table.tenant_id,
                    "product",
                    lp.id,
                    "ingredients",
                    lang,
                    lp.ingredients,
                )
                if display_ingredients != lp.ingredients:
                    product_data["display_ingredients"] = display_ingredients

        # Add category and subcategory if they exist
        if lp.category:
            product_data["category"] = lp.category
            from .category_codes import get_category_code

            product_data["category_code"] = get_category_code(lp.category)

        if lp.subcategory:
            product_data["subcategory"] = lp.subcategory
            from .category_codes import get_all_subcategory_codes

            subcategory_codes = get_all_subcategory_codes(lp.subcategory)
            if subcategory_codes:
                product_data["subcategory_codes"] = subcategory_codes

        # Product customization questions
        product_data["questions"] = questions_by_product.get(lp.id, [])

        products_list.append(product_data)

    # Live promo prices for QR menu (#322)
    eligible_promos = promo_svc.eligible_promos(
        session,
        tenant_id=table.tenant_id,
        channel=models.OrderChannel.table.value,
    )
    from .price_display import (
        decorate_menu_product_display,
        effective_tax_rate_percent,
        tenant_price_display_mode,
    )

    price_mode = tenant_price_display_mode(tenant)
    for product_data in products_list:
        promo_svc.decorate_menu_product(
            session,
            tenant_id=table.tenant_id,
            product=product_data,
            channel=models.OrderChannel.table.value,
            eligible=eligible_promos,
        )
        rate = effective_tax_rate_percent(
            session, tenant, product_data.get("tax_id")
        )
        decorate_menu_product_display(
            product_data, mode=price_mode, tax_rate_percent=rate
        )

    # Build tenant response data
    tenant_data = {
        "table_name": table.name,
        "table_id": table.id,
        "tenant_id": table.tenant_id,  # For WebSocket connection
        "tenant_name": tenant.name if tenant else "Unknown",
        "tenant_logo": tenant.logo_filename if tenant else None,
        "tenant_header_background_filename": tenant.header_background_filename if tenant else None,
        "tenant_description": tenant.description if tenant else None,
        "tenant_phone": tenant.phone if tenant else None,
        "tenant_whatsapp": tenant.whatsapp if tenant else None,
        "tenant_address": tenant.address if tenant else None,
        "tenant_website": tenant.website if tenant else None,
        "tenant_currency_code": (
            _menu_cc := normalize_tenant_currency_fields(
                tenant.currency_code if tenant else None,
                tenant.currency if tenant else None,
            )
        )[0],
        "tenant_currency": _menu_cc[1],
        "tenant_stripe_publishable_key": tenant.stripe_publishable_key
        if tenant
        else None,
        "tenant_revolut_configured": bool(
            tenant
            and (
                (tenant.revolut_merchant_secret and tenant.revolut_merchant_secret.strip())
                or (settings.revolut_merchant_secret and settings.revolut_merchant_secret.strip())
            )
        ),
        "tenant_stripe_crypto_configured": _tenant_stripe_crypto_configured(tenant),
        "tenant_immediate_payment_required": tenant.immediate_payment_required
        if tenant
        else False,
        "tenant_public_background_color": tenant.public_background_color if tenant else None,
        "tenant_public_primary_color": getattr(tenant, "public_primary_color", None) if tenant else None,
        "price_display_mode": price_mode,
        # Table session status (take-away/home ordering tables do not require PIN; staff_access also skips PIN)
        "table_is_active": table.is_active,
        "table_requires_pin": False
        if _is_take_away_table(table)
        or (staff_access and _verify_staff_menu_token(table.token, staff_access))
        else (table.is_active and table.order_pin is not None),
        "active_order_id": table.active_order_id,
        # Shared draft cart: dine-in activated tables only (not take-away). Needs Redis.
        "table_shared_cart": bool(table.is_active and not _is_take_away_table(table)),
        "products": products_list,
    }
    staff_display = _staff_display_name_from_access(
        session, table.tenant_id, table.token, staff_access
    )
    if staff_display:
        tenant_data["staff_display_name"] = staff_display

    # Add translations for tenant fields if requested language differs from default
    if tenant and lang != "en":
        # Translate tenant name
        display_name = TranslationService.get_translated_field(
            session, tenant.id, "tenant", tenant.id, "name", lang, tenant.name or ""
        )
        if display_name != (tenant.name or ""):
            tenant_data["display_tenant_name"] = display_name

        # Translate tenant description
        if tenant.description:
            display_description = TranslationService.get_translated_field(
                session,
                tenant.id,
                "tenant",
                tenant.id,
                "description",
                lang,
                tenant.description,
            )
            if display_description != tenant.description:
                tenant_data["display_tenant_description"] = display_description

        # Translate tenant address
        if tenant.address:
            display_address = TranslationService.get_translated_field(
                session, tenant.id, "tenant", tenant.id, "address", lang, tenant.address
            )
            if display_address != tenant.address:
                tenant_data["display_tenant_address"] = display_address

    return JSONResponse(content=tenant_data)


# ============ PUBLIC: SHARED TABLE DRAFT CART (#349) ============


class TableCartItemCreate(_BaseModel):
    session_id: str = Field(min_length=8, max_length=128)
    customer_name: str | None = Field(default=None, max_length=120)
    product_id: int
    quantity: int = Field(default=1, ge=1, le=99)
    notes: str | None = Field(default=None, max_length=500)
    source: str | None = None
    customization_answers: dict[str, Any] | None = None


class TableCartItemUpdate(_BaseModel):
    session_id: str = Field(min_length=8, max_length=128)
    quantity: int | None = Field(default=None, ge=0, le=99)
    notes: str | None = Field(default=None, max_length=500)


def _table_allows_shared_cart(table: models.Table) -> bool:
    return bool(table.is_active and not _is_take_away_table(table))


def _resolve_menu_cart_product(
    session: Session, tenant_id: int, product_id: int, source: str | None
) -> tuple[str, int]:
    """Return (product_name, price_cents) for a menu cart line. Raises HTTPException if missing."""
    if source == "tenant_product" or source is None:
        tp = session.exec(
            select(models.TenantProduct).where(
                models.TenantProduct.id == product_id,
                models.TenantProduct.tenant_id == tenant_id,
            )
        ).first()
        if tp:
            price = tp.price_cents
            if price is None and tp.product_id:
                linked = session.get(models.Product, tp.product_id)
                price = linked.price_cents if linked else None
            if price is None:
                raise HTTPException(status_code=400, detail=f"Menu item «{tp.name}» has no price.")
            return tp.name, int(price)
        if source == "tenant_product":
            raise HTTPException(status_code=400, detail=f"TenantProduct {product_id} not found")

    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=400, detail=f"Product {product_id} not found")
    return product.name, int(product.price_cents)


def _cart_response(shared: bool, cart: dict, *, reason: str | None = None) -> JSONResponse:
    payload: dict[str, Any] = {
        "shared": shared,
        "items": cart.get("items") or [] if shared else [],
        "updated_at": cart.get("updated_at"),
    }
    if reason:
        payload["reason"] = reason
    return JSONResponse(content=payload)


def _publish_cart_updated(table: models.Table) -> None:
    publish_order_update(
        table.tenant_id,
        {"type": "cart_updated", "table_id": table.id},
        table_id=table.id,
    )


@router.get("/menu/{table_token}/cart")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def get_table_cart(
    request: Request,
    table_token: str,
    session: Session = Depends(get_session),
) -> dict:
    """Shared draft cart for an activated dine-in table (Redis). Local-only when disabled."""
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    if not _table_allows_shared_cart(table):
        return _cart_response(False, {}, reason="local_only")
    r = get_redis()
    if r is None:
        return _cart_response(False, {}, reason="redis_unavailable")
    return _cart_response(True, table_cart_svc.load_cart(r, table.id))


@router.post("/menu/{table_token}/cart/items")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def add_table_cart_item(
    request: Request,
    table_token: str,
    body: TableCartItemCreate,
    session: Session = Depends(get_session),
) -> dict:
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    if not _table_allows_shared_cart(table):
        raise HTTPException(status_code=400, detail="Shared cart is not available for this table")
    r = get_redis()
    if r is None:
        raise HTTPException(status_code=503, detail="Shared cart temporarily unavailable")

    name, price = _resolve_menu_cart_product(
        session, table.tenant_id, body.product_id, body.source
    )
    cart = table_cart_svc.add_item(
        r,
        table.id,
        session_id=body.session_id.strip(),
        customer_name=(body.customer_name or "").strip() or None,
        product_id=body.product_id,
        product_name=name,
        price_cents=price,
        quantity=body.quantity,
        notes=body.notes,
        source=body.source,
        customization_answers=body.customization_answers,
    )
    _publish_cart_updated(table)
    return _cart_response(True, cart)


@router.put("/menu/{table_token}/cart/items/{line_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def update_table_cart_item(
    request: Request,
    table_token: str,
    line_id: str,
    body: TableCartItemUpdate,
    session: Session = Depends(get_session),
) -> dict:
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    if not _table_allows_shared_cart(table):
        raise HTTPException(status_code=400, detail="Shared cart is not available for this table")
    r = get_redis()
    if r is None:
        raise HTTPException(status_code=503, detail="Shared cart temporarily unavailable")

    cart = table_cart_svc.update_item(
        r,
        table.id,
        line_id,
        session_id=body.session_id.strip(),
        quantity=body.quantity,
        notes=body.notes,
    )
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart line not found or not owned by this session")
    _publish_cart_updated(table)
    return _cart_response(True, cart)


@router.delete("/menu/{table_token}/cart/items/{line_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def delete_table_cart_item(
    request: Request,
    table_token: str,
    line_id: str,
    session_id: str = Query(..., min_length=8, max_length=128),
    session: Session = Depends(get_session),
) -> dict:
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    if not _table_allows_shared_cart(table):
        raise HTTPException(status_code=400, detail="Shared cart is not available for this table")
    r = get_redis()
    if r is None:
        raise HTTPException(status_code=503, detail="Shared cart temporarily unavailable")

    cart = table_cart_svc.remove_item(
        r, table.id, line_id, session_id=session_id.strip()
    )
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart line not found or not owned by this session")
    _publish_cart_updated(table)
    return _cart_response(True, cart)


def _public_menu_payment_options(tenant: models.Tenant | None) -> dict:
    """Read-only payment labels for customer-facing display (#434)."""
    stripe_ok = bool(
        tenant
        and tenant.stripe_publishable_key
        and str(tenant.stripe_publishable_key).strip()
    )
    revolut_ok = bool(
        tenant
        and (
            (tenant.revolut_merchant_secret and tenant.revolut_merchant_secret.strip())
            or (settings.revolut_merchant_secret and settings.revolut_merchant_secret.strip())
        )
    )
    return {
        "cash": True,
        "card_terminal": True,
        "stripe": stripe_ok,
        "revolut": revolut_ok,
    }


def _resolve_table_active_order(
    session: Session,
    table: models.Table,
    session_id: str | None,
    *,
    include_paid: bool = False,
) -> models.Order | None:
    """Resolve the current order for a public table token (menu / customer display)."""
    active_order = None
    closed = {models.OrderStatus.cancelled}
    if not include_paid:
        closed.add(models.OrderStatus.paid)

    if table.active_order_id:
        shared_order = session.get(models.Order, table.active_order_id)
        if shared_order and shared_order.status not in closed:
            if include_paid or "[PAID:" not in (shared_order.notes or ""):
                active_order = shared_order

    if not active_order:
        _not_closed = ~models.Order.status.in_(list(closed))
        if session_id:
            potential_orders = session.exec(
                select(models.Order)
                .where(
                    models.Order.table_id == table.id,
                    models.Order.session_id == session_id,
                    models.Order.deleted_at.is_(None),
                    _not_closed,
                )
                .order_by(models.Order.created_at.desc())
            ).all()
        else:
            potential_orders = session.exec(
                select(models.Order)
                .where(
                    models.Order.table_id == table.id,
                    models.Order.deleted_at.is_(None),
                    _not_closed,
                )
                .order_by(models.Order.created_at.desc())
            ).all()

        for order in potential_orders:
            if include_paid or "[PAID:" not in (order.notes or ""):
                active_order = order
                break

    if not active_order and table.active_order_id:
        active_order = session.get(models.Order, table.active_order_id)
        if active_order and active_order.status == models.OrderStatus.cancelled:
            active_order = None
        elif (
            active_order
            and not include_paid
            and (
                active_order.status == models.OrderStatus.paid
                or "[PAID:" in (active_order.notes or "")
            )
        ):
            active_order = None

    return active_order


def _public_order_summary_dict(
    session: Session,
    order: models.Order,
    tenant: models.Tenant | None,
) -> dict:
    items = session.exec(
        select(models.OrderItem)
        .where(
            models.OrderItem.order_id == order.id,
            models.OrderItem.removed_by_customer == False,
        )
        .order_by(models.OrderItem.id.desc())
    ).all()
    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    computed_status = compute_order_status_from_items(all_items)
    if order.status == models.OrderStatus.paid or order.paid_at:
        status_value = models.OrderStatus.paid.value
    else:
        status_value = computed_status.value
    subtotal_cents = sum(item.price_cents * item.quantity for item in items)
    loyalty_discount = order_level_discount_cents(order)
    tip_amt = int(getattr(order, "tip_amount_cents", 0) or 0)
    floor_surcharge_cents = order_pay_svc.order_floor_surcharge_for_display(session, order)
    floor_surcharge_percent = order_pay_svc.order_floor_surcharge_percent_for_display(session, order)
    total_cents = order_pay_svc.order_due_cents(session, order, include_tip=True)
    return {
        "id": order.id,
        "status": status_value,
        "notes": order.notes,
        "session_id": order.session_id,
        "customer_name": order.customer_name,
        "invoice_email": getattr(order, "invoice_email", None),
        "created_at": order.created_at.isoformat(),
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "payment_method": order.payment_method,
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": item.quantity,
                "price_cents": item.price_cents,
                "notes": item.notes,
                "customization_answers": getattr(item, "customization_answers", None) or None,
                "customization_summary": getattr(item, "customization_summary", None) or None,
                "line_modifiers": getattr(item, "line_modifiers", None) or None,
                "line_modifiers_summary": getattr(item, "line_modifiers_summary", None) or None,
                "status": item.status.value if hasattr(item.status, "value") else str(item.status),
                "tax_rate_percent": getattr(item, "tax_rate_percent", None),
                "tax_amount_cents": getattr(item, "tax_amount_cents", None),
            }
            for item in items
        ],
        "subtotal_cents": subtotal_cents,
        "loyalty_discount_cents": loyalty_discount,
        "floor_surcharge_cents": floor_surcharge_cents,
        "floor_surcharge_percent": floor_surcharge_percent if floor_surcharge_cents else None,
        "tip_amount_cents": tip_amt if tip_amt else None,
        "total_cents": total_cents,
        "payment_options": _public_menu_payment_options(tenant),
    }


@router.get("/menu/{table_token}/order")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def get_current_order(
    request: Request,
    table_token: str,
    session_id: str | None = Query(None, description="Session identifier for order isolation"),
    for_display: bool = Query(
        False,
        description="When true, include paid active order for customer display (#434)",
    ),
    session: Session = Depends(get_session),
) -> dict:
    """Public endpoint - get current active order for a table (if any)."""
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    active_order = _resolve_table_active_order(
        session, table, session_id, include_paid=for_display
    )

    if not active_order:
        tenant = session.get(models.Tenant, table.tenant_id) if table.tenant_id else None
        return JSONResponse(
            content={
                "order": None,
                "payment_options": _public_menu_payment_options(tenant),
            }
        )

    tenant = session.get(models.Tenant, active_order.tenant_id)
    payload = {"order": _public_order_summary_dict(session, active_order, tenant)}
    return JSONResponse(content=payload)


class InvoiceEmailBody(_BaseModel):
    email: str = Field(..., min_length=3, max_length=255)


@router.post("/menu/{table_token}/order/invoice-email")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute",
    key_func=_rate_limit_key,
)
def set_order_invoice_email(
    request: Request,
    response: Response,
    table_token: str,
    body: InvoiceEmailBody,
    session: Session = Depends(get_session),
) -> dict:
    """Public: guest enters email on customer display for invoice / receipt (#434)."""
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    active_order = _resolve_table_active_order(
        session, table, None, include_paid=True
    )
    if not active_order:
        raise HTTPException(status_code=404, detail="No active order")
    if active_order.status == models.OrderStatus.cancelled:
        raise HTTPException(status_code=400, detail="Order is cancelled")

    try:
        email = normalize_email_address(body.email)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid email address")

    active_order.invoice_email = email
    session.add(active_order)
    session.commit()
    session.refresh(active_order)

    publish_order_update(
        active_order.tenant_id,
        {
            "type": "invoice_email_set",
            "order_id": active_order.id,
            "table_id": table.id,
        },
        table_id=table.id,
    )
    return {"ok": True, "invoice_email": email, "order_id": active_order.id}


def _menu_order_history_session_scope(session_id: str):
    """Orders where this browser session contributed items (shared table model)."""
    sid = session_id.strip()
    return or_(
        models.Order.session_id == sid,
        exists(
            select(models.OrderItem.id).where(
                models.OrderItem.order_id == models.Order.id,
                models.OrderItem.added_by_session == sid,
                models.OrderItem.removed_by_customer == False,
            )
        ),
    )


def _menu_order_history_items_for_viewer(
    session: Session,
    order: models.Order,
    session_id: str,
    customer: models.Customer | None,
) -> list[models.OrderItem]:
    items = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.order_id == order.id,
            models.OrderItem.removed_by_customer == False,
        )
    ).all()
    if customer and order.customer_id == customer.id:
        return items
    sid = session_id.strip()
    scoped = [
        item
        for item in items
        if item.added_by_session == sid or (item.added_by_session is None and order.session_id == sid)
    ]
    return scoped


@router.get("/menu/{table_token}/order-history")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def get_table_order_history(
    request: Request,
    table_token: str,
    session_id: str = Query(..., min_length=8, max_length=128),
    limit: int = Query(10, ge=1, le=50),
    customer: Annotated[
        models.Customer | None, Depends(security.get_current_customer_optional)
    ] = None,
    session: Session = Depends(get_session),
) -> list[dict]:
    """Public endpoint — paid/completed orders scoped to session or logged-in customer (#350)."""
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    sid = session_id.strip()
    session_scope = _menu_order_history_session_scope(sid)
    if customer:
        scope_filter = or_(
            models.Order.customer_id == customer.id,
            session_scope,
        )
        base_filters = [
            models.Order.tenant_id == table.tenant_id,
            models.Order.deleted_at.is_(None),
            models.Order.status.in_([models.OrderStatus.paid, models.OrderStatus.completed]),
            scope_filter,
        ]
    else:
        base_filters = [
            models.Order.table_id == table.id,
            models.Order.deleted_at.is_(None),
            models.Order.status.in_([models.OrderStatus.paid, models.OrderStatus.completed]),
            session_scope,
        ]

    orders = session.exec(
        select(models.Order)
        .where(*base_filters)
        .order_by(models.Order.created_at.desc())
        .limit(limit)
    ).all()

    result = []
    for order in orders:
        items = _menu_order_history_items_for_viewer(session, order, sid, customer)
        if not items:
            continue
        total_cents = sum(item.price_cents * item.quantity for item in items)
        result.append({
            "id": order.id,
            "status": order.status.value,
            "created_at": order.created_at.isoformat(),
            "paid_at": order.paid_at.isoformat() if order.paid_at else None,
            "items": [
                {
                    "id": item.id,
                    "product_name": item.product_name,
                    "quantity": item.quantity,
                    "price_cents": item.price_cents,
                    "customization_answers": getattr(item, "customization_answers", None) or None,
                    "customization_summary": getattr(item, "customization_summary", None) or None,
                    "line_modifiers": getattr(item, "line_modifiers", None) or None,
                    "line_modifiers_summary": getattr(item, "line_modifiers_summary", None) or None,
                }
                for item in items
            ],
            "total_cents": total_cents,
        })
    return JSONResponse(content=result)


@router.post("/menu/{table_token}/order")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def create_order(
    table_token: str,
    order_data: models.OrderCreate,
    request: Request,
    customer: Annotated[
        models.Customer | None, Depends(security.get_current_customer_optional)
    ] = None,
    session: Session = Depends(get_session),
) -> dict:
    """Public endpoint - add items to the table's shared order."""
    PIN_MAX_ATTEMPTS, PIN_ATTEMPT_WINDOW_SECONDS, PIN_LOCKOUT_SECONDS = _pin_limits()
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    if not order_data.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")

    # Get tenant for location verification
    tenant = session.get(models.Tenant, table.tenant_id)

    # ============ TABLE ACTIVATION & PIN VALIDATION ============
    # Staff edit / Open menu: valid staff_access skips PIN and may order even if the table
    # session was closed (common after join / expand). Guests still need an active table.
    staff_skip_pin = bool(
        order_data.staff_access and _verify_staff_menu_token(table_token, order_data.staff_access)
    )
    if not table.is_active and not staff_skip_pin and not _is_take_away_table(table):
        raise HTTPException(
            status_code=403,
            detail="Table is not accepting orders. Please ask staff to activate the table.",
        )

    if staff_skip_pin and not table.is_active:
        import secrets

        table.is_active = True
        if not (table.order_pin or "").strip():
            table.order_pin = str(secrets.randbelow(9000) + 1000)
        if table.activated_at is None:
            table.activated_at = datetime.now(timezone.utc)
        session.add(table)
        session.flush()

    # Validate PIN (with rate limiting). Skip for take-away/home ordering tables or valid staff_access.
    if not _is_take_away_table(table) and not staff_skip_pin:
        redis_conn = get_redis()
        attempts_key = None
        lock_key = None
        if redis_conn:
            client_key = get_pin_client_key(request, order_data.session_id)
            attempts_key = f"pin_attempts:{table_token}:{client_key}"
            lock_key = f"pin_lock:{table_token}:{client_key}"
            lock_ttl = redis_conn.ttl(lock_key)
            if lock_ttl and lock_ttl > 0:
                raise HTTPException(
                    status_code=429,
                    detail=f"Too many PIN attempts. Try again in {lock_ttl} seconds."
                )
        else:
            logger.warning(
                "Redis is unavailable -- PIN rate limiting is disabled. "
                "Brute-force protection will not work until Redis is restored."
            )

        if not order_data.pin:
            raise HTTPException(
                status_code=403,
                detail="PIN required. Please enter the table PIN to place an order."
            )

        if order_data.pin != table.order_pin:
            if redis_conn and attempts_key and lock_key:
                attempts = redis_conn.incr(attempts_key)
                if attempts == 1:
                    redis_conn.expire(attempts_key, PIN_ATTEMPT_WINDOW_SECONDS)
                if attempts >= PIN_MAX_ATTEMPTS:
                    redis_conn.setex(lock_key, PIN_LOCKOUT_SECONDS, "1")
                    redis_conn.delete(attempts_key)
                    raise HTTPException(
                        status_code=429,
                        detail=f"Too many PIN attempts. Try again in {PIN_LOCKOUT_SECONDS} seconds."
                    )
            raise HTTPException(
                status_code=403,
                detail="Invalid PIN. Please check the PIN displayed at your table."
            )

        if redis_conn and attempts_key and lock_key:
            redis_conn.delete(attempts_key)
            redis_conn.delete(lock_key)

    # ============ GET OR CREATE SHARED ORDER ============
    # Order is created when table is activated only as a slot; we create it on first item add.
    # If no active order yet, we will create one below (requires at least one item).
    order = None
    is_new_order = False
    if (
        staff_skip_pin
        and order_data.target_order_id is not None
        and int(order_data.target_order_id) > 0
    ):
        candidate = session.get(models.Order, int(order_data.target_order_id))
        if (
            candidate is None
            or candidate.deleted_at is not None
            or candidate.table_id != table.id
            or candidate.tenant_id != table.tenant_id
        ):
            raise HTTPException(
                status_code=404,
                detail="Target order not found for this table.",
            )
        if candidate.status in (models.OrderStatus.paid, models.OrderStatus.cancelled):
            raise HTTPException(
                status_code=400,
                detail="Cannot add items to a paid or cancelled order.",
            )
        order = candidate
        table.active_order_id = order.id
        session.add(table)
        session.flush()

    if order is None and table.active_order_id:
        order = session.get(models.Order, table.active_order_id)
        if order and order.status in (
            models.OrderStatus.paid,
            models.OrderStatus.cancelled,
        ):
            order = None  # Will create a new order below if we have items

    if order is None and staff_skip_pin:
        # Prefer the latest unpaid open/completed order on this table (staff edit after close).
        order = session.exec(
            select(models.Order)
            .where(
                models.Order.table_id == table.id,
                models.Order.tenant_id == table.tenant_id,
                models.Order.deleted_at.is_(None),
                models.Order.status.notin_(
                    [models.OrderStatus.paid, models.OrderStatus.cancelled]
                ),
            )
            .order_by(models.Order.id.desc())
        ).first()
        if order is not None:
            table.active_order_id = order.id
            session.add(table)
            session.flush()

    if order is None:
        # No order yet, or previous shared order was paid/cancelled: create new order only if customer is adding items
        if not order_data.items or len(order_data.items) == 0:
            raise HTTPException(
                status_code=400,
                detail="Add at least one product to place an order.",
            )
        new_order = models.Order(
            table_id=table.id,
            tenant_id=table.tenant_id,
            status=models.OrderStatus.pending,
            session_id=None,
        )
        session.add(new_order)
        session.flush()
        table.active_order_id = new_order.id
        session.add(table)
        session.flush()
        order = new_order
        is_new_order = True
    else:
        is_new_order = False

    logger.debug(
        "POST /menu/.../order table_id=%s name=%s active=%s order_id=%s new=%s",
        table.id,
        table.name,
        table.is_active,
        order.id,
        is_new_order,
    )

    # ============ LOCATION VERIFICATION ============
    location_flagged = False
    if tenant and tenant.location_check_enabled and tenant.latitude and tenant.longitude:
        if order_data.latitude is not None and order_data.longitude is not None:
            distance = haversine_distance(
                tenant.latitude, tenant.longitude,
                order_data.latitude, order_data.longitude
            )
            # Do not log customer GPS coordinates (CodeQL py/clear-text-logging-sensitive-data #3).
            logger.debug(
                "Location check: distance_m=%.0f radius_m=%s",
                distance,
                tenant.location_radius_meters,
            )

            if distance > tenant.location_radius_meters:
                location_flagged = True
                order.flagged_for_review = True
                order.flag_reason = f"Order placed from {distance:.0f}m away (limit: {tenant.location_radius_meters}m)"
                logger.debug("Order flagged for review: %s", order.flag_reason)
        else:
            logger.debug("Location check enabled but customer did not send coordinates")
    
    # Update customer name if provided (for display purposes)
    if order_data.customer_name and not order.customer_name:
        order.customer_name = order_data.customer_name

    # Link verified end-user customer when cookie present (#585); guests stay null.
    from app.customer_order_link import maybe_link_verified_customer

    maybe_link_verified_customer(order, customer)

    # Append notes if provided
    order_note = normalize_order_note(order_data.notes)
    if order_note:
        order.notes = f"{order.notes or ''}\n{order_note}".strip()

    # Add order items
    order_date = order.created_at.date() if order.created_at else date.today()
    for item in order_data.items:
        # Use source indicator if provided, otherwise try TenantProduct first, then legacy Product
        product_name = None
        price_cents = None
        cost_cents: int | None = None
        product_tax_id: int | None = None
        effective_product_id: int  # Must be Product.id (OrderItem.product_id FK references product.id)
        line_tenant_product: models.TenantProduct | None = None

        if item.source == "tenant_product":
            # Explicitly look up TenantProduct (menu sends TenantProduct.id as product_id)
            tenant_product = session.exec(
                select(models.TenantProduct).where(
                    models.TenantProduct.id == item.product_id,
                    models.TenantProduct.tenant_id == table.tenant_id
                )
            ).first()
            if not tenant_product:
                raise HTTPException(status_code=400, detail=f"TenantProduct {item.product_id} not found")
            line_tenant_product = tenant_product
            product_name = tenant_product.name
            price_cents = tenant_product.price_cents
            cost_cents = getattr(tenant_product, "cost_cents", None)
            product_tax_id = getattr(tenant_product, "tax_id", None)
            if tenant_product.product_id is not None:
                effective_product_id = tenant_product.product_id
            else:
                # TenantProduct not yet linked to Product (e.g. catalog-only) - create Product and link
                link_price = _price_cents_from_tenant_product_row(session, tenant_product)
                if link_price is None:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Menu item «{tenant_product.name}» has no selling price. "
                            "Set a price in the menu or link a supplier product with a price."
                        ),
                    )
                new_product = models.Product(
                    name=tenant_product.name,
                    price_cents=link_price,
                    cost_cents=cost_cents,
                    tenant_id=table.tenant_id,
                )
                session.add(new_product)
                session.flush()
                effective_product_id = new_product.id
                tenant_product.product_id = new_product.id
                if tenant_product.price_cents is None:
                    tenant_product.price_cents = link_price
                session.add(tenant_product)
                price_cents = link_price
        elif item.source == "product":
            # Explicitly look up legacy Product
            product = session.exec(
                select(models.Product).where(
                    models.Product.id == item.product_id,
                    models.Product.tenant_id == table.tenant_id,
                )
            ).first()
            if not product:
                raise HTTPException(status_code=400, detail=f"Product {item.product_id} not found")
            product_name = product.name
            price_cents = product.price_cents
            cost_cents = getattr(product, "cost_cents", None)
            product_tax_id = getattr(product, "tax_id", None)
            effective_product_id = product.id
        else:
            # No source specified - try TenantProduct first, then fallback to legacy Product
            tenant_product = session.exec(
                select(models.TenantProduct).where(
                    models.TenantProduct.id == item.product_id,
                    models.TenantProduct.tenant_id == table.tenant_id
                )
            ).first()

            if tenant_product:
                line_tenant_product = tenant_product
                product_name = tenant_product.name
                price_cents = tenant_product.price_cents
                cost_cents = getattr(tenant_product, "cost_cents", None)
                product_tax_id = getattr(tenant_product, "tax_id", None)
                if tenant_product.product_id is not None:
                    effective_product_id = tenant_product.product_id
                else:
                    link_price = _price_cents_from_tenant_product_row(session, tenant_product)
                    if link_price is None:
                        raise HTTPException(
                            status_code=400,
                            detail=(
                                f"Menu item «{tenant_product.name}» has no selling price. "
                                "Set a price in the menu or link a supplier product with a price."
                            ),
                        )
                    new_product = models.Product(
                        name=tenant_product.name,
                        price_cents=link_price,
                        cost_cents=cost_cents,
                        tenant_id=table.tenant_id,
                    )
                    session.add(new_product)
                    session.flush()
                    effective_product_id = new_product.id
                    tenant_product.product_id = new_product.id
                    if tenant_product.price_cents is None:
                        tenant_product.price_cents = link_price
                    session.add(tenant_product)
                    price_cents = link_price
            else:
                # Fallback to legacy Product table
                product = session.exec(
                    select(models.Product).where(
                        models.Product.id == item.product_id,
                        models.Product.tenant_id == table.tenant_id
                    )
                ).first()
                if not product:
                    raise HTTPException(status_code=400, detail=f"Product {item.product_id} not found")
                product_name = product.name
                price_cents = product.price_cents
                cost_cents = getattr(product, "cost_cents", None)
                product_tax_id = getattr(product, "tax_id", None)
                effective_product_id = product.id

        price_cents = _finalize_menu_order_line_price_cents(
            session,
            tenant_id=table.tenant_id,
            request_product_id=item.product_id,
            effective_product_id=effective_product_id,
            line_tenant_product=line_tenant_product,
            price_cents=price_cents,
            product_name=product_name,
        )

        # Validate customizations early so per-option price deltas adjust list price before promo (#451)
        raw_answers = item.customization_answers if hasattr(item, "customization_answers") else None
        item_answers, cust_summary, cust_delta_cents = validate_and_normalize_customization_answers(
            session, table.tenant_id, effective_product_id, raw_answers
        )
        if cust_delta_cents:
            price_cents = max(0, int(price_cents) + int(cust_delta_cents))

        # Apply eligible line promo (#322) — discount tax-inclusive list price, recompute tax
        product_category = None
        eff_product = session.get(models.Product, effective_product_id)
        if eff_product and eff_product.category:
            product_category = eff_product.category
        elif line_tenant_product is not None:
            catalog_item = session.get(models.ProductCatalog, line_tenant_product.catalog_id)
            if catalog_item and catalog_item.category:
                product_category = catalog_item.category
        promo_applied = promo_svc.resolve_line_price(
            session,
            tenant_id=table.tenant_id,
            list_price_cents=price_cents,
            product_category=product_category,
            channel=models.OrderChannel.table.value,
        )
        list_price_cents = promo_applied["list_price_cents"]
        unit_discount_cents = promo_applied["discount_cents"]
        promo_id = promo_applied["promo_id"]
        promo_snapshot = promo_applied["promo_snapshot"]
        price_cents = promo_applied["price_cents"]

        # Resolve tax for this line (product override or tenant default)
        effective_tax = _get_effective_tax(session, table.tenant_id, product_tax_id, order_date)
        tax_id = effective_tax.id if effective_tax else None
        tax_rate = effective_tax.rate_percent if effective_tax else 0
        line_tax_cents = _tax_amount_cents_inclusive(price_cents, item.quantity, tax_rate) if effective_tax else 0

        # Check if this product already exists in the order with same customization (only active, non-removed items)
        # Match by effective_product_id and same customization_answers so we merge only when preferences match
        raw_lm = getattr(item, "line_modifiers", None)
        norm_modifiers, lm_summary = validate_and_normalize_line_modifiers(raw_lm)
        existing_items = session.exec(
            select(models.OrderItem).where(
                models.OrderItem.order_id == order.id,
                models.OrderItem.product_id == effective_product_id,
                models.OrderItem.removed_by_customer == False,
                models.OrderItem.status != models.OrderItemStatus.delivered
            )
        ).all()
        existing_item = None
        item_note = normalize_order_note(item.notes)
        for ei in existing_items:
            ei_answers = ei.customization_answers or {}
            if (
                customization_dicts_equal(ei_answers, item_answers or {})
                and line_modifiers_equal(getattr(ei, "line_modifiers", None), norm_modifiers)
                and order_notes_equal(ei.notes, item_note)
                and (getattr(ei, "promo_id", None) == promo_id)
                and (getattr(ei, "price_cents", None) == price_cents)
            ):
                existing_item = ei
                break

        if existing_item:
            existing_item.quantity += item.quantity
            if location_flagged:
                existing_item.location_flagged = True
            # Recompute tax for new total quantity
            existing_item.tax_id = tax_id
            existing_item.tax_rate_percent = tax_rate if effective_tax else None
            existing_item.tax_amount_cents = _tax_amount_cents_inclusive(
                price_cents, existing_item.quantity, tax_rate
            ) if effective_tax else None
            session.add(existing_item)
        else:
            status_product = session.get(models.Product, effective_product_id)
            skip_kds = product_skips_kitchen(status_product)
            course_n, held_n = line_pacing_fields(
                tenant=tenant, product=status_product, skip_kitchen=skip_kds
            )
            order_item = models.OrderItem(
                order_id=order.id,
                product_id=effective_product_id,
                product_name=product_name,
                quantity=item.quantity,
                price_cents=price_cents,
                cost_cents=cost_cents,
                notes=item_note,
                customization_answers=item_answers if item_answers else None,
                customization_summary=cust_summary,
                line_modifiers=norm_modifiers,
                line_modifiers_summary=lm_summary,
                status=initial_order_item_status(status_product),
                course=course_n,
                held=held_n,
                added_by_session=order_data.session_id,
                location_flagged=location_flagged,
                tax_id=tax_id,
                tax_rate_percent=tax_rate if effective_tax else None,
                tax_amount_cents=line_tax_cents if effective_tax else None,
                list_price_cents=list_price_cents,
                discount_cents=unit_discount_cents,
                promo_id=promo_id,
                promo_snapshot=promo_snapshot,
            )
            session.add(order_item)
    
    # After adding items, recompute order status (paid orders may leave completed → paid if new work)
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order.id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    logger.debug("Recomputed order status from items: %s", order.status.value)
    
    session.commit()
    session.refresh(order)

    if is_new_order:
        from . import platform_activation as platform_activation_svc

        platform_activation_svc.claim_activation_event_best_effort(
            table.tenant_id, platform_activation_svc.EVENT_FIRST_ORDER
        )

    # Auto-deduct inventory if enabled for tenant
    tenant = session.get(models.Tenant, table.tenant_id)
    if tenant and getattr(tenant, "inventory_tracking_enabled", False):
        try:
            deduct_inventory_for_order(session, order, tenant)
            session.commit()
            logger.info(f"Inventory deducted for order #{order.id}")
        except Exception as e:
            # Log but don't fail the order - inventory can go negative
            logger.warning(f"Inventory deduction warning for order #{order.id}: {e}")

    # Publish to Redis for real-time updates
    publish_order_update(table.tenant_id, {
        "type": "new_order" if is_new_order else "items_added",
        "order_id": order.id,
        "table_name": table.name,
        "status": order.status.value,
        "created_at": order.created_at.isoformat()
    }, table_id=table.id)

    # Remove this device's draft cart lines after they were submitted to the shared order
    if order_data.session_id and _table_allows_shared_cart(table):
        table_cart_svc.remove_session_items(get_redis(), table.id, order_data.session_id.strip())
        _publish_cart_updated(table)

    return JSONResponse(content={
        "status": "created" if is_new_order else "updated",
        "order_id": order.id,
        "session_id": order.session_id,
        "customer_name": order.customer_name,
    })


# ============ PUBLIC: PAYMENT REQUEST & CALL WAITER ============


class PaymentRequest(_BaseModel):
    payment_method: str  # 'cash', 'card_terminal'
    message: str | None = None  # Optional message/observation from customer


@router.post("/menu/{table_token}/order/{order_id}/request-payment")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def request_payment(
    request: Request,
    table_token: str,
    order_id: int,
    payment_request: PaymentRequest,
    session: Session = Depends(get_session),
) -> dict:
    """
    Public endpoint - customer requests payment via cash or card terminal.
    Notifies staff via WebSocket so they can come to the table.
    """
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    if not table.is_active:
        raise HTTPException(status_code=403, detail="Table is not active.")

    order = session.get(models.Order, order_id)
    if not order or order.table_id != table.id:
        raise HTTPException(status_code=404, detail="Order not found for this table.")

    if order.status == models.OrderStatus.paid:
        raise HTTPException(status_code=400, detail="Order is already paid.")

    if order.bill_requested_at is None:
        order.bill_requested_at = datetime.now(timezone.utc)

    # Store the requested payment method on the order
    order.payment_method = payment_request.payment_method

    # Append customer message to notes if provided
    if payment_request.message:
        order.notes = f"{order.notes or ''}\n[CUSTOMER NOTE] {payment_request.message}".strip()

    session.commit()
    session.refresh(order)

    # Resolve assigned waiter (table-level, then floor-level fallback)
    effective_waiter_id = table.assigned_waiter_id
    effective_waiter_name = None
    if not effective_waiter_id and table.floor_id:
        floor = session.get(models.Floor, table.floor_id)
        if floor:
            effective_waiter_id = floor.default_waiter_id
    if effective_waiter_id:
        waiter = session.get(models.User, effective_waiter_id)
        if waiter:
            effective_waiter_name = waiter.full_name or waiter.email

    # Notify staff via WebSocket
    publish_order_update(table.tenant_id, {
        "type": "payment_requested",
        "order_id": order.id,
        "table_name": table.name,
        "table_id": table.id,
        "payment_method": payment_request.payment_method,
        "message": payment_request.message,
        "assigned_waiter_id": effective_waiter_id,
        "assigned_waiter_name": effective_waiter_name,
    }, table_id=table.id)

    return JSONResponse(content={
        "status": "payment_requested",
        "order_id": order.id,
        "payment_method": payment_request.payment_method,
    })


class CallWaiterRequest(_BaseModel):
    message: str | None = None  # Optional message/reason


@router.post("/menu/{table_token}/call-waiter")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def call_waiter(
    request: Request,
    table_token: str,
    waiter_request: CallWaiterRequest,
    session: Session = Depends(get_session),
) -> dict:
    """
    Public endpoint - customer requests a waiter to come to the table.
    Sends a real-time notification to staff via WebSocket.
    """
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    if not table.is_active:
        raise HTTPException(status_code=403, detail="Table is not active.")

    # Resolve assigned waiter (table-level, then floor-level fallback)
    effective_waiter_id = table.assigned_waiter_id
    effective_waiter_name = None
    if not effective_waiter_id and table.floor_id:
        floor = session.get(models.Floor, table.floor_id)
        if floor:
            effective_waiter_id = floor.default_waiter_id
    if effective_waiter_id:
        waiter = session.get(models.User, effective_waiter_id)
        if waiter:
            effective_waiter_name = waiter.full_name or waiter.email

    # Notify staff via WebSocket
    publish_order_update(table.tenant_id, {
        "type": "call_waiter",
        "table_name": table.name,
        "table_id": table.id,
        "message": waiter_request.message,
        "assigned_waiter_id": effective_waiter_id,
        "assigned_waiter_name": effective_waiter_name,
    }, table_id=table.id)

    return JSONResponse(content={
        "status": "waiter_called",
        "table_name": table.name,
    })

