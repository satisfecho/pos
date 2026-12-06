"""Tenant MCP integration keys, auth, audit, and rate helpers (#494)."""

from __future__ import annotations

import hashlib
import logging
import secrets
import time
from datetime import date, datetime, timezone
from typing import Any

from fastapi import HTTPException, Request
from fastapi.security.utils import get_authorization_scheme_param
from sqlmodel import Session, select

from . import models
from .rate_limits import rate_limit_key, rate_limit_redis_url
from .settings import settings

logger = logging.getLogger(__name__)

SCOPE_READ = "mcp:read"
SCOPE_WRITE_MENU = "mcp:write_menu"
VALID_SCOPES = frozenset({SCOPE_READ, SCOPE_WRITE_MENU})
TOKEN_PREFIX = "smcp_"
MCP_PROTOCOL_VERSION = "2025-03-26"

HEAVY_REPORT_TOOLS = frozenset(
    {
        "get_daily_totals",
        "get_payment_method_breakdown",
        "get_tips",
        "get_reports_by_category",
        "get_reports_by_product",
        "get_reports_by_waiter",
        "get_discounts",
        "get_ticket_times",
    }
)
WRITE_MENU_TOOLS = frozenset({"list_products", "update_product"})


def _now() -> datetime:
    return datetime.now(timezone.utc)


def hash_mcp_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_mcp_token() -> tuple[str, str]:
    """Return (raw_token, prefix_fingerprint)."""
    secret = secrets.token_urlsafe(32)
    raw = f"{TOKEN_PREFIX}{secret}"
    prefix = raw[:12]
    return raw, prefix


def platform_mcp_enabled() -> bool:
    return bool(getattr(settings, "mcp_platform_enabled", True))


def normalize_scope(raw: str | None) -> str:
    scope = (raw or SCOPE_READ).strip().lower()
    if scope in ("read", "mcp_read"):
        return SCOPE_READ
    if scope in ("write_menu", "write", "mcp_write_menu"):
        return SCOPE_WRITE_MENU
    if scope not in VALID_SCOPES:
        raise HTTPException(
            status_code=400,
            detail=(
                f"scope must be {SCOPE_READ} or {SCOPE_WRITE_MENU} "
                f"({SCOPE_WRITE_MENU} includes read tools)"
            ),
        )
    return scope


def can_manage_mcp_keys(user: models.User, tenant: models.Tenant) -> bool:
    if user.tenant_id is None or user.tenant_id != tenant.id:
        return False
    if user.role == models.UserRole.owner:
        return True
    if user.role == models.UserRole.admin:
        return bool(getattr(tenant, "mcp_admin_may_manage_keys", True))
    return False


def require_mcp_manager(user: models.User, tenant: models.Tenant) -> None:
    if not can_manage_mcp_keys(user, tenant):
        raise HTTPException(
            status_code=403,
            detail="Only owner (or admin when allowed) may manage MCP keys",
        )


def key_to_dict(key: models.TenantMcpKey) -> dict[str, Any]:
    return {
        "id": key.id,
        "name": key.name,
        "scope": key.scope,
        "token_prefix": key.token_prefix,
        "created_by_user_id": key.created_by_user_id,
        "last_used_at": key.last_used_at.isoformat() if key.last_used_at else None,
        "revoked_at": key.revoked_at.isoformat() if key.revoked_at else None,
        "created_at": key.created_at.isoformat() if key.created_at else None,
        "active": key.revoked_at is None,
    }


