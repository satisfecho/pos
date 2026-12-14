"""Tenant custom domain (BYOD) helpers: normalize, ownership challenge, resolve (#570/#574)."""

from __future__ import annotations

import http.client
import ipaddress
import json
import logging
import re
import secrets
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Callable
from urllib.parse import urlparse

from sqlmodel import Session, select

if TYPE_CHECKING:
    from app import models

logger = logging.getLogger(__name__)

_HOSTNAME_MAX = 253
_LABEL_MAX = 63
_CHALLENGE_BYTES = 32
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

WELL_KNOWN_PATH = "/.well-known/satisfecho-domain-verification"
TXT_LABEL_PREFIX = "_satisfecho-domain"
_HTTP_CHALLENGE_TIMEOUT = 5.0
_HTTP_CHALLENGE_MAX_BODY = 4096
_HTTP_CHALLENGE_UA = "satisfecho-pos-byod/1"
# Extra blocked IPv4 (CGNAT / metadata-style) if ipaddress.is_global is too loose.
_BLOCKED_V4_NETS = (
    ipaddress.ip_network("100.64.0.0/10"),  # shared address space (CGNAT)
    ipaddress.ip_network("169.254.0.0/16"),  # link-local / cloud metadata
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


def is_custom_domain_verified(tenant: models.Tenant) -> bool:
    """True when the tenant has a custom domain and ownership was proven."""
    domain = (getattr(tenant, "custom_domain", None) or "").strip()
    if not domain:
        return False
    return getattr(tenant, "custom_domain_verified_at", None) is not None


def custom_domain_txt_name(hostname: str) -> str:
    """DNS TXT owner name for the ownership challenge."""
    return f"{TXT_LABEL_PREFIX}.{hostname.strip().lower().rstrip('.')}"


def new_challenge_token() -> str:
    return secrets.token_urlsafe(_CHALLENGE_BYTES)


def clear_custom_domain(tenant: models.Tenant) -> None:
    """Release custom_domain and ownership fields (clear setting or soft-delete)."""
    tenant.custom_domain = None
    tenant.custom_domain_challenge = None
    tenant.custom_domain_verified_at = None


def assign_custom_domain_pending(tenant: models.Tenant, hostname: str) -> None:
    """
    Store a pending custom domain claim with a fresh challenge.

    Re-saving the same hostname keeps the existing challenge and verified state.
    """
    norm = hostname.strip().lower().rstrip(".")
    current = (getattr(tenant, "custom_domain", None) or "").strip().lower()
    if current == norm and (getattr(tenant, "custom_domain_challenge", None) or "").strip():
        return
    tenant.custom_domain = norm
    tenant.custom_domain_challenge = new_challenge_token()
    tenant.custom_domain_verified_at = None


def custom_domain_status(tenant: models.Tenant) -> str:
    """Return ``none``, ``pending``, or ``verified`` for settings UX."""
    domain = (getattr(tenant, "custom_domain", None) or "").strip()
    if not domain:
        return "none"
    if getattr(tenant, "custom_domain_verified_at", None) is not None:
        return "verified"
    return "pending"


def lookup_tenant_for_well_known(
    session: Session, host: str | None
) -> models.Tenant | None:
    """Find tenant by Host for serving the HTTP challenge body (pending or verified)."""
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
    if not (getattr(tenant, "custom_domain_challenge", None) or "").strip():
        return None
    return tenant


def resolve_tenant_by_host(session: Session, host: str | None) -> models.Tenant | None:
    """
    Resolve HTTP Host to a tenant via ``custom_domain``.

    Skips platform hosts, soft-deleted tenants, and **unverified** claims (#574).
    Returns None when no match.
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
        select(models.Tenant).where(
            models.Tenant.custom_domain == norm,
            models.Tenant.custom_domain_verified_at.is_not(None),
        )
    ).first()
    if tenant is None:
        return None
    if getattr(tenant, "soft_deleted_at", None) is not None:
        return None
    return tenant


def _txt_records_contain_token(records: list[str], token: str) -> bool:
    needle = token.strip()
    if not needle:
        return False
    for raw in records:
        # Cloudflare DoH returns quoted TXT chunks; strip quotes and join
        cleaned = raw.strip().strip('"').replace('" "', "")
        if cleaned == needle or needle in cleaned.split():
            return True
        # Allow prefix form: satisfecho-domain-verification=<token>
        if cleaned.startswith("satisfecho-domain-verification="):
            if cleaned.split("=", 1)[1].strip() == needle:
                return True
    return False


def fetch_dns_txt_records(name: str, *, timeout: float = 5.0) -> list[str]:
    """
    Resolve TXT via Cloudflare DNS-over-HTTPS (no extra Python DNS dependency).
    Returns raw TXT strings (may include quotes). Empty on failure.
    """
    q = urllib.parse.urlencode({"name": name, "type": "TXT"})
    url = f"https://cloudflare-dns.com/dns-query?{q}"
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/dns-json", "User-Agent": "satisfecho-pos-byod/1"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        logger.info("BYOD DNS TXT lookup failed name=%s err=%s", name, exc)
        return []
    answers = payload.get("Answer") or []
    out: list[str] = []
    for ans in answers:
        if int(ans.get("type") or 0) != 16:
            continue
        data = ans.get("data")
        if isinstance(data, str):
            out.append(data)
    return out


def check_dns_txt_challenge(hostname: str, token: str) -> bool:
    """True when TXT at ``_satisfecho-domain.<hostname>`` contains the challenge token."""
    name = custom_domain_txt_name(hostname)
    records = fetch_dns_txt_records(name)
    return _txt_records_contain_token(records, token)


def is_public_ip(value: str) -> bool:
    """True when ``value`` is a globally routable unicast address (HTTP challenge may contact it)."""
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    if ip.is_unspecified or ip.is_loopback or ip.is_link_local or ip.is_multicast:
        return False
    if ip.is_private or ip.is_reserved or not ip.is_global:
        return False
    if ip.version == 4:
        for net in _BLOCKED_V4_NETS:
            if ip in net:
                return False
    return True


def resolve_public_destination_ips(
    hostname: str,
    *,
    resolver: Callable[..., list] | None = None,
) -> list[str]:
    """
    Resolve ``hostname`` and return unique public IPs.

    Returns empty if resolution fails or **any** address is non-public (loopback,
    RFC1918, link-local, unique-local, metadata-style, multicast, reserved).
    """
    host = (hostname or "").strip().lower().rstrip(".")
    if not host or not _HOSTNAME_RE.match(host):
        return []
    try:
        # Literal IPs must not be used as BYOD HTTP targets.
        ipaddress.ip_address(host)
        return []
    except ValueError:
        pass
    getaddr = resolver or socket.getaddrinfo
    try:
        infos = getaddr(host, None, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError, TimeoutError) as exc:
        logger.info("BYOD HTTP challenge DNS failed host=%s err=%s", host, type(exc).__name__)
        return []
    seen: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        addr = sockaddr[0]
        if addr in seen:
            continue
        seen.append(addr)
        if not is_public_ip(addr):
            logger.info(
                "BYOD HTTP challenge refused non-public destination host=%s",
                host,
            )
            return []
    return seen


def _http_get_well_known_at_ip(
    hostname: str,
    ip: str,
    *,
    use_tls: bool,
    timeout: float,
) -> str | None:
    """GET the well-known path only, pinned to ``ip``, no redirects, Host = hostname."""
    port = 443 if use_tls else 80
    conn: http.client.HTTPConnection | None = None
    try:
        if use_tls:
            # CodeQL py/insecure-protocol: default context still allows TLS 1.0/1.1.
            ctx = ssl.create_default_context()
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            sock = socket.create_connection((ip, port), timeout=timeout)
            ssock = ctx.wrap_socket(sock, server_hostname=hostname)
            conn = http.client.HTTPSConnection(hostname, port=port, timeout=timeout, context=ctx)
            conn.sock = ssock
        else:
            conn = http.client.HTTPConnection(ip, port=port, timeout=timeout)
        conn.request(
            "GET",
            WELL_KNOWN_PATH,
            headers={
                "Host": hostname,
                "User-Agent": _HTTP_CHALLENGE_UA,
                "Accept": "text/plain, */*;q=0.1",
                "Connection": "close",
            },
        )
        resp = conn.getresponse()
        status = int(resp.status)
        # Do not follow redirects (open redirect / SSRF hop).
        if status != 200:
            resp.read(_HTTP_CHALLENGE_MAX_BODY)
            return None
        raw = resp.read(_HTTP_CHALLENGE_MAX_BODY)
        return raw.decode("utf-8", errors="replace").strip() or None
    except (OSError, TimeoutError, ssl.SSLError, http.client.HTTPException, UnicodeError) as exc:
        logger.debug(
            "BYOD HTTP challenge fetch failed host=%s tls=%s err=%s",
            hostname,
            use_tls,
            type(exc).__name__,
        )
        return None
    finally:
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass


def fetch_http_challenge_body(hostname: str, *, timeout: float = _HTTP_CHALLENGE_TIMEOUT) -> str | None:
    """
    GET ``https://<host>/.well-known/satisfecho-domain-verification`` (HTTP fallback).

    Resolves DNS first and refuses non-public destinations. Connects to a resolved
    public IP with SNI/Host of the original hostname. Does not follow redirects.
    Does not log response bodies or challenge tokens.
    """
    host = (hostname or "").strip().lower().rstrip(".")
    if not host:
        return None
    ips = resolve_public_destination_ips(host)
    if not ips:
        return None
    for use_tls in (True, False):
        body = _http_get_well_known_at_ip(host, ips[0], use_tls=use_tls, timeout=timeout)
        if body:
            return body
    return None


def check_http_challenge(hostname: str, token: str) -> bool:
    body = fetch_http_challenge_body(hostname)
    if body is None:
        return False
    return body.strip() == token.strip()


def verify_custom_domain_ownership(
    tenant: models.Tenant,
    *,
    check_dns: Callable[[str, str], bool] | None = None,
    check_http: Callable[[str, str], bool] | None = None,
) -> tuple[bool, str]:
    """
    Attempt DNS TXT and/or HTTP well-known proof.

    Returns ``(ok, method)`` where method is ``dns``, ``http``, or ``failed``.
    On success sets ``custom_domain_verified_at``.
    """
    domain = (getattr(tenant, "custom_domain", None) or "").strip().lower()
    token = (getattr(tenant, "custom_domain_challenge", None) or "").strip()
    if not domain or not token:
        return False, "failed"
    if getattr(tenant, "custom_domain_verified_at", None) is not None:
        return True, "already"

    dns_fn = check_dns or check_dns_txt_challenge
    http_fn = check_http or check_http_challenge

    if dns_fn(domain, token):
        tenant.custom_domain_verified_at = datetime.now(timezone.utc)
        return True, "dns"
    if http_fn(domain, token):
        tenant.custom_domain_verified_at = datetime.now(timezone.utc)
        return True, "http"
    return False, "failed"
