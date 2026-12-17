# Catalog seed images: offline-first (2026-12-15)

## Problem

Wine/beer/pizza catalog seeds downloaded product images from the public internet on every run. Hosts such as `cartas.wineissocial.com` often return **404**. That made seeds slow, noisy, and dependent on a third party that we do not control.

## Direction (agreed)

**Yes - keep seed image data local when possible.** Live download is a fallback, not the happy path.

| Layer | Role |
|-------|------|
| `back/uploads/providers/.../products/` | Runtime files already on the host (preferred reuse) |
| `back/seed-assets/catalog-images/{id}.jpg` | Optional offline pack (curated subset or host-side pack) |
| HTTP download | Only when mode is remote and no local file |
| `back/uploads/.catalog_image_url_misses.json` | Remember 404 URLs so re-seed does not retry them |

## Env

| `SEED_CATALOG_IMAGES` | Behaviour |
|-----------------------|-----------|
| `remote` (default) | Local / pack first, then download |
| `local` | Never download |

See `back/seed-assets/catalog-images/README.md` and `back/app/seeds/catalog_image_store.py`.

## What not to do

- Do not commit tens of thousands of full-resolution catalog images into git without a size plan.
- Do not treat a third-party CDN as part of deploy reliability.
- Prefer a **curated demo subset** in-repo, or a **host-side** pack synced outside git.

## Follow-ups

- Wire beer/pizza imports to the same helper (wine is done first).
- Optional: one-shot script to export existing `uploads/providers` images into `seed-assets` by product number.