def audit_to_dict(row: models.TenantMcpAudit) -> dict[str, Any]:
    return {
        "id": row.id,
        "key_id": row.key_id,
        "tool_name": row.tool_name,
        "args_summary": row.args_summary,
        "client_ip": row.client_ip,
        "success": row.success,
        "error_message": row.error_message,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def list_keys(session: Session, tenant_id: int, *, include_revoked: bool = True) -> list[models.TenantMcpKey]:
    """List keys with active (non-revoked) first, then revoked.

    Secondary order: last_used_at desc (nulls last), then created_at desc.
    """
    stmt = select(models.TenantMcpKey).where(models.TenantMcpKey.tenant_id == tenant_id)
    if not include_revoked:
        stmt = stmt.where(models.TenantMcpKey.revoked_at.is_(None))
    # revoked_at IS NOT NULL → True sorts after False (active first)
    stmt = stmt.order_by(
        models.TenantMcpKey.revoked_at.is_not(None).asc(),
        models.TenantMcpKey.last_used_at.desc().nulls_last(),
        models.TenantMcpKey.created_at.desc(),
    )
    return list(session.exec(stmt).all())


def create_key(
    session: Session,
    *,
    tenant_id: int,
    name: str,
    scope: str,
    created_by_user_id: int | None,
) -> tuple[models.TenantMcpKey, str]:
    scope_n = normalize_scope(scope)
    raw, prefix = generate_mcp_token()
    key = models.TenantMcpKey(
        tenant_id=tenant_id,
        name=(name or "MCP key").strip()[:120] or "MCP key",
        scope=scope_n,
        token_hash=hash_mcp_token(raw),
        token_prefix=prefix,
        created_by_user_id=created_by_user_id,
    )
    session.add(key)
    session.commit()
    session.refresh(key)
    return key, raw


def revoke_key(session: Session, tenant_id: int, key_id: int) -> models.TenantMcpKey:
    key = session.exec(
        select(models.TenantMcpKey).where(
            models.TenantMcpKey.id == key_id,
            models.TenantMcpKey.tenant_id == tenant_id,
        )
    ).first()
    if not key:
        raise HTTPException(status_code=404, detail="MCP key not found")
    if key.revoked_at is None:
        key.revoked_at = _now()
        session.add(key)
        session.commit()
        session.refresh(key)
    return key


def rotate_key(
    session: Session,
    *,
    tenant_id: int,
    key_id: int,
    created_by_user_id: int | None,
    name: str | None = None,
) -> tuple[models.TenantMcpKey, str]:
    old = revoke_key(session, tenant_id, key_id)
    new_name = (name or old.name or "MCP key").strip()[:120]
    return create_key(
        session,
        tenant_id=tenant_id,
        name=new_name,
        scope=old.scope,
        created_by_user_id=created_by_user_id,
    )


def extract_bearer(authorization: str | None) -> str:
    if not authorization:
        return ""
    scheme, param = get_authorization_scheme_param(authorization)
    if scheme.lower() == "bearer" and param:
        return param.strip()
    return ""


def get_key_by_token(session: Session, raw_token: str) -> models.TenantMcpKey:
    raw = (raw_token or "").strip()
    if not raw or not raw.startswith(TOKEN_PREFIX):
        raise HTTPException(status_code=401, detail="Invalid MCP credentials")
    key = session.exec(
        select(models.TenantMcpKey).where(
            models.TenantMcpKey.token_hash == hash_mcp_token(raw)
        )
    ).first()
    if not key or key.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Invalid MCP credentials")
    return key


def resolve_mcp_auth(
    session: Session,
    authorization: str | None,
) -> tuple[models.TenantMcpKey, models.Tenant]:
    if not platform_mcp_enabled():
        raise HTTPException(status_code=503, detail="MCP is disabled by platform")
    raw = extract_bearer(authorization)
    if not raw:
        raise HTTPException(status_code=401, detail="Bearer token required")
    key = get_key_by_token(session, raw)
    tenant = session.get(models.Tenant, key.tenant_id)
    if not tenant:
        raise HTTPException(status_code=401, detail="Invalid MCP credentials")
    if not bool(getattr(tenant, "mcp_enabled", False)):
        raise HTTPException(status_code=403, detail="MCP is disabled for this tenant")
    soft = getattr(tenant, "soft_deleted_at", None)
    if soft is not None:
        raise HTTPException(status_code=403, detail="Tenant unavailable")
    key.last_used_at = _now()
    session.add(key)
    session.commit()
    session.refresh(key)
    return key, tenant


def record_audit(
    session: Session,
    *,
    tenant_id: int,
    key_id: int | None,
    tool_name: str,
    args_summary: str,
    client_ip: str | None,
    success: bool,
    error_message: str | None = None,
) -> None:
    row = models.TenantMcpAudit(
        tenant_id=tenant_id,
        key_id=key_id,
        tool_name=(tool_name or "")[:64],
        args_summary=(args_summary or "")[:500],
        client_ip=(client_ip or None) and str(client_ip)[:64],
        success=success,
        error_message=(error_message or None) and str(error_message)[:300],
    )
    session.add(row)
    session.commit()


def list_audit(
    session: Session,
    tenant_id: int,
    *,
    limit: int = 50,
    key_id: int | None = None,
) -> list[models.TenantMcpAudit]:
    stmt = select(models.TenantMcpAudit).where(models.TenantMcpAudit.tenant_id == tenant_id)
    if key_id is not None:
        stmt = stmt.where(models.TenantMcpAudit.key_id == key_id)
    stmt = stmt.order_by(models.TenantMcpAudit.created_at.desc()).limit(min(max(limit, 1), 200))
    return list(session.exec(stmt).all())


def summarize_args(arguments: dict[str, Any] | None) -> str:
    if not arguments:
        return ""
    parts: list[str] = []
    for k, v in list(arguments.items())[:12]:
        if k.lower() in ("token", "secret", "authorization", "password", "api_key"):
            continue
        sv = str(v)
        if len(sv) > 40:
            sv = sv[:37] + "..."
        parts.append(f"{k}={sv}")
    return ", ".join(parts)[:500]


def mcp_server_url() -> str:
    base = (settings.public_app_base_url or "").rstrip("/")
    root = (settings.root_path or "").rstrip("/")
    if not base:
        path = f"{root}/mcp" if root else "/mcp"
        return path
    return f"{base}{root}/mcp"


def client_config_snippet(raw_secret: str | None = None) -> dict[str, Any]:
    url = mcp_server_url()
    token_placeholder = raw_secret or "<YOUR_MCP_KEY>"
    mcp_remote = {
        "command": "npx",
        "args": [
            "-y",
            "mcp-remote",
            url,
            "--header",
            "Authorization:${AUTH_HEADER}",
        ],
        "env": {"AUTH_HEADER": f"Bearer {token_placeholder}"},
    }
    return {
        "transport": "streamable-http",
        "url": url,
        "headers": {"Authorization": f"Bearer {token_placeholder}"},
        # Agent-neutral bridge snippet (any MCP client that can spawn mcp-remote)
        "mcp_remote": mcp_remote,
        # Alias kept for older docs / snippets that used the Claude Desktop name
        "claude_desktop_mcp_remote": mcp_remote,
        "rate_limits": {
            "per_key_per_minute": settings.rate_limit_mcp_per_key_per_minute,
            "per_key_per_hour": settings.rate_limit_mcp_per_key_per_hour,
            "per_tenant_per_minute": settings.rate_limit_mcp_per_tenant_per_minute,
            "heavy_report_per_minute": settings.rate_limit_mcp_heavy_per_minute,
            "write_menu_per_minute": settings.rate_limit_mcp_write_per_minute,
        },
    }


def _redis_client():
    try:
        import redis

        return redis.from_url(rate_limit_redis_url(), decode_responses=True)
    except Exception as exc:  # noqa: BLE001
        logger.debug("MCP redis unavailable: %s", exc)
        return None


def _incr_bucket(r, redis_key: str, window_seconds: int, limit: int) -> tuple[bool, int]:
    """Return (allowed, retry_after_seconds)."""
    try:
        pipe = r.pipeline()
        pipe.incr(redis_key)
        pipe.ttl(redis_key)
        count, ttl = pipe.execute()
        if ttl is None or ttl < 0:
            r.expire(redis_key, window_seconds)
            ttl = window_seconds
        if int(count) > int(limit):
            return False, max(1, int(ttl))
        return True, 0
    except Exception as exc:  # noqa: BLE001
        logger.warning("MCP rate bucket error: %s", exc)
        return True, 0


def check_mcp_rate_limits(
    *,
    key_id: int,
    tenant_id: int,
    tool_name: str | None,
    scope: str,
) -> None:
    """Raise 429 when MCP buckets are exceeded (Redis; no-op if Redis down / limits disabled)."""
    if not settings.rate_limit_enabled:
        return
    r = _redis_client()
    if r is None:
        return
    minute = int(time.time()) // 60
    hour = int(time.time()) // 3600
    checks = [
        (f"mcp:key:{key_id}:m:{minute}", 60, settings.rate_limit_mcp_per_key_per_minute),
        (f"mcp:key:{key_id}:h:{hour}", 3600, settings.rate_limit_mcp_per_key_per_hour),
        (
            f"mcp:tenant:{tenant_id}:m:{minute}",
            60,
            settings.rate_limit_mcp_per_tenant_per_minute,
        ),
    ]
    if tool_name in HEAVY_REPORT_TOOLS:
        checks.append(
            (
                f"mcp:key:{key_id}:heavy:{minute}",
                60,
                settings.rate_limit_mcp_heavy_per_minute,
            )
        )
    if tool_name in WRITE_MENU_TOOLS or (
        scope == SCOPE_WRITE_MENU and tool_name and tool_name.startswith("update_")
    ):
        checks.append(
            (
                f"mcp:key:{key_id}:write:{minute}",
                60,
                settings.rate_limit_mcp_write_per_minute,
            )
        )
    for rk, window, limit in checks:
        ok, retry = _incr_bucket(r, rk, window, limit)
        if not ok:
            raise HTTPException(
                status_code=429,
                detail="MCP rate limit exceeded",
                headers={"Retry-After": str(retry)},
            )


def parse_date_arg(raw: Any, *, default: date | None = None) -> date:
    if raw is None or raw == "":
        if default is not None:
            return default
        return _now().date()
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    s = str(raw).strip()[:10]
    return date.fromisoformat(s)


def client_ip_from_request(request: Request) -> str:
    return rate_limit_key(request)
