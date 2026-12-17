"""
Shared catalog image resolution for wine/beer/pizza seeds.

Prefer local files over live HTTP. External hosts (e.g. wineissocial) often 404;
re-seeding must not hammer the same dead URLs every run.

Modes (SEED_CATALOG_IMAGES):
  - unset / 1 / remote  - use local file if present, else download (default)
  - 0 / false / off / skip / local - never download; only reuse local files
"""

from __future__ import annotations

import json
import os
from io import BytesIO
from pathlib import Path
from uuid import uuid4

UPLOADS_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
SEED_ASSETS_DIR = Path(__file__).resolve().parent.parent.parent / "seed-assets" / "catalog-images"
MISS_CACHE_PATH = UPLOADS_DIR / ".catalog_image_url_misses.json"


def catalog_images_mode() -> str:
    raw = (os.environ.get("SEED_CATALOG_IMAGES") or "remote").strip().lower()
    if raw in ("0", "false", "off", "no", "skip", "local", "offline"):
        return "local"
    return "remote"


def _load_miss_cache() -> set[str]:
    if not MISS_CACHE_PATH.exists():
        return set()
    try:
        data = json.loads(MISS_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {str(u) for u in data}
        if isinstance(data, dict) and isinstance(data.get("urls"), list):
            return {str(u) for u in data["urls"]}
    except Exception:
        return set()
    return set()


def _save_miss_cache(urls: set[str]) -> None:
    MISS_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Cap growth so a bad host cannot grow this forever.
    ordered = sorted(urls)[-5000:]
    MISS_CACHE_PATH.write_text(
        json.dumps({"urls": ordered}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def remember_image_url_miss(image_url: str) -> None:
    if not image_url:
        return
    cache = _load_miss_cache()
    if image_url in cache:
        return
    cache.add(image_url)
    _save_miss_cache(cache)


def image_url_known_miss(image_url: str) -> bool:
    return bool(image_url) and image_url in _load_miss_cache()


def provider_products_dir(provider_token: str, uploads_dir: Path | None = None) -> Path:
    root = uploads_dir or UPLOADS_DIR
    return root / "providers" / provider_token / "products"


def find_local_catalog_image(
    *,
    provider_token: str,
    product_number: str | None = None,
    existing_filename: str | None = None,
    uploads_dir: Path | None = None,
) -> str | None:
    """Return a filename under the provider products dir if a local file already exists."""
    products_dir = provider_products_dir(provider_token, uploads_dir)
    if existing_filename:
        path = products_dir / existing_filename
        if path.is_file():
            return existing_filename

    if product_number:
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            name = f"{product_number}{ext}"
            if (products_dir / name).is_file():
                return name
        # Optional offline pack: back/seed-assets/catalog-images/{id}.jpg
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            src = SEED_ASSETS_DIR / f"{product_number}{ext}"
            if src.is_file():
                products_dir.mkdir(parents=True, exist_ok=True)
                dest_name = f"{product_number}{ext}"
                dest = products_dir / dest_name
                if not dest.exists():
                    dest.write_bytes(src.read_bytes())
                return dest_name
    return None


def download_and_store_image(
    image_url: str,
    provider_token: str,
    product_number: str | None = None,
    *,
    uploads_dir: Path | None = None,
) -> str | None:
    """Download image_url into the provider products dir. Records permanent 404s."""
    if not image_url:
        return None
    if image_url_known_miss(image_url):
        print(f"  Skip known-missing image URL: {image_url}")
        return None
    if catalog_images_mode() == "local":
        print("  Skip download (SEED_CATALOG_IMAGES=local)")
        return None

    try:
        import requests
        from PIL import Image
    except ImportError:
        print("  Error: requests/Pillow required for catalog image download")
        return None

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; POS-System/1.0; +https://github.com/satisfecho/pos)"
        }
        response = requests.get(image_url, headers=headers, timeout=30, stream=True)
        if response.status_code == 404:
            remember_image_url_miss(image_url)
            print(f"  Error downloading image from {image_url}: 404 (cached miss)")
            return None
        response.raise_for_status()

        content_type = response.headers.get("content-type", "")
        if not content_type.startswith("image/"):
            print(f"  Warning: {image_url} is not an image (content-type: {content_type})")
            return None

        image_data = response.content
        try:
            image = Image.open(BytesIO(image_data))
            if image.mode in ("RGBA", "LA", "P"):
                background = Image.new("RGB", image.size, (255, 255, 255))
                if image.mode == "P":
                    image = image.convert("RGBA")
                background.paste(
                    image, mask=image.split()[-1] if image.mode == "RGBA" else None
                )
                image = background
            elif image.mode not in ("RGB", "L"):
                image = image.convert("RGB")

            max_size = 1920
            if image.width > max_size or image.height > max_size:
                image.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)

            output = BytesIO()
            image.save(output, format="JPEG", quality=85, optimize=True)
            image_data = output.getvalue()
            ext = ".jpg"
        except Exception as e:
            print(f"  Warning: Could not optimize image: {e}")
            if image_url.endswith(".png"):
                ext = ".png"
            elif image_url.endswith(".webp"):
                ext = ".webp"
            else:
                ext = ".jpg"

        products_dir = provider_products_dir(provider_token, uploads_dir)
        products_dir.mkdir(parents=True, exist_ok=True)
        if product_number:
            filename = f"{product_number}{ext}"
            if (products_dir / filename).exists():
                filename = f"{product_number}_{uuid4().hex[:8]}{ext}"
        else:
            filename = f"{uuid4()}{ext}"

        (products_dir / filename).write_bytes(image_data)
        return filename
    except Exception as e:
        status = getattr(getattr(e, "response", None), "status_code", None)
        if status == 404:
            remember_image_url_miss(image_url)
        print(f"  Error downloading image from {image_url}: {e}")
        return None


def resolve_catalog_image(
    *,
    image_url: str | None,
    provider_token: str,
    product_number: str | None = None,
    existing_filename: str | None = None,
    uploads_dir: Path | None = None,
    product_label: str | None = None,
) -> str | None:
    """
    Prefer local file, then optional seed-assets pack, then HTTP download.
    """
    local = find_local_catalog_image(
        provider_token=provider_token,
        product_number=product_number,
        existing_filename=existing_filename,
        uploads_dir=uploads_dir,
    )
    if local:
        label = product_label or product_number or local
        print(f"  Reusing local image for {label}: {local}")
        return local

    if not image_url:
        return None

    label = product_label or product_number or image_url
    print(f"  Downloading image for {label}...", end=" ")
    filename = download_and_store_image(
        image_url,
        provider_token,
        product_number,
        uploads_dir=uploads_dir,
    )
    if filename:
        print(f"✓ Saved as {filename}")
    else:
        print("✗ Failed")
    return filename
