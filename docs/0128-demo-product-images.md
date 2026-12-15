# Demo product images (tenant 1) - 2026-12-15

## Problem

Local `/products` for tenant 1 showed many demo Mexican dishes with no photo.
`seed_demo_products` intentionally sets `image_filename=None` so deploy works without assets.

## Approach

1. Curate **Wikimedia Commons** stand-in photos (Public domain / CC0 / CC BY / CC BY-SA).
2. Keep resized JPEGs in `back/seed-assets/demo-product-images/` with `CREDITS.md`.
3. Seed script copies them into `uploads/1/products/demo-*.jpg` and sets `Product.image_filename`.

## Run

```bash
docker compose exec back python -m app.seeds.seed_demo_product_images
# overwrite even if a non-demo filename is set:
FORCE=1 docker compose exec back python -m app.seeds.seed_demo_product_images
```

Credits and licence lines: `back/seed-assets/demo-product-images/CREDITS.md`.

## Notes

- Cola and Tecate rows use **generic** drink photos (not brand packaging).
- Pizza/wine/beer **catalog** images stay on the offline-first path in `docs/0127-catalog-seed-images-offline.md`.
- Do not scrape random web photos; stick to Commons (or Unsplash/Pexels) with a credits file.
