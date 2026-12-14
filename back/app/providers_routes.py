"""Staff providers CRUD + provider products (#632 / docs/0124 slice 9b).

Paths stay under ``/providers``. Permission-gated via ``CATALOG_READ`` /
``CATALOG_WRITE``. Behaviour matches the previous handlers in ``main.py``.
"""

from __future__ import annotations

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session, select

from . import models
from .db import get_session
from .permissions import Permission, require_permission
from .rate_limits import admin_user_limit

router = APIRouter()


def _catalog_normalized_name(name: str) -> str:
    """Normalize product name for catalog matching (staff personal-provider create)."""
    return " ".join(name.lower().strip().split())


@router.get("")
@admin_user_limit()
def list_providers(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
    active_only: bool = True,
) -> list[models.Provider]:
    """List product providers: global (tenant_id is null) and this tenant's personal providers."""
    query = select(models.Provider).where(
        (models.Provider.tenant_id.is_(None)) | (models.Provider.tenant_id == current_user.tenant_id)
    )
    if active_only:
        query = query.where(models.Provider.is_active == True)
    return session.exec(query.order_by(models.Provider.name)).all()


@router.get("/{provider_id}")
@admin_user_limit()
def get_provider(
    request: Request,
    response: Response,
    provider_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
) -> models.Provider:
    """Get a specific provider (global or owned by current tenant)."""
    provider = session.exec(
        select(models.Provider).where(models.Provider.id == provider_id)
    ).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider.tenant_id is not None and provider.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider


@router.post("")
@admin_user_limit()
def create_provider(
    request: Request,
    response: Response,
    body: models.ProviderCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_WRITE))],
    session: Session = Depends(get_session),
) -> models.Provider:
    """Create a personal provider for the current tenant (owner/admin). Name is unique per tenant."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    existing = session.exec(
        select(models.Provider).where(
            models.Provider.tenant_id == current_user.tenant_id,
            models.Provider.name == body.name,
        )
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="A provider with this name already exists")
    provider = models.Provider(
        tenant_id=current_user.tenant_id,
        name=body.name,
        url=body.url,
        full_company_name=body.full_company_name,
        address=body.address,
        tax_number=body.tax_number,
        phone=body.phone,
        email=body.email,
    )
    session.add(provider)
    session.commit()
    session.refresh(provider)
    return provider


@router.patch("/{provider_id}")
@admin_user_limit()
def update_personal_provider(
    request: Request,
    response: Response,
    provider_id: int,
    body: models.PersonalProviderUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_WRITE))],
    session: Session = Depends(get_session),
) -> models.Provider:
    """Update a tenant-owned (personal) provider. Global/catalog providers cannot be edited here."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    provider = session.exec(
        select(models.Provider).where(models.Provider.id == provider_id)
    ).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Catalog providers cannot be edited from restaurant settings",
        )
    if provider.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Provider not found")

    data = body.model_dump(exclude_unset=True)
    if "name" in data:
        new_name = (data["name"] or "").strip()
        if not new_name:
            raise HTTPException(status_code=422, detail="Name cannot be empty")
        if new_name != provider.name:
            existing = session.exec(
                select(models.Provider).where(
                    models.Provider.tenant_id == current_user.tenant_id,
                    models.Provider.name == new_name,
                    models.Provider.id != provider.id,
                )
            ).first()
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail="A provider with this name already exists",
                )
        provider.name = new_name
    str_fields = (
        "url",
        "full_company_name",
        "address",
        "tax_number",
        "phone",
        "email",
    )
    for key in str_fields:
        if key not in data:
            continue
        val = data[key]
        if val is None:
            setattr(provider, key, None)
        else:
            s = str(val).strip()
            setattr(provider, key, s or None)
    if "is_active" in data and data["is_active"] is not None:
        provider.is_active = bool(data["is_active"])

    session.add(provider)
    session.commit()
    session.refresh(provider)
    return provider


@router.get("/{provider_id}/products")
def list_provider_products(
    provider_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
) -> list[models.ProviderProduct]:
    """List all products from a specific provider (global or owned by current tenant)."""
    provider = session.exec(
        select(models.Provider).where(models.Provider.id == provider_id)
    ).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider.tenant_id is not None and provider.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Provider not found")

    return session.exec(
        select(models.ProviderProduct)
        .where(models.ProviderProduct.provider_id == provider_id)
        .order_by(models.ProviderProduct.name)
    ).all()


@router.post("/{provider_id}/products")
@admin_user_limit()
def create_provider_product_for_tenant(
    request: Request,
    provider_id: int,
    body: models.ProviderProductCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Create a product on a tenant-owned (personal) provider. Only allowed when provider.tenant_id == current tenant."""
    provider = session.exec(
        select(models.Provider).where(models.Provider.id == provider_id)
    ).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider.tenant_id is None or provider.tenant_id != current_user.tenant_id:
        raise HTTPException(
            status_code=403,
            detail="You can only add products to providers you created",
        )
    try:
        catalog_id = body.catalog_id
        if catalog_id is not None:
            catalog_item = session.get(models.ProductCatalog, catalog_id)
            if not catalog_item:
                raise HTTPException(status_code=404, detail="Catalog item not found")
            name = body.name or catalog_item.name
        else:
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
