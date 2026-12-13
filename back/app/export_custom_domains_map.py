"""Export tenant custom_domain → public_menu_path lines for an optional HAProxy map (#570).

Usage (DB reachable)::

    python -m app.export_custom_domains_map
    python -m app.export_custom_domains_map --out /tmp/custom-domains.map

Stdout when ``--out`` is omitted. Soft-deleted tenants are skipped.
"""

from __future__ import annotations

import argparse
import sys

from sqlmodel import Session, select

from app.db import engine
from app import models
from app.tenant_public_slug import ensure_tenant_public_slug


def iter_map_lines(session: Session) -> list[str]:
    # Only verified ownership (#574); pending claims must not enter edge maps
    rows = session.exec(
        select(models.Tenant)
        .where(
            models.Tenant.custom_domain.is_not(None),
            models.Tenant.custom_domain_verified_at.is_not(None),
        )
        .order_by(models.Tenant.custom_domain)
    ).all()
    lines: list[str] = []
    for t in rows:
        if getattr(t, "soft_deleted_at", None) is not None:
            continue
        domain = (t.custom_domain or "").strip().lower()
        if not domain:
            continue
        ensure_tenant_public_slug(session, t)
        slug = (t.public_slug or "").strip() or str(t.id)
        # HAProxy map: key value (path for optional http-request redirect/rewrite)
        lines.append(f"{domain} /public-menu/{slug}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export BYOD custom-domain HAProxy map lines")
    parser.add_argument(
        "--out",
        metavar="PATH",
        help="Write map file (default: stdout)",
    )
    args = parser.parse_args(argv)

    with Session(engine) as session:
        lines = iter_map_lines(session)
        session.commit()

    text = "\n".join(lines) + ("\n" if lines else "")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Wrote {len(lines)} map line(s) to {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
