"""List verified BYOD custom domains (one hostname per line) for ACME ops (#594).

Usage (DB reachable)::

    python -m app.list_verified_custom_domains
    python -m app.list_verified_custom_domains --json

Pending / unverified / soft-deleted tenants are omitted (fail closed).
"""

from __future__ import annotations

import argparse
import json
import sys

from sqlmodel import Session

from app.byod_acme import list_verified_hostnames
from app.db import engine


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="List verified tenant custom domains for ACME (fail closed)"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit a JSON array instead of one hostname per line",
    )
    args = parser.parse_args(argv)

    with Session(engine) as session:
        hosts = list_verified_hostnames(session)

    if args.json:
        sys.stdout.write(json.dumps(hosts, indent=2) + "\n")
    else:
        for h in hosts:
            sys.stdout.write(h + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
