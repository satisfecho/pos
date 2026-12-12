"""Tenant custom domain (BYOD) helpers: normalize hostname and resolve by Host (#570)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import urlparse

from sqlmodel import Session, select

if TYPE_CHECKING:
    from app import models

_HOSTNAME_MAX = 253
_LABEL_MAX = 63
# RFC-ish hostname: labels of alnum/hyphen, not starting/ending with hyphen
_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(?:\.(?!-)[a-z0-9-]{1,63}(?<!-))+$"
)

# Platform / infra hosts that must never be claimed as a restaurant custom domain
_RESERVED_EXACT = frozenset(
    {
        "localhost",
        "127.0.0.1",
        "0.0.0.0",
        "satisfecho.de",
        "www.satisfecho.de",
        "api.satisfecho.de",
    }
)
_RESERVED_SUFFIXES = (
    ".satisfecho.de",
    ".localhost",
    ".local",
    ".sslip.io",
    ".nip.io",
)


class CustomDomainError(ValueError):
    """Invalid or reserved custom domain."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def strip_host_port(raw: str) -> str:
    """Return hostname without port (IPv6 bracket form supported loosely)."""
    s = (raw or "").strip()
    if not s:
        return ""
    # Bracketed IPv6 with port: [::1]:443
    if s.startswith("["):
        end = s.find("]")
        if end != -1:
            return s[1:end].lower()
    # host:port (not IPv6)
    if s.count(":") == 1:
        host, _port = s.rsplit(":", 1)
        if _port.isdigit():
            return host.strip().lower()
    return s.lower()


def normalize_custom_domain(raw: str | None) -> str | None:
    """
    Normalize user or Host input to a bare hostname.

    - Accepts ``menu.example.com``, ``https://menu.example.com/path``, ``menu.example.com:443``
    - Lowercases, strips trailing dot, rejects empty / reserved / IP-like / invalid format
    - Empty / whitespace → None (clear)
    """
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise CustomDomainError("invalid_format", "custom_domain must be a hostname string")
    s = raw.replace("\x00", "").strip()
    if not s:
        return None

    # If it looks like a URL or path, take hostname
    if "://" in s or s.startswith("//") or "/" in s or "?" in s:
        candidate = s
        if candidate.startswith("//"):
            candidate = "https:" + candidate
        elif "://" not in candidate:
            candidate = "https://" + candidate
        parsed = urlparse(candidate)
        host = (parsed.hostname or "").strip().lower()
        if not host:
            raise CustomDomainError(
                "invalid_format",
                "custom_domain must be a hostname (e.g. menu.restaurant.com)",
            )
        s = host
    else:
        s = strip_host_port(s)

    s = s.rstrip(".").lower()
    if not s:
        return None

    if len(s) > _HOSTNAME_MAX:
        raise CustomDomainError("too_long", "custom_domain must be at most 253 characters")

    # Reject bare IPv4 / obvious IPs (BYOD is DNS hostnames)
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", s):
        raise CustomDomainError("invalid_format", "custom_domain must be a DNS hostname, not an IP")

    if s in _RESERVED_EXACT or any(s.endswith(suf) for suf in _RESERVED_SUFFIXES):
        raise CustomDomainError(
            "reserved",
            "custom_domain cannot be a platform or local hostname",
        )

    # Single-label hostnames (e.g. "intranet") are not useful for public BYOD
    if "." not in s:
        raise CustomDomainError(
            "invalid_format",
            "custom_domain must be a FQDN with at least one dot (e.g. menu.restaurant.com)",
        )

    if not _HOSTNAME_RE.match(s):
        raise CustomDomainError(
            "invalid_format",
            "custom_domain must be a valid hostname (letters, numbers, hyphens, dots)",
        )

    for label in s.split("."):
        if len(label) > _LABEL_MAX:
            raise CustomDomainError("invalid_format", "custom_domain label too long")

    return s


def is_platform_host(host: str | None) -> bool:
    """True when Host is the Satisfecho platform / local / shared-dev surface (no BYOD)."""
    h = strip_host_port(host or "")
    if not h:
        return True
    if h in _RESERVED_EXACT:
        return True
    if any(h.endswith(suf) for suf in _RESERVED_SUFFIXES):
        return True
    # Shared dev host patterns
    if h.startswith("pos-dev.") or "pos-dev" in h:
        return True
    return False


def resolve_tenant_by_host(session: Session, host: str | None) -> models.Tenant | None:
    """
    Resolve HTTP Host to a tenant via ``custom_domain``.

    Skips platform hosts and soft-deleted tenants. Returns None when no match.
    """
    from app import models

    if is_platform_host(host):
        return None
    try:
        norm = normalize_custom_domain(host)
    except CustomDomainError:
        return None
    if not norm:
        return None
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.custom_domain == norm)
    ).first()
    if tenant is None:
        return None
    if getattr(tenant, "soft_deleted_at", None) is not None:
        return None
    return tenant
