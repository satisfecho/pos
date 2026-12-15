"""
Attach curated Wikimedia Commons stand-in images to demo products (tenant 1).

Copies files from back/seed-assets/demo-product-images/ into
uploads/{tenant_id}/products/ and sets Product.image_filename.
Idempotent: refreshes the same demo-* filenames when the pack changes.

Does not overwrite products that already have a non-demo image filename
(unless FORCE=1).

Usage:
  docker compose exec back python -m app.seeds.seed_demo_product_images
  FORCE=1 docker compose exec back python -m app.seeds.seed_demo_product_images
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from sqlmodel import Session, select

from app.db import engine
from app.models import Product
from app.provider_images import UPLOADS_DIR
from app.seeds.seed_demo_products import DEMO_TENANT_ID

# Product name -> pack filename under seed-assets/demo-product-images/
DEMO_PRODUCT_IMAGES: dict[str, str] = {
    "Enchiladas": "enchiladas.jpg",
    "Chile Relleno": "chile-relleno.jpg",
    "Tacos de Carne Asada": "tacos-de-carne-asada.jpg",
    "Mole Poblano": "mole-poblano.jpg",
    "Pozole": "pozole.jpg",
    "Coca Cola": "coca-cola.jpg",
    "Coca Cola Zero": "coca-cola-zero.jpg",
    "Tecate Roja": "tecate-roja.jpg",
    "Tecate Light": "tecate-light.jpg",
    "Water": "water.jpg",
    "Coffee": "coffee.jpg",
    "Café americano": "cafe-americano.jpg",
}

PACK_DIR = Path(__file__).resolve().parents[2] / "seed-assets" / "demo-product-images"


def _stored_filename(pack_name: str) -> str:
    """Stable filename under uploads/{tenant}/products/."""
    return f"demo-{pack_name}"


def _is_demo_image(image_filename: str | None) -> bool:
    if not image_filename:
        return True
    fn = image_filename.replace("\\", "/").strip("/").split("/")[-1]
    return fn.startswith("demo-")


def run(tenant_id: int = DEMO_TENANT_ID, force: bool | None = None) -> dict[str, int]:
    if force is None:
        force = os.environ.get("FORCE", "").strip() in ("1", "true", "yes")

    if not PACK_DIR.is_dir():
        raise SystemExit(f"Missing image pack directory: {PACK_DIR}")

    dest_dir = UPLOADS_DIR / str(tenant_id) / "products"
    dest_dir.mkdir(parents=True, exist_ok=True)

    stats = {"updated": 0, "skipped": 0, "missing_product": 0, "missing_file": 0}

    with Session(engine) as session:
        products = {
            p.name: p
            for p in session.exec(
                select(Product).where(Product.tenant_id == tenant_id)
            ).all()
        }
        for name, pack_name in DEMO_PRODUCT_IMAGES.items():
            src = PACK_DIR / pack_name
            if not src.is_file():
                print(f"  missing pack file: {src}")
                stats["missing_file"] += 1
                continue
            product = products.get(name)
            if product is None:
                print(f"  product not found: {name!r}")
                stats["missing_product"] += 1
                continue
            if product.image_filename and not _is_demo_image(product.image_filename) and not force:
                print(f"  skip (custom image): {name!r} -> {product.image_filename}")
                stats["skipped"] += 1
                continue

            stored = _stored_filename(pack_name)
            dest = dest_dir / stored
            shutil.copyfile(src, dest)
            if product.image_filename != stored:
                product.image_filename = stored
                session.add(product)
            print(f"  set {name!r} -> {stored}")
            stats["updated"] += 1
        session.commit()

    print(
        f"seed_demo_product_images tenant={tenant_id}: "
        f"updated={stats['updated']} skipped={stats['skipped']} "
        f"missing_product={stats['missing_product']} missing_file={stats['missing_file']}"
    )
    return stats


if __name__ == "__main__":
    run()
