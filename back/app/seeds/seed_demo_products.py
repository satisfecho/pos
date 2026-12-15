"""
Seed default demo products for the demo restaurant (tenant 1) only.

Idempotent: creates only DEMO_PRODUCTS names that are missing for tenant 1;
does not delete or alter existing catalog/wine/beer/pizza rows on tenant 1.
No image filenames by default. Optional photos:
  python -m app.seeds.seed_demo_product_images
  (pack: back/seed-assets/demo-product-images/; docs/0128-demo-product-images.md).

Also runs an idempotent cleanup: removes seed-like DEMO_PRODUCTS rows from
non-demo tenants (name + price + category match seed defaults, no image).
Does not delete owner-created products that differ in price/category/image,
nor products still referenced by order items.

Usage:
  docker compose exec back python -m app.seeds.seed_demo_products
  cd back && python -m app.seeds.seed_demo_products
"""

from sqlalchemy import text
from sqlmodel import Session, col, select

from app.db import engine
from app.inventory_models import ProductRecipe
from app.models import (
    DeliveryCatalogMapping,
    OrderItem,
    Product,
    ProductQuestion,
    TenantProduct,
)

# Demo restaurant only (bootstrap / AGENTS.md). Never seed paying tenants.
DEMO_TENANT_ID = 1

# Default menu: name, price_cents, category, ingredients (optional)
DEMO_PRODUCTS = [
    # Main courses
    ("Enchiladas", 2000, "Main Course", "tortillas, chiles, protein, cheese, cream"),
    ("Chile Relleno", 1500, "Main Course", "poblano peppers, cheese, eggs, tomato sauce"),
    ("Tacos de Carne Asada", 1200, "Main Course", "beef, tortillas, onion, cilantro, salsa"),
    ("Mole Poblano", 1500, "Main Course", "chocolate, chiles, chicken, sesame, almonds"),
    ("Pozole", 1800, "Main Course", "hominy, pork or chicken, chiles, oregano"),
    # Beverages
    ("Coca Cola", 300, "Beverages", None),
    ("Coca Cola Zero", 300, "Beverages", None),
    ("Tecate Roja", 400, "Beverages", None),
    ("Tecate Light", 400, "Beverages", None),
    ("Water", 0, "Beverages", None),
    ("Coffee", 250, "Beverages", None),
    ("Café americano", 250, "Beverages", None),
]

DEMO_PRODUCT_NAMES = [name for name, *_ in DEMO_PRODUCTS]

# name -> (price_cents, category) for seed-fingerprint matching
DEMO_PRODUCT_FINGERPRINTS: dict[str, tuple[int, str]] = {
    name: (price_cents, category) for name, price_cents, category, _ in DEMO_PRODUCTS
}


def _seed_tenant_products(session, tenant_id: int) -> int:
    """Create missing demo products for tenant. Returns number created."""
    result = session.execute(
        text("SELECT name FROM product WHERE tenant_id = :tid"),
        {"tid": tenant_id},
    )
    existing_names = {row[0] for row in result.fetchall()}
    created = 0
    for name, price_cents, category, ingredients in DEMO_PRODUCTS:
        if name in existing_names:
            continue
        product = Product(
            tenant_id=tenant_id,
            name=name,
            price_cents=price_cents,
            category=category,
            ingredients=ingredients,
            image_filename=None,
            description=None,
        )
        session.add(product)
        created += 1
    return created


def _tenant_missing_demo_names(session, tenant_id: int) -> list[str]:
    """Return DEMO_PRODUCTS names not yet present for the tenant."""
    result = session.execute(
        text("SELECT name FROM product WHERE tenant_id = :tid"),
        {"tid": tenant_id},
    )
    existing_names = {row[0] for row in result.fetchall()}
    return [name for name in DEMO_PRODUCT_NAMES if name not in existing_names]


def is_seed_like_demo_product(
    name: str,
    price_cents: int,
    category: str | None,
    image_filename: str | None,
) -> bool:
    """True when the row matches a DEMO_PRODUCTS fingerprint (seed pollution)."""
    fp = DEMO_PRODUCT_FINGERPRINTS.get(name)
    if fp is None:
        return False
    seed_price, seed_category = fp
    if image_filename:
        return False
    if price_cents != seed_price:
        return False
    if (category or None) != seed_category:
        return False
    return True


