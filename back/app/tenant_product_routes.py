"""Staff tenant-products CRUD (#632 / docs/0124 slice 9b).

Paths stay under ``/tenant-products``. Permission-gated via ``PRODUCT_READ`` /
``PRODUCT_WRITE``. Behaviour matches the previous handlers in ``main.py``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from . import inventory_models, models
from . import restaurant_groups as rg
from .db import get_session
from .permissions import Permission, require_permission
from .provider_images import provider_product_stored_image_path

router = APIRouter()


@router.get("")
def list_tenant_products(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_READ))],
    session: Session = Depends(get_session),
    active_only: bool = True,
) -> list[dict]:
    """List products selected by the tenant (restaurant). Includes group-shared catalog when enabled."""
    product_tenant_ids = rg.accessible_product_tenant_ids(session, current_user.tenant_id)
    query = select(models.TenantProduct).where(
        models.TenantProduct.tenant_id.in_(product_tenant_ids)
    )

    if active_only:
        query = query.where(models.TenantProduct.is_active == True)

    tenant_products = session.exec(query.order_by(models.TenantProduct.name)).all()

    result = []
    for tp in tenant_products:
        # Get catalog item info
        catalog_item = session.exec(
            select(models.ProductCatalog).where(
                models.ProductCatalog.id == tp.catalog_id
            )
        ).first()

        # Get provider product info if linked
        provider_info = None
        if tp.provider_product_id:
            provider_product = session.exec(
                select(models.ProviderProduct).where(
                    models.ProviderProduct.id == tp.provider_product_id
                )
            ).first()
            if provider_product:
                provider = session.exec(
                    select(models.Provider).where(
                        models.Provider.id == provider_product.provider_id
                    )
                ).first()
                if provider:
                    provider_info = {
                        "provider_id": provider.id,
                        "provider_name": provider.name,
                        "provider_price_cents": provider_product.price_cents,
                    }

        result.append(
            {
                "id": tp.id,
                "name": tp.name,
                "price_cents": tp.price_cents,
                "image_filename": tp.image_filename,
                "ingredients": tp.ingredients,
                "is_active": tp.is_active,
                "catalog_id": tp.catalog_id,
                "catalog_name": catalog_item.name if catalog_item else None,
                "provider_info": provider_info,
                "product_id": tp.product_id,  # For backward compatibility
                "available_from": tp.available_from.isoformat() if tp.available_from else None,
                "available_until": tp.available_until.isoformat() if tp.available_until else None,
                "tenant_id": tp.tenant_id,
                "is_shared": tp.tenant_id != current_user.tenant_id,
            }
        )

    return JSONResponse(content=result)


@router.post("")
def create_tenant_product(
    product_data: models.TenantProductCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> models.TenantProduct:
    """Add a product from catalog to tenant's menu.

    This creates BOTH:
    1. A Product entry (shows on /products page)
    2. A TenantProduct entry (links to catalog for metadata)
    """
    # Get catalog item
    catalog_item = session.exec(
        select(models.ProductCatalog).where(
            models.ProductCatalog.id == product_data.catalog_id
        )
    ).first()
    if not catalog_item:
        raise HTTPException(status_code=404, detail="Catalog item not found")

    # Get provider product for additional info if specified
    provider_product = None
    if product_data.provider_product_id:
        provider_product = session.exec(
            select(models.ProviderProduct).where(
                models.ProviderProduct.id == product_data.provider_product_id,
                models.ProviderProduct.catalog_id == product_data.catalog_id,
            )
        ).first()
        if not provider_product:
            raise HTTPException(
                status_code=404,
                detail="Provider product not found or doesn't match catalog",
            )

    # Use catalog name if name not provided
    product_name = product_data.name or catalog_item.name

    # Determine price
    price_cents = product_data.price_cents
    if price_cents is None and provider_product:
        price_cents = provider_product.price_cents
    if price_cents is None:
        raise HTTPException(status_code=400, detail="Price is required")
    # Cost: optional; default from provider price when adding from catalog
    cost_cents = product_data.cost_cents
    if cost_cents is None and provider_product and provider_product.price_cents is not None:
        cost_cents = provider_product.price_cents

    # Determine category and subcategory from catalog
    category = catalog_item.category
    subcategory = catalog_item.subcategory

    # Get image from provider product if available (only when file exists on disk)
    image_filename = None
    if provider_product and provider_product.image_filename:
        provider = session.exec(
            select(models.Provider).where(
                models.Provider.id == provider_product.provider_id
            )
        ).first()
        if provider:
            image_filename = provider_product_stored_image_path(
                provider.token, provider_product.image_filename
            )

    # 1. Create the actual Product (shows on /products page)
    product = models.Product(
        tenant_id=current_user.tenant_id,
        name=product_name,
        price_cents=price_cents,
        cost_cents=cost_cents,
        description=catalog_item.description,
        image_filename=image_filename,
        category=category,
        subcategory=subcategory,
        available_from=product_data.available_from,
        available_until=product_data.available_until,
    )
    session.add(product)
    session.commit()
    session.refresh(product)

    # 2. Create TenantProduct (links to catalog for metadata tracking)
    tenant_product = models.TenantProduct(
        tenant_id=current_user.tenant_id,
        catalog_id=product_data.catalog_id,
        provider_product_id=product_data.provider_product_id,
        product_id=product.id,  # Link to the actual Product
        name=product_name,
        price_cents=price_cents,
        cost_cents=cost_cents,
        available_from=product_data.available_from,
        available_until=product_data.available_until,
    )

    session.add(tenant_product)
    session.commit()
    session.refresh(tenant_product)

    # 3. Create or find inventory Supplier from Provider (if provider selected)
    inventory_supplier_id = None
    if provider_product:
        provider = session.exec(
            select(models.Provider).where(
                models.Provider.id == provider_product.provider_id
            )
        ).first()
        if provider:
            # Check if Supplier already exists for this provider+tenant
            existing_supplier = session.exec(
                select(inventory_models.Supplier).where(
                    inventory_models.Supplier.tenant_id == current_user.tenant_id,
                    inventory_models.Supplier.code == f"PROV-{provider.id}",
                    inventory_models.Supplier.is_deleted == False,
                )
            ).first()

            if existing_supplier:
                inventory_supplier_id = existing_supplier.id
            else:
                # Create new Supplier from Provider
                new_supplier = inventory_models.Supplier(
                    tenant_id=current_user.tenant_id,
                    name=provider.name,
                    code=f"PROV-{provider.id}",
                    notes=f"Auto-created from catalog provider: {provider.name}",
                )
                session.add(new_supplier)
                session.commit()
                session.refresh(new_supplier)
                inventory_supplier_id = new_supplier.id

    # 4. Create InventoryItem for this product (if inventory tracking enabled)
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if tenant:
        # Generate SKU from catalog info
        sku_base = catalog_item.name[:20].upper().replace(" ", "-").replace(".", "")
        sku = f"CAT-{catalog_item.id}-{sku_base}"

        # Check if InventoryItem already exists (by SKU)
        existing_item = session.exec(
            select(inventory_models.InventoryItem).where(
                inventory_models.InventoryItem.tenant_id == current_user.tenant_id,
                inventory_models.InventoryItem.sku == sku,
                inventory_models.InventoryItem.is_deleted == False,
            )
        ).first()

        if not existing_item:
            # Map catalog category to inventory category
            inv_category = "other"
            if category:
                cat_lower = category.lower()
                if (
                    "wine" in cat_lower
                    or "beverage" in cat_lower
                    or "drink" in cat_lower
                ):
                    inv_category = "beverages"
                elif (
                    "food" in cat_lower or "main" in cat_lower or "starter" in cat_lower
                ):
                    inv_category = "ingredients"

            # Create InventoryItem
            inventory_item = inventory_models.InventoryItem(
                tenant_id=current_user.tenant_id,
                sku=sku,
                name=product_name,
                description=catalog_item.description,
                unit="piece",  # Default to piece for catalog items
                category=inv_category,
                reorder_level=5,  # Default reorder level
                reorder_quantity=10,  # Default reorder quantity
                default_supplier_id=inventory_supplier_id,
                current_quantity=0,  # Start with 0 stock
                average_cost_cents=provider_product.price_cents
                if provider_product and provider_product.price_cents
                else 0,
            )
            session.add(inventory_item)
            session.commit()

    return tenant_product


@router.put("/{tenant_product_id}")
def update_tenant_product(
    tenant_product_id: int,
    product_update: models.TenantProductUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> models.TenantProduct:
    """Update a tenant product."""
    tenant_product = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.id == tenant_product_id,
            models.TenantProduct.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not tenant_product:
        raise HTTPException(status_code=404, detail="Tenant product not found")

    partial = product_update.model_dump(exclude_unset=True)
    if product_update.name is not None:
        tenant_product.name = product_update.name
    # DB column is NOT NULL; explicit JSON null must not clear the selling price.
    if "price_cents" in partial and partial["price_cents"] is not None:
        tenant_product.price_cents = partial["price_cents"]
    if product_update.cost_cents is not None:
        tenant_product.cost_cents = product_update.cost_cents
    if product_update.is_active is not None:
        tenant_product.is_active = product_update.is_active
    if product_update.tax_id is not None:
        if product_update.tax_id:
            tax = session.get(models.Tax, product_update.tax_id)
            if not tax or tax.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=400, detail="Invalid tax")
        tenant_product.tax_id = product_update.tax_id or None
    if product_update.available_from is not None:
        tenant_product.available_from = product_update.available_from
    if product_update.available_until is not None:
        tenant_product.available_until = product_update.available_until

    session.add(tenant_product)
    session.commit()
    session.refresh(tenant_product)
    return tenant_product


@router.delete("/{tenant_product_id}")
def delete_tenant_product(
    tenant_product_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a tenant product."""
    tenant_product = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.id == tenant_product_id,
            models.TenantProduct.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not tenant_product:
        raise HTTPException(status_code=404, detail="Tenant product not found")

    session.delete(tenant_product)
    session.commit()
    return {"status": "deleted", "id": tenant_product_id}
