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

## Full tenant 1 pack

To save **all** current tenant 1 products (including pizzas, wine, subcategories, and images) into a restore pack:

```bash
docker compose exec back python -m app.seeds.export_demo_tenant_products
# restore later:
docker compose exec back python -m app.seeds.seed_demo_tenant_from_pack
```

Pack path: `back/seed-assets/demo-tenant-products/` (`products.json` + `images/`).

## Notes

- Cola and Tecate rows use **Commons photos of real cans/bottles** (trademarks remain with brand owners; see `CREDITS.md`).
- Demo tenant is **tenant 1** only. Non-demo tenants that still have seed-like Mexican demo rows (no image, same price/category) are removed by `seed_demo_products` cleanup. If a restaurant group shares products with tenant 1, those polluted rows can make `/products` look like photos are missing - re-run `python -m app.seeds.seed_demo_products`.
- Pizza/wine/beer **catalog** images stay on the offline-first path in `docs/0127-catalog-seed-images-offline.md`.
- Do not scrape random web photos; stick to Commons (or Unsplash/Pexels) with a credits file.