def _clear_soft_product_refs(session: Session, tenant_id: int, product_ids: list[int]) -> None:
    """Unlink rows that reference product before delete (same idea as main.py)."""
    if not product_ids:
        return
    for tp in session.exec(
        select(TenantProduct).where(
            TenantProduct.tenant_id == tenant_id,
            col(TenantProduct.product_id).in_(product_ids),
        )
    ).all():
        session.delete(tp)
    for question in session.exec(
        select(ProductQuestion).where(
            ProductQuestion.tenant_id == tenant_id,
            col(ProductQuestion.product_id).in_(product_ids),
        )
    ).all():
        session.delete(question)
    for recipe in session.exec(
        select(ProductRecipe).where(
            ProductRecipe.tenant_id == tenant_id,
            col(ProductRecipe.product_id).in_(product_ids),
        )
    ).all():
        session.delete(recipe)
    for mapping in session.exec(
        select(DeliveryCatalogMapping).where(
            DeliveryCatalogMapping.tenant_id == tenant_id,
            col(DeliveryCatalogMapping.product_id).in_(product_ids),
        )
    ).all():
        mapping.product_id = None
        session.add(mapping)


def _product_ids_referenced_by_orders(session: Session, product_ids: list[int]) -> set[int]:
    if not product_ids:
        return set()
    rows = session.exec(
        select(OrderItem.product_id).where(col(OrderItem.product_id).in_(product_ids))
    ).all()
    return set(rows)


def cleanup_non_demo_seed_products(session: Session) -> dict:
    """
    Remove seed-like DEMO_PRODUCTS from tenants other than DEMO_TENANT_ID.

    Returns stats: deleted, skipped_order_refs, ambiguous_left, tenants_touched.
    Ambiguous = same DEMO name on a non-demo tenant but not seed-like (kept).
    """
    stats = {
        "deleted": 0,
        "skipped_order_refs": 0,
        "ambiguous_left": 0,
        "tenants_touched": 0,
    }
    products = session.exec(
        select(Product).where(
            Product.tenant_id != DEMO_TENANT_ID,
            col(Product.name).in_(DEMO_PRODUCT_NAMES),
        )
    ).all()
    if not products:
        return stats

    by_tenant: dict[int, list[Product]] = {}
    for product in products:
        by_tenant.setdefault(product.tenant_id, []).append(product)

    for tenant_id, tenant_products in by_tenant.items():
        to_delete: list[Product] = []
        for product in tenant_products:
            if is_seed_like_demo_product(
                product.name,
                product.price_cents,
                product.category,
                product.image_filename,
            ):
                to_delete.append(product)
            else:
                stats["ambiguous_left"] += 1

        if not to_delete:
            continue

        ids = [p.id for p in to_delete if p.id is not None]
        referenced = _product_ids_referenced_by_orders(session, ids)
        safe = [p for p in to_delete if p.id not in referenced]
        stats["skipped_order_refs"] += len(to_delete) - len(safe)
        if not safe:
            continue

        safe_ids = [p.id for p in safe if p.id is not None]
        _clear_soft_product_refs(session, tenant_id, safe_ids)
        for product in safe:
            session.delete(product)
        stats["deleted"] += len(safe)
        stats["tenants_touched"] += 1

    return stats


def seed_demo_tenant(session: Session) -> int:
    """
    Create missing DEMO_PRODUCTS for DEMO_TENANT_ID only.
    Returns number of products created (0 if tenant missing or already complete).
    """
    result = session.execute(
        text("SELECT id FROM tenant WHERE id = :tid"),
        {"tid": DEMO_TENANT_ID},
    )
    if result.fetchone() is None:
        return 0
    missing = _tenant_missing_demo_names(session, DEMO_TENANT_ID)
    if not missing:
        return 0
    return _seed_tenant_products(session, DEMO_TENANT_ID)


def run(*, cleanup: bool = True) -> None:
    with Session(engine) as session:
        result = session.execute(
            text("SELECT id FROM tenant WHERE id = :tid"),
            {"tid": DEMO_TENANT_ID},
        )
        if result.fetchone() is None:
            print(f"Demo tenant {DEMO_TENANT_ID} not found. Nothing to seed.")
        else:
            created = seed_demo_tenant(session)
            if created:
                session.commit()
                print(f"Tenant {DEMO_TENANT_ID}: created {created} demo products.")
            else:
                print(
                    f"Tenant {DEMO_TENANT_ID}: already has the full demo product set."
                )

        if cleanup:
            stats = cleanup_non_demo_seed_products(session)
            session.commit()
            if stats["deleted"] or stats["skipped_order_refs"] or stats["ambiguous_left"]:
                print(
                    "Cleanup non-demo seed pollution: "
                    f"deleted={stats['deleted']} "
                    f"skipped_order_refs={stats['skipped_order_refs']} "
                    f"ambiguous_left={stats['ambiguous_left']} "
                    f"tenants_touched={stats['tenants_touched']}"
                )
            else:
                print("Cleanup: no seed-like demo products on non-demo tenants.")

    print("Done.")


if __name__ == "__main__":
    run()
