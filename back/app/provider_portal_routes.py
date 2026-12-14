"""Provider portal HTTP: /provider/me, catalog, products (#625 / docs/0124 slice 3).

Image upload `POST /provider/products/{id}/image` stays in `main.py` (shared
`optimize_image` / raster helpers). Paths and auth match the previous handlers.
"""

from __future__ import annotations

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from . import models, security
from .db import get_session
from .provider_images import provider_product_image_url

router = APIRouter()


def _catalog_normalized_name(name: str) -> str:
    """Normalize product name for catalog matching."""
    return " ".join(name.lower().strip().split())


@router.get("/me")
def provider_me(
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Return current provider info (for provider portal)."""
    _user, provider = current
    return {
        "id": provider.id,
        "name": provider.name,
        "token": provider.token,
        "url": provider.url,
        "is_active": provider.is_active,
        "full_company_name": provider.full_company_name,
        "address": provider.address,
        "tax_number": provider.tax_number,
        "phone": provider.phone,
        "email": provider.email,
        "bank_iban": provider.bank_iban,
        "bank_bic": provider.bank_bic,
        "bank_name": provider.bank_name,
        "bank_account_holder": provider.bank_account_holder,
    }


@router.put("/me")
def provider_update_me(
    body: models.ProviderUpdate,
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Update current provider company/contact details."""
    _user, provider = current
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(provider, k, v)
    session.add(provider)
    session.commit()
    session.refresh(provider)
    return {
        "id": provider.id,
        "name": provider.name,
        "token": provider.token,
        "url": provider.url,
        "is_active": provider.is_active,
        "full_company_name": provider.full_company_name,
        "address": provider.address,
        "tax_number": provider.tax_number,
        "phone": provider.phone,
        "email": provider.email,
        "bank_iban": provider.bank_iban,
        "bank_bic": provider.bank_bic,
        "bank_name": provider.bank_name,
        "bank_account_holder": provider.bank_account_holder,
    }


@router.get("/catalog")
def provider_list_catalog(
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
    search: str | None = None,
) -> list[dict]:
    """List catalog items (id, name, category) for linking provider products."""
    _user, _provider = current
    query = select(models.ProductCatalog).order_by(models.ProductCatalog.name)
    if search:
        term = f"%{search.lower()}%"
        query = query.where(models.ProductCatalog.name.ilike(term))
    items = session.exec(query.limit(200)).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "category": c.category,
            "subcategory": c.subcategory,
        }
        for c in items
    ]


@router.get("/products")
def provider_list_products(
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List all products for the current provider."""
    _user, provider = current
    products = session.exec(
        select(models.ProviderProduct)
        .where(models.ProviderProduct.provider_id == provider.id)
        .order_by(models.ProviderProduct.name)
    ).all()
    result = []
    for pp in products:
        catalog_item = session.get(models.ProductCatalog, pp.catalog_id)
        image_url = provider_product_image_url(provider.token, pp.image_filename)
        result.append(
            {
                "id": pp.id,
                "catalog_id": pp.catalog_id,
                "catalog_name": catalog_item.name if catalog_item else None,
                "name": pp.name,
                "price_cents": pp.price_cents,
                "availability": pp.availability,
                "image_url": image_url,
                "external_id": pp.external_id,
                "country": pp.country,
                "region": pp.region,
                "volume_ml": pp.volume_ml,
                "unit": pp.unit,
                "detailed_description": pp.detailed_description,
                "grape_variety": pp.grape_variety,
                "wine_style": pp.wine_style,
                "vintage": pp.vintage,
                "winery": pp.winery,
                "aromas": pp.aromas,
                "elaboration": pp.elaboration,
            }
        )
    return result


@router.post("/products")
def provider_create_product(
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    body: models.ProviderProductCreate,
    session: Session = Depends(get_session),
) -> dict:
    """Create a provider product; create new catalog item if catalog_id not provided."""
    _user, provider = current
    try:
        catalog_id = body.catalog_id
        if catalog_id is not None:
            catalog_item = session.get(models.ProductCatalog, catalog_id)
            if not catalog_item:
                raise HTTPException(status_code=404, detail="Catalog item not found")
            name = body.name or catalog_item.name
        else:
            # Create new catalog item
            normalized = _catalog_normalized_name(body.name)
            existing = session.exec(
                select(models.ProductCatalog).where(
                    models.ProductCatalog.normalized_name == normalized
                )
            ).first()
            if existing:
                catalog_item = existing
                name = body.name or catalog_item.name
            else:
                catalog_item = models.ProductCatalog(
                    name=body.name,
                    normalized_name=normalized,
                    category=body.category,
                    subcategory=body.subcategory,
                    description=body.description,
                    brand=body.brand,
                    barcode=body.barcode,
                )
                session.add(catalog_item)
                session.commit()
                session.refresh(catalog_item)
                name = body.name
            catalog_id = catalog_item.id
        external_id = body.external_id or f"pp-{provider.id}-{uuid4().hex[:12]}"
        pp = models.ProviderProduct(
            catalog_id=catalog_id,
            provider_id=provider.id,
            external_id=external_id,
            name=name,
            price_cents=body.price_cents,
            availability=body.availability,
            country=body.country,
            region=body.region,
            grape_variety=body.grape_variety,
            volume_ml=body.volume_ml,
            unit=body.unit,
            detailed_description=body.detailed_description,
            wine_style=body.wine_style,
            vintage=body.vintage,
            winery=body.winery,
            aromas=body.aromas,
            elaboration=body.elaboration,
        )
        session.add(pp)
        session.commit()
        session.refresh(pp)
        return pp.model_dump(mode="json")
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        session.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create product: {e!s}",
        ) from e


@router.put("/products/{product_id}")
def provider_update_product(
    product_id: int,
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    body: models.ProviderProductUpdate,
    session: Session = Depends(get_session),
) -> models.ProviderProduct:
    """Update a provider product (own products only)."""
    _user, provider = current
    pp = session.exec(
        select(models.ProviderProduct).where(
            models.ProviderProduct.id == product_id,
            models.ProviderProduct.provider_id == provider.id,
        )
    ).first()
    if not pp:
        raise HTTPException(status_code=404, detail="Product not found")
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(pp, k, v)
    session.add(pp)
    session.commit()
    session.refresh(pp)
    return pp


@router.delete("/products/{product_id}")
def provider_delete_product(
    product_id: int,
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a provider product (own products only)."""
    _user, provider = current
    pp = session.exec(
        select(models.ProviderProduct).where(
            models.ProviderProduct.id == product_id,
            models.ProviderProduct.provider_id == provider.id,
        )
    ).first()
    if not pp:
        raise HTTPException(status_code=404, detail="Product not found")
    session.delete(pp)
    session.commit()
    return {"status": "deleted", "id": product_id}
