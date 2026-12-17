"""
Export all products for demo tenant 1 into the local seed pack.

Writes:
  back/seed-assets/demo-tenant-products/products.json
  back/seed-assets/demo-tenant-products/images/{slug}.jpg

Copies image bytes from uploads/ (tenant products or providers/...).
Idempotent overwrite of the pack files.

Usage:
  docker compose exec back python -m app.seeds.export_demo_tenant_products
  TENANT_ID=1 docker compose exec back python -m app.seeds.export_demo_tenant_products
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from sqlmodel import Session, select

from app.db import engine
from app.models import Product
from app.provider_images import UPLOADS_DIR, product_stored_image_exists
from app.seeds.seed_demo_products import DEMO_TENANT_ID

PACK_DIR = Path(__file__).resolve().parents[2] / "seed-assets" / "demo-tenant-products"
IMAGES_DIR = PACK_DIR / "images"
MANIFEST_NAME = "products.json"


def _slug(name: str) -> str:
    s = name.strip().lower()
    s = s.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u")
    s = s.replace("ñ", "n").replace("ü", "u")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "product"


def _resolve_source_file(tenant_id: int, image_filename: str | None) -> Path | None:
    if not image_filename:
        return None
    if not product_stored_image_exists(tenant_id, image_filename):
        return None
    fn = image_filename.replace("\\", "/").strip("/")
    if fn.startswith("providers/"):
        return UPLOADS_DIR / fn
    return UPLOADS_DIR / str(tenant_id) / "products" / Path(fn).name


def run(tenant_id: int | None = None) -> dict[str, int]:
    if tenant_id is None:
        raw = os.environ.get("TENANT_ID", "").strip()
        tenant_id = int(raw) if raw.isdigit() else DEMO_TENANT_ID

    PACK_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    stats = {"products": 0, "images_copied": 0, "images_missing": 0}

    with Session(engine) as session:
        products = session.exec(
            select(Product)
            .where(Product.tenant_id == tenant_id)
            .order_by(Product.category, Product.name)
        ).all()

        rows: list[dict] = []
        used_slugs: set[str] = set()
        for product in products:
            base = _slug(product.name or f"product-{product.id}")
            slug = base
            n = 2
            while slug in used_slugs:
                slug = f"{base}-{n}"
                n += 1
            used_slugs.add(slug)

            image_pack_name: str | None = None
            src = _resolve_source_file(tenant_id, product.image_filename)
            if src and src.is_file():
                # Keep jpeg extension in pack for consistency when source is jpg/jpeg/png/webp
                ext = src.suffix.lower() if src.suffix else ".jpg"
                if ext not in (".jpg", ".jpeg", ".png", ".webp"):
                    ext = ".jpg"
                image_pack_name = f"{slug}{ext}"
                dest = IMAGES_DIR / image_pack_name
                shutil.copyfile(src, dest)
                stats["images_copied"] += 1
            elif product.image_filename:
                print(f"  missing image on disk: {product.name!r} -> {product.image_filename}")
                stats["images_missing"] += 1

            rows.append(
                {
                    "name": product.name,
                    "price_cents": product.price_cents,
                    "cost_cents": product.cost_cents,
                    "category": product.category,
                    "subcategory": product.subcategory,
                    "ingredients": product.ingredients,
                    "description": product.description,
                    "skip_kitchen": bool(product.skip_kitchen),
                    "course": int(product.course or 1),
                    "expected_prep_minutes": product.expected_prep_minutes,
                    "tax_id": product.tax_id,
                    "available_from": product.available_from,
                    "available_until": product.available_until,
                    "kitchen_station_id": product.kitchen_station_id,
                    "stock_alert_enabled": bool(product.stock_alert_enabled),
                    "stock_qty": product.stock_qty,
                    "stock_alert_level": product.stock_alert_level,
                    "image": image_pack_name,
                    "source_image_filename": product.image_filename,
                }
            )
            stats["products"] += 1
            print(f"  {product.name!r} image={image_pack_name or '-'}")

        manifest = {
            "tenant_id": tenant_id,
            "product_count": len(rows),
            "products": rows,
        }
        (PACK_DIR / MANIFEST_NAME).write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    # Drop stale image files not referenced by this export
    keep = {r["image"] for r in rows if r.get("image")}
    for path in IMAGES_DIR.iterdir():
        if path.is_file() and path.name not in keep:
            path.unlink()
            print(f"  removed stale pack image: {path.name}")

    print(
        f"export_demo_tenant_products tenant={tenant_id}: "
        f"products={stats['products']} images_copied={stats['images_copied']} "
        f"images_missing={stats['images_missing']} -> {PACK_DIR}"
    )
    return stats


if __name__ == "__main__":
    run()
