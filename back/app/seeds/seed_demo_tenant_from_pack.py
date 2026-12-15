"""
Restore demo tenant 1 products from the local seed pack.

Reads back/seed-assets/demo-tenant-products/products.json and images/.
Upserts by product name for tenant 1 (creates missing, updates fields + image).
Does not delete products that are absent from the pack.

Usage:
  docker compose exec back python -m app.seeds.seed_demo_tenant_from_pack
  FORCE=1 docker compose exec back python -m app.seeds.seed_demo_tenant_from_pack
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from sqlmodel import Session, select

from app.db import engine
from app.models import Product
from app.provider_images import UPLOADS_DIR
from app.seeds.seed_demo_products import DEMO_TENANT_ID

PACK_DIR = Path(__file__).resolve().parents[2] / "seed-assets" / "demo-tenant-products"
IMAGES_DIR = PACK_DIR / "images"
MANIFEST = PACK_DIR / "products.json"


def run(tenant_id: int = DEMO_TENANT_ID, force: bool | None = None) -> dict[str, int]:
    if force is None:
        force = os.environ.get("FORCE", "").strip() in ("1", "true", "yes")

    if not MANIFEST.is_file():
        raise SystemExit(f"Missing pack manifest: {MANIFEST}")

    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = data.get("products") or []
    dest_dir = UPLOADS_DIR / str(tenant_id) / "products"
    dest_dir.mkdir(parents=True, exist_ok=True)

    stats = {"created": 0, "updated": 0, "images": 0, "skipped": 0}

    with Session(engine) as session:
        by_name = {
            p.name: p
            for p in session.exec(select(Product).where(Product.tenant_id == tenant_id)).all()
        }
        for row in rows:
            name = (row.get("name") or "").strip()
            if not name:
                continue
            product = by_name.get(name)
            image_pack = row.get("image")
            stored_image: str | None = None
            if image_pack:
                src = IMAGES_DIR / image_pack
                if src.is_file():
                    stored_image = f"demo-pack-{Path(image_pack).name}"
                    shutil.copyfile(src, dest_dir / stored_image)
                    stats["images"] += 1
                else:
                    print(f"  missing pack image: {image_pack}")

            if product is None:
                product = Product(
                    tenant_id=tenant_id,
                    name=name,
                    price_cents=int(row.get("price_cents") or 0),
                    cost_cents=row.get("cost_cents"),
                    category=row.get("category"),
                    subcategory=row.get("subcategory"),
                    ingredients=row.get("ingredients"),
                    description=row.get("description"),
                    skip_kitchen=bool(row.get("skip_kitchen")),
                    course=int(row.get("course") or 1),
                    expected_prep_minutes=row.get("expected_prep_minutes"),
                    image_filename=stored_image,
                    stock_alert_enabled=bool(row.get("stock_alert_enabled")),
                    stock_qty=int(row.get("stock_qty") or 0),
                    stock_alert_level=int(row.get("stock_alert_level") or 0),
                )
                session.add(product)
                by_name[name] = product
                stats["created"] += 1
                print(f"  created {name!r}")
                continue

            # Update existing
            changed = False
            fields = (
                ("price_cents", int(row.get("price_cents") or 0)),
                ("cost_cents", row.get("cost_cents")),
                ("category", row.get("category")),
                ("subcategory", row.get("subcategory")),
                ("ingredients", row.get("ingredients")),
                ("description", row.get("description")),
                ("skip_kitchen", bool(row.get("skip_kitchen"))),
                ("course", int(row.get("course") or 1)),
                ("expected_prep_minutes", row.get("expected_prep_minutes")),
                ("stock_alert_enabled", bool(row.get("stock_alert_enabled"))),
                ("stock_qty", int(row.get("stock_qty") or 0)),
                ("stock_alert_level", int(row.get("stock_alert_level") or 0)),
            )
            for attr, value in fields:
                if getattr(product, attr) != value:
                    setattr(product, attr, value)
                    changed = True
            if stored_image and (force or not product.image_filename or str(product.image_filename).startswith("demo-")):
                if product.image_filename != stored_image:
                    product.image_filename = stored_image
                    changed = True
            if changed:
                session.add(product)
                stats["updated"] += 1
                print(f"  updated {name!r}")
            else:
                stats["skipped"] += 1

        session.commit()

    print(
        f"seed_demo_tenant_from_pack tenant={tenant_id}: "
        f"created={stats['created']} updated={stats['updated']} "
        f"images={stats['images']} skipped={stats['skipped']}"
    )
    return stats


if __name__ == "__main__":
    run()
