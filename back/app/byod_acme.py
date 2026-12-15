"""BYOD ACME helpers: verified-hostname gate for edge TLS automation (#594).

No private keys or ACME account material live here. Ops scripts call
``list_verified_hostnames`` / ``assert_hostname_issuable`` before certbot.
"""

from __future__ import annotations

import re
from typing import Iterable

from sqlmodel import Session, select

from app import models
from app.tenant_custom_domain import normalize_custom_domain

# Same shape as tenant_custom_domain hostname labels (fail closed on odd input).
_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(?:\.(?!-)[a-z0-9-]{1,63}(?<!-))+$"
)


class ByodAcmeError(ValueError):
    """Hostname rejected for ACME issue/renew."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def is_safe_acme_hostname(hostname: str) -> bool:
    """True if hostname is a bare FQDN suitable for certbot ``-d`` / PEM names."""
    h = (hostname or "").strip().lower().rstrip(".")
    if not h or not _HOSTNAME_RE.match(h):
        return False
    if ".." in h or "/" in h or "\\" in h or " " in h:
        return False
    return True


def pem_basename_for_hostname(hostname: str) -> str:
    """Return ``<hostname>.pem`` for HAProxy crt directory (no path separators)."""
    h = (hostname or "").strip().lower().rstrip(".")
    if not is_safe_acme_hostname(h):
        raise ByodAcmeError("invalid_hostname", f"Unsafe ACME hostname: {hostname!r}")
    return f"{h}.pem"


def cert_name_for_hostname(hostname: str) -> str:
    """Certbot ``--cert-name`` lineage distinct from platform satisfecho.de certs."""
    h = (hostname or "").strip().lower().rstrip(".")
    if not is_safe_acme_hostname(h):
        raise ByodAcmeError("invalid_hostname", f"Unsafe ACME hostname: {hostname!r}")
    # Prefix keeps customer lineages separate from the platform live name.
    return f"byod-{h}"


def list_verified_hostnames(session: Session) -> list[str]:
    """Return sorted verified custom domains (soft-deleted tenants skipped)."""
    rows = session.exec(
        select(models.Tenant)
        .where(
            models.Tenant.custom_domain.is_not(None),
            models.Tenant.custom_domain_verified_at.is_not(None),
        )
        .order_by(models.Tenant.custom_domain)
    ).all()
    out: list[str] = []
    seen: set[str] = set()
    for t in rows:
        if getattr(t, "soft_deleted_at", None) is not None:
            continue
        raw = (t.custom_domain or "").strip()
        try:
            domain = normalize_custom_domain(raw)
        except Exception:
            continue
        if not domain or not is_safe_acme_hostname(domain):
            continue
        if domain in seen:
            continue
        seen.add(domain)
        out.append(domain)
    return out


def assert_hostname_issuable(hostname: str, verified: Iterable[str]) -> str:
    """
    Fail closed unless ``hostname`` is in the verified set and looks safe.

    Returns the normalized hostname.
    """
    try:
        normalized = normalize_custom_domain(hostname)
    except Exception as exc:
        raise ByodAcmeError("invalid_hostname", str(exc)) from exc
    if not normalized or not is_safe_acme_hostname(normalized):
        raise ByodAcmeError("invalid_hostname", f"Unsafe ACME hostname: {hostname!r}")
    allowed = {h.strip().lower().rstrip(".") for h in verified if h and str(h).strip()}
    if normalized not in allowed:
        raise ByodAcmeError(
            "not_verified",
            f"Refuse ACME for unverified or unknown hostname: {normalized}",
        )
    return normalized
