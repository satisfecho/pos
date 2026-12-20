"""First-touch signup attribution helpers (UTM / referrer / landing)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from sqlmodel import Session, col, select

from . import models

SIGNUP_SOURCE_CATEGORIES = frozenset(
    {"direct", "search", "social", "other", "unknown"}
)

_SEARCH_HOSTS = frozenset(
    {
        "google.com",
        "www.google.com",
        "bing.com",
        "www.bing.com",
        "duckduckgo.com",
        "www.duckduckgo.com",
        "brave.com",
        "search.brave.com",
    }
)

_SOCIAL_HOSTS = frozenset(
    {
        "x.com",
        "www.x.com",
        "twitter.com",
        "www.twitter.com",
        "t.co",
        "linkedin.com",
        "www.linkedin.com",
        "github.com",
        "www.github.com",
        "facebook.com",
        "www.facebook.com",
        "m.facebook.com",
        "instagram.com",
        "www.instagram.com",
        "tiktok.com",
        "www.tiktok.com",
        "whatsapp.com",
        "www.whatsapp.com",
        "wa.me",
    }
)

_VISIT_RETENTION_DAYS = 90
_MAX_HOST = 253
_MAX_UTM = 120
_MAX_PATH = 500
# Path prefixes whose next segment is a guest capability (table / member token).
_CAPABILITY_PATH_PREFIXES = ("/menu/", "/display/", "/loyalty/card/")


def normalize_referrer_host(raw: str | None) -> str | None:
    """Return a bare hostname (lowercase, no port) or None."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if "://" not in text:
        text = "https://" + text
    try:
        host = urlparse(text).hostname
    except Exception:
        return None
    if not host:
        return None
    host = host.lower().strip(".")
    if not host or host in ("localhost", "127.0.0.1"):
        return None
    return host[:_MAX_HOST]


