# HAProxy maps (optional)

MVP BYOD (#570) resolves custom domains in the **app** (`GET /public/resolve-host` + front redirect on `/`). DNS that points at this edge already reaches the same front/API backends; no Host ACL is required in `haproxy.cfg` / `haproxy.prod.cfg`.

This folder is reserved for **optional** Host maps (e.g. edge rewrite of `/` → `/public-menu/{slug}`) generated from the DB, not hand-edited per restaurant in git.

Generate lines (on a host with DB access):

```bash
docker compose exec back python -m app.export_custom_domains_map
```

Do not commit live customer PEMs or private keys. TLS PEMs stay under `certbot/haproxy-certs/` (see `docs/0026-haproxy-ssl-amvara9.md` and `docs/0120-byod-custom-domain.md`).
