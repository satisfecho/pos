# Demo tenant products pack (tenant 1)

Full snapshot of **Demo Pizzeria** (tenant 1) products for local restore.

| File | Role |
|------|------|
| `products.json` | Product fields (name, price, category, subcategory, description, …) |
| `images/` | Copied product photos (tenant uploads and provider catalog images) |

## Export (save current tenant 1)

```bash
docker compose exec back python -m app.seeds.export_demo_tenant_products
```

## Restore

```bash
docker compose exec back python -m app.seeds.seed_demo_tenant_from_pack
FORCE=1 docker compose exec back python -m app.seeds.seed_demo_tenant_from_pack
```

Restore upserts by **name** on tenant 1. It does not delete products missing from the pack.

## Related

- Curated Commons drink/dish thumbs: `../demo-product-images/` (`seed_demo_product_images`)
- Minimal bootstrap names: `app.seeds.seed_demo_products`
- Docs: `docs/0128-demo-product-images.md`