def normalize_utm(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    return text[:_MAX_UTM]


def _redact_capability_path(path: str) -> str:
    """Drop guest capability segments from known public routes."""
    for prefix in _CAPABILITY_PATH_PREFIXES:
        if path.startswith(prefix) and len(path) > len(prefix):
            rest = path[len(prefix) :]
            slash = rest.find("/")
            suffix = rest[slash:] if slash >= 0 else ""
            return prefix[:-1] + suffix
    return path


def normalize_landing_path(raw: str | None) -> str | None:
    """Return a path-only landing value with query secrets and path tokens removed."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if text.startswith("http://") or text.startswith("https://"):
        try:
            parsed = urlparse(text)
            text = parsed.path or "/"
        except Exception:
            return None
    else:
        for sep in ("?", "#"):
            if sep in text:
                text = text.split(sep, 1)[0]
    if not text.startswith("/"):
        text = "/" + text
    text = _redact_capability_path(text)
    return text[:_MAX_PATH]


def classify_source_category(
    *,
    referrer_host: str | None,
    utm_source: str | None,
) -> str:
    """Map referrer/UTM into direct | search | social | other | unknown."""
    host = (referrer_host or "").lower().strip()
    utm = (utm_source or "").lower().strip()

    if not host and not utm:
        return "direct"

    def host_matches(candidates: frozenset[str]) -> bool:
        if not host:
            return False
        if host in candidates:
            return True
        return any(host.endswith("." + c.removeprefix("www.")) for c in candidates)

    if host_matches(_SEARCH_HOSTS) or utm in ("google", "bing", "duckduckgo", "brave"):
        return "search"
    if host_matches(_SOCIAL_HOSTS) or utm in (
        "twitter",
        "x",
        "linkedin",
        "github",
        "facebook",
        "instagram",
        "tiktok",
        "whatsapp",
        "social",
    ):
        return "social"
    if host or utm:
        return "other"
    return "unknown"


def attribution_dict_from_params(
    *,
    referrer: str | None = None,
    referrer_host: str | None = None,
    utm_source: str | None = None,
    utm_medium: str | None = None,
    utm_campaign: str | None = None,
    landing_path: str | None = None,
) -> dict[str, str | None]:
    host = normalize_referrer_host(referrer_host) or normalize_referrer_host(referrer)
    source = normalize_utm(utm_source)
    medium = normalize_utm(utm_medium)
    campaign = normalize_utm(utm_campaign)
    path = normalize_landing_path(landing_path)
    category = classify_source_category(referrer_host=host, utm_source=source)
    return {
        "signup_referrer_host": host,
        "signup_utm_source": source,
        "signup_utm_medium": medium,
        "signup_utm_campaign": campaign,
        "signup_landing_path": path,
        "signup_source_category": category,
    }


def apply_attribution_to_tenant(tenant: models.Tenant, attrs: dict[str, str | None]) -> None:
    """Set signup_* fields when present (does not clear existing values with empty)."""
    for key, value in attrs.items():
        if value is None:
            continue
        setattr(tenant, key, value)


def record_register_visit(session: Session, attrs: dict[str, str | None]) -> models.RegisterPageVisit:
    row = models.RegisterPageVisit(
        referrer_host=attrs.get("signup_referrer_host"),
        utm_source=attrs.get("signup_utm_source"),
        utm_medium=attrs.get("signup_utm_medium"),
        utm_campaign=attrs.get("signup_utm_campaign"),
        landing_path=attrs.get("signup_landing_path"),
        source_category=attrs.get("signup_source_category") or "unknown",
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def prune_register_page_visits(
    session: Session,
    *,
    now: datetime | None = None,
    retention_days: int = _VISIT_RETENTION_DAYS,
) -> int:
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    cutoff = clock - timedelta(days=retention_days)
    rows = list(
        session.exec(
            select(models.RegisterPageVisit).where(
                col(models.RegisterPageVisit.created_at) < cutoff
            )
        ).all()
    )
    for row in rows:
        session.delete(row)
    if rows:
        session.commit()
    return len(rows)


def aggregate_signup_attribution(
    session: Session,
    *,
    days: int = 30,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Platform dashboard payload for signup sources + register visits."""
    if days not in (7, 30, 90):
        days = 30
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    since = clock - timedelta(days=days)

    tenants = list(
        session.exec(
            select(models.Tenant).where(col(models.Tenant.created_at) >= since)
        ).all()
    )
    visits = list(
        session.exec(
            select(models.RegisterPageVisit).where(
                col(models.RegisterPageVisit.created_at) >= since
            )
        ).all()
    )

    signup_total = len(tenants)
    visit_total = len(visits)

    def empty_cats() -> dict[str, int]:
        return {c: 0 for c in ("direct", "search", "social", "other", "unknown")}

    by_category = empty_cats()
    for t in tenants:
        cat = (getattr(t, "signup_source_category", None) or "unknown").lower()
        if cat not in by_category:
            cat = "unknown"
        by_category[cat] += 1

    visit_by_category = empty_cats()
    for v in visits:
        cat = (v.source_category or "unknown").lower()
        if cat not in visit_by_category:
            cat = "unknown"
        visit_by_category[cat] += 1

    source_rows: dict[str, int] = {}
    for t in tenants:
        name = (
            (getattr(t, "signup_utm_source", None) or "").strip()
            or (getattr(t, "signup_referrer_host", None) or "").strip()
            or (getattr(t, "signup_source_category", None) or "direct")
        )
        source_rows[name] = source_rows.get(name, 0) + 1

    sources = []
    for name, count in sorted(source_rows.items(), key=lambda kv: (-kv[1], kv[0])):
        pct = round((100.0 * count / signup_total), 1) if signup_total else 0.0
        sources.append({"name": name, "signups": count, "percent": pct})

    referrer_counts: dict[str, int] = {}
    for t in tenants:
        host = (getattr(t, "signup_referrer_host", None) or "").strip()
        if not host:
            continue
        referrer_counts[host] = referrer_counts.get(host, 0) + 1
    top_referrers = [
        {"host": host, "signups": count}
        for host, count in sorted(referrer_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    ]

    conversion = round((100.0 * signup_total / visit_total), 1) if visit_total else None

    return {
        "days": days,
        "signup_total": signup_total,
        "visit_total": visit_total,
        "conversion_percent": conversion,
        "by_category": [
            {"category": cat, "signups": by_category[cat]}
            for cat in ("direct", "search", "social", "other", "unknown")
        ],
        "visit_by_category": [
            {"category": cat, "visits": visit_by_category[cat]}
            for cat in ("direct", "search", "social", "other", "unknown")
        ],
        "sources": sources,
        "top_referrers": top_referrers,
    }
