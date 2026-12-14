"""Staff product catalog read APIs (#632 / docs/0124 slice 9b).

Paths stay under ``/catalog``. Permission-gated via ``CATALOG_READ``.
Behaviour matches the previous handlers in ``main.py``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from . import models
from .db import get_session
from .permissions import Permission, require_permission
from .provider_images import provider_product_image_url

router = APIRouter()


@router.get("")
async def list_catalog(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
    category: str | None = None,
    subcategory: str | None = None,
    search: str | None = None,
):
    """List products from catalog with price comparison across providers."""
    query = select(models.ProductCatalog)

    if category:
        query = query.where(models.ProductCatalog.category == category)
    if subcategory:
        query = query.where(models.ProductCatalog.subcategory == subcategory)
    if search:
        search_term = f"%{search.lower()}%"
        query = query.where(
            (models.ProductCatalog.name.ilike(search_term))
            | (models.ProductCatalog.description.ilike(search_term))
        )

    catalog_items = session.exec(query.order_by(models.ProductCatalog.name)).all()

    result = []
    for item in catalog_items:
        # Get all provider products for this catalog item
        provider_products = session.exec(
            select(models.ProviderProduct).where(
                models.ProviderProduct.catalog_id == item.id,
                models.ProviderProduct.availability == True,
            )
        ).all()

        # Get provider info
        providers_data = []
        for pp in provider_products:
            provider = session.exec(
                select(models.Provider).where(models.Provider.id == pp.provider_id)
            ).first()
            if provider:
                # Local images only; omit URL when file is missing (avoids catalog 404s)
                image_url = provider_product_image_url(provider.token, pp.image_filename)

                providers_data.append(
                    {
                        "provider_id": provider.id,
                        "provider_name": provider.name,
                        "provider_product_id": pp.id,
                        "price_cents": pp.price_cents,
                        "image_url": image_url,
                        "country": pp.country,
                        "region": pp.region,
                        "grape_variety": pp.grape_variety,
                        "volume_ml": pp.volume_ml,
                        "unit": pp.unit,
                        "detailed_description": pp.detailed_description,
                        "wine_style": pp.wine_style,
                        "vintage": pp.vintage,
                        "winery": pp.winery,
                        "aromas": pp.aromas,
                        "elaboration": pp.elaboration,
                    }
                )

        # Sort providers by price (lowest first)
        providers_data.sort(
            key=lambda x: x["price_cents"] if x["price_cents"] else float("inf")
        )

        # Get main image from first provider (if available)
        main_image_url = None
        if providers_data and providers_data[0].get("image_url"):
            main_image_url = providers_data[0]["image_url"]

        # Get origin (country/region) and detailed info from first provider - this is product-level info
        origin_country = None
        origin_region = None
        detailed_description = None
        wine_style = None
        vintage = None
        winery = None
        grape_variety = None
        aromas = None
        elaboration = None

        if providers_data:
            # Use first provider's data (most common case)
            origin_country = providers_data[0].get("country")
            origin_region = providers_data[0].get("region")
            detailed_description = providers_data[0].get("detailed_description")
            wine_style = providers_data[0].get("wine_style")
            vintage = providers_data[0].get("vintage")
            winery = providers_data[0].get("winery")
            grape_variety = providers_data[0].get("grape_variety")
            aromas = providers_data[0].get("aromas")
            elaboration = providers_data[0].get("elaboration")

        result.append(
            {
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "detailed_description": detailed_description,
                "category": item.category,
                "subcategory": item.subcategory,
                "barcode": item.barcode,
                "brand": item.brand,
                "image_url": main_image_url,
                "country": origin_country,
                "region": origin_region,
                "wine_style": wine_style,
                "vintage": vintage,
                "winery": winery,
                "grape_variety": grape_variety,
                "aromas": aromas,
                "elaboration": elaboration,
                "providers": providers_data,
                "min_price_cents": min(
                    [p["price_cents"] for p in providers_data if p["price_cents"]],
                    default=None,
                ),
                "max_price_cents": max(
                    [p["price_cents"] for p in providers_data if p["price_cents"]],
                    default=None,
                ),
            }
        )

    return JSONResponse(content=result)


@router.get("/categories")
async def get_catalog_categories(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get categories and subcategories: catalog + tenant custom + product-derived."""
    from .tenant_subcategories import tenant_categories_for_ui

    return JSONResponse(
        content=tenant_categories_for_ui(session, current_user.tenant_id)
    )


@router.get("/{catalog_id}")
async def get_catalog_item(
    request: Request,
    response: Response,
    catalog_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get a specific catalog item with price comparison."""
    catalog_item = session.exec(
        select(models.ProductCatalog).where(models.ProductCatalog.id == catalog_id)
    ).first()

    if not catalog_item:
        raise HTTPException(status_code=404, detail="Catalog item not found")

    # Get all provider products
    provider_products = session.exec(
        select(models.ProviderProduct).where(
            models.ProviderProduct.catalog_id == catalog_id,
            models.ProviderProduct.availability == True,
        )
    ).all()

    providers_data = []
    for pp in provider_products:
        provider = session.exec(
            select(models.Provider).where(models.Provider.id == pp.provider_id)
        ).first()
        if provider:
            # Local images only; omit URL when file is missing (avoids catalog 404s)
            image_url = provider_product_image_url(provider.token, pp.image_filename)

            providers_data.append(
                {
                    "provider_id": provider.id,
                    "provider_name": provider.name,
                    "price_cents": pp.price_cents,
                    "image_url": image_url,
                    "country": pp.country,
                    "region": pp.region,
                    "grape_variety": pp.grape_variety,
                    "volume_ml": pp.volume_ml,
                    "unit": pp.unit,
                }
            )

    providers_data.sort(
        key=lambda x: x["price_cents"] if x["price_cents"] else float("inf")
    )

    # Get main image from first provider (if available)
    main_image_url = None
    if providers_data and providers_data[0].get("image_url"):
        main_image_url = providers_data[0]["image_url"]

    # Get origin (country/region) and detailed info from first provider - this is product-level info
    origin_country = None
    origin_region = None
    detailed_description = None
    wine_style = None
    vintage = None
    winery = None
    grape_variety = None
    aromas = None
    elaboration = None

    if providers_data:
        origin_country = providers_data[0].get("country")
        origin_region = providers_data[0].get("region")
        detailed_description = providers_data[0].get("detailed_description")
        wine_style = providers_data[0].get("wine_style")
        vintage = providers_data[0].get("vintage")
        winery = providers_data[0].get("winery")
        grape_variety = providers_data[0].get("grape_variety")
        aromas = providers_data[0].get("aromas")
        elaboration = providers_data[0].get("elaboration")

    payload = {
        "id": catalog_item.id,
        "name": catalog_item.name,
        "description": catalog_item.description,
        "detailed_description": detailed_description,
        "category": catalog_item.category,
        "subcategory": catalog_item.subcategory,
        "barcode": catalog_item.barcode,
        "brand": catalog_item.brand,
        "image_url": main_image_url,
        "country": origin_country,
        "region": origin_region,
        "wine_style": wine_style,
        "vintage": vintage,
        "winery": winery,
        "grape_variety": grape_variety,
        "aromas": aromas,
        "elaboration": elaboration,
        "providers": providers_data,
        "min_price_cents": min(
            [p["price_cents"] for p in providers_data if p["price_cents"]], default=None
        ),
        "max_price_cents": max(
            [p["price_cents"] for p in providers_data if p["price_cents"]], default=None
        ),
    }
    return JSONResponse(content=payload)
