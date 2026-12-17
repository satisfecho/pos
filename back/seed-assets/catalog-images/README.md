# Catalog image offline pack (optional)

Wine/beer/pizza seeds prefer **local files** before HTTP downloads.

## Lookup order

1. Existing file under `back/uploads/providers/<provider-token>/products/`
2. Files in this folder named `{product_number}.jpg` (or `.png` / `.webp`)
3. Live download (unless `SEED_CATALOG_IMAGES=local`)

## Why

External hosts (for example `cartas.wineissocial.com`) often return **404**. Re-seeding must not re-download the same dead URLs every run. Known 404s are remembered under `back/uploads/.catalog_image_url_misses.json` (gitignored with uploads).

## Building a pack

After a successful import on a machine that still has good images:

```bash
# Example: copy wine product images by product number into this folder
# then commit only a curated subset if the full set is too large for git.
```

Prefer a curated demo subset in git, or keep a host-side pack outside the repo, rather than downloading on every deploy/seed.

## Env

| Value | Meaning |
|-------|---------|
| `SEED_CATALOG_IMAGES=remote` (default) | Local first, then download |
| `SEED_CATALOG_IMAGES=local` | Never download; local/pack only |
