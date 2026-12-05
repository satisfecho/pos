"""Staff MCP key management + Streamable HTTP MCP endpoint (#494)."""

from __future__ import annotations

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlmodel import Session

from . import models
from . import mcp_service as mcp_svc
from . import mcp_tools
from .db import get_session
from .permissions import Permission, require_permission
from .rate_limits import admin_user_limit, limiter, rate_limit_key_mcp
from .settings import settings

staff_router = APIRouter(tags=["MCP keys"])
mcp_router = APIRouter(tags=["MCP"])


def _tenant_for_user(session: Session, user: models.User) -> models.Tenant:
    if user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    tenant = session.get(models.Tenant, user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenant


@staff_router.get("/tenant/mcp/settings")
@admin_user_limit()
def get_mcp_settings(
    request: Request,
    response: Response,
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.SETTINGS_READ))
    ],
    session: Session = Depends(get_session),
):
    tenant = _tenant_for_user(session, current_user)
    return {
        "mcp_enabled": bool(getattr(tenant, "mcp_enabled", False)),
        "mcp_admin_may_manage_keys": bool(
            getattr(tenant, "mcp_admin_may_manage_keys", True)
        ),
        "platform_enabled": mcp_svc.platform_mcp_enabled(),
        "server_url": mcp_svc.mcp_server_url(),
        "can_manage_keys": mcp_svc.can_manage_mcp_keys(current_user, tenant),
        "rate_limits": mcp_svc.client_config_snippet().get("rate_limits"),
    }


@staff_router.put("/tenant/mcp/settings")
@admin_user_limit()
def put_mcp_settings(
    request: Request,
    response: Response,
    body: dict[str, Any],
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))
    ],
    session: Session = Depends(get_session),
):
    tenant = _tenant_for_user(session, current_user)
    mcp_svc.require_mcp_manager(current_user, tenant)
    if "mcp_enabled" in body and body["mcp_enabled"] is not None:
        tenant.mcp_enabled = bool(body["mcp_enabled"])
    if "mcp_admin_may_manage_keys" in body and body["mcp_admin_may_manage_keys"] is not None:
        if current_user.role != models.UserRole.owner:
            raise HTTPException(
                status_code=403,
                detail="Only owner may change who can manage MCP keys",
            )
        tenant.mcp_admin_may_manage_keys = bool(body["mcp_admin_may_manage_keys"])
    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    return {
        "mcp_enabled": bool(tenant.mcp_enabled),
        "mcp_admin_may_manage_keys": bool(tenant.mcp_admin_may_manage_keys),
        "platform_enabled": mcp_svc.platform_mcp_enabled(),
        "server_url": mcp_svc.mcp_server_url(),
        "can_manage_keys": mcp_svc.can_manage_mcp_keys(current_user, tenant),
    }


@staff_router.get("/tenant/mcp/keys")
@admin_user_limit()
def list_mcp_keys(
    request: Request,
    response: Response,
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.SETTINGS_READ))
    ],
    session: Session = Depends(get_session),
):
    tenant = _tenant_for_user(session, current_user)
    keys = mcp_svc.list_keys(session, tenant.id)
    return [mcp_svc.key_to_dict(k) for k in keys]


@staff_router.post("/tenant/mcp/keys")
@admin_user_limit()
def create_mcp_key(
    request: Request,
    response: Response,
    body: models.TenantMcpKeyCreate,
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))
    ],
    session: Session = Depends(get_session),
):
    tenant = _tenant_for_user(session, current_user)
    mcp_svc.require_mcp_manager(current_user, tenant)
    if not mcp_svc.platform_mcp_enabled():
        raise HTTPException(status_code=503, detail="MCP is disabled by platform")
    key, raw = mcp_svc.create_key(
        session,
        tenant_id=tenant.id,
        name=body.name,
        scope=body.scope,
        created_by_user_id=current_user.id,
    )
    data = mcp_svc.key_to_dict(key)
    data["token"] = raw  # shown once
    data["client_config"] = mcp_svc.client_config_snippet(raw)
    return data


@staff_router.post("/tenant/mcp/keys/{key_id}/rotate")
@admin_user_limit()
def rotate_mcp_key(
    request: Request,
    response: Response,
    key_id: int,
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))
    ],
    session: Session = Depends(get_session),
    body: models.TenantMcpKeyRotate | None = None,
):
    tenant = _tenant_for_user(session, current_user)
    mcp_svc.require_mcp_manager(current_user, tenant)
    name = body.name if body else None
    key, raw = mcp_svc.rotate_key(
        session,
        tenant_id=tenant.id,
        key_id=key_id,
        created_by_user_id=current_user.id,
        name=name,
    )
    data = mcp_svc.key_to_dict(key)
    data["token"] = raw
    data["client_config"] = mcp_svc.client_config_snippet(raw)
    return data


@staff_router.delete("/tenant/mcp/keys/{key_id}")
@admin_user_limit()
def revoke_mcp_key(
    request: Request,
    response: Response,
    key_id: int,
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))
    ],
    session: Session = Depends(get_session),
):
    tenant = _tenant_for_user(session, current_user)
    mcp_svc.require_mcp_manager(current_user, tenant)
    key = mcp_svc.revoke_key(session, tenant.id, key_id)
    return mcp_svc.key_to_dict(key)


@staff_router.get("/tenant/mcp/activity")
@admin_user_limit()
def list_mcp_activity(
    request: Request,
    response: Response,
    current_user: Annotated[
        models.User, Depends(require_permission(Permission.SETTINGS_READ))
    ],
    session: Session = Depends(get_session),
    limit: int = Query(50, ge=1, le=200),
    key_id: int | None = Query(None),
):
    tenant = _tenant_for_user(session, current_user)
    rows = mcp_svc.list_audit(session, tenant.id, limit=limit, key_id=key_id)
    return {"events": [mcp_svc.audit_to_dict(r) for r in rows], "count": len(rows)}


def _jsonrpc_error(
    *,
    id: Any,
    code: int,
    message: str,
    http_status: int = 200,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=http_status,
        content={
            "jsonrpc": "2.0",
            "id": id,
            "error": {"code": code, "message": message},
        },
        headers=headers or {},
    )


def _jsonrpc_result(id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id, "result": result}


def _handle_mcp_message(
    session: Session,
    request: Request,
    msg: dict[str, Any],
    key: models.TenantMcpKey,
    tenant: models.Tenant,
) -> dict[str, Any] | JSONResponse | None:
    """Handle one JSON-RPC message. Notifications return None."""
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}
    is_notification = "id" not in msg

    if method == "notifications/initialized":
        return None

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": mcp_svc.MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "satisfecho-tenant-mcp",
                    "version": "1.0.0",
                },
                "instructions": (
                    "Satisfecho tenant MCP. Tenant is resolved from the API key only. "
                    f"Scope: {key.scope}."
                ),
            },
        )

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": mcp_tools.tools_for_scope(key.scope)})

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        try:
            mcp_svc.check_mcp_rate_limits(
                key_id=int(key.id),
                tenant_id=int(tenant.id),
                tool_name=tool_name,
                scope=key.scope,
            )
            result = mcp_tools.call_tool(
                session,
                tenant_id=int(tenant.id),
                scope=key.scope,
                tool_name=tool_name,
                arguments=arguments,
            )
            mcp_svc.record_audit(
                session,
                tenant_id=int(tenant.id),
                key_id=key.id,
                tool_name=tool_name,
                args_summary=mcp_svc.summarize_args(arguments),
                client_ip=mcp_svc.client_ip_from_request(request),
                success=True,
            )
            text = json.dumps(result, default=str)
            return _jsonrpc_result(
                req_id,
                {"content": [{"type": "text", "text": text}], "structuredContent": result},
            )
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
            mcp_svc.record_audit(
                session,
                tenant_id=int(tenant.id),
                key_id=key.id,
                tool_name=tool_name,
                args_summary=mcp_svc.summarize_args(arguments),
                client_ip=mcp_svc.client_ip_from_request(request),
                success=False,
                error_message=detail,
            )
            if exc.status_code == 429:
                retry = (exc.headers or {}).get("Retry-After", "60")
                return _jsonrpc_error(
                    id=req_id,
                    code=-32000,
                    message=detail,
                    http_status=429,
                    headers={"Retry-After": str(retry)},
                )
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": detail}],
                    "isError": True,
                },
            )
        except Exception as exc:  # noqa: BLE001
            mcp_svc.record_audit(
                session,
                tenant_id=int(tenant.id),
                key_id=key.id,
                tool_name=tool_name,
                args_summary=mcp_svc.summarize_args(arguments),
                client_ip=mcp_svc.client_ip_from_request(request),
                success=False,
                error_message="internal error",
            )
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": "Tool failed"}],
                    "isError": True,
                },
            )

    if is_notification:
        return None
    return _jsonrpc_error(id=req_id, code=-32601, message=f"Method not found: {method}")


@mcp_router.post("/mcp")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_mcp_per_key_per_minute', 60)}/minute",
    key_func=rate_limit_key_mcp,
)
async def mcp_streamable_http(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
    authorization: Annotated[str | None, Header()] = None,
):
    """Streamable HTTP MCP endpoint (JSON-RPC). Auth: Authorization Bearer <key>."""
    try:
        key, tenant = mcp_svc.resolve_mcp_auth(session, authorization)
    except HTTPException as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )

    try:
        body = await request.json()
    except Exception:
        return _jsonrpc_error(id=None, code=-32700, message="Parse error", http_status=400)

    # Batch or single
    messages = body if isinstance(body, list) else [body]
    if not messages:
        return _jsonrpc_error(id=None, code=-32600, message="Invalid Request", http_status=400)

    results: list[Any] = []
    for msg in messages:
        if not isinstance(msg, dict):
            results.append(
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
            )
            continue
        out = _handle_mcp_message(session, request, msg, key, tenant)
        if isinstance(out, JSONResponse):
            return out
        if out is not None:
            results.append(out)

    if not results:
        return Response(status_code=202)

    if isinstance(body, list):
        return JSONResponse(content=results)
    return JSONResponse(content=results[0])


@mcp_router.get("/mcp")
def mcp_get_info(
    request: Request,
    session: Session = Depends(get_session),
    authorization: Annotated[str | None, Header()] = None,
):
    """Lightweight probe: confirms auth + lists tool names (not full SSE stream).

    Never expose numeric tenant_id to Bearer MCP clients (#495).
    """
    key, tenant = mcp_svc.resolve_mcp_auth(session, authorization)
    tools = mcp_tools.tools_for_scope(key.scope)
    return {
        "ok": True,
        "transport": "streamable-http",
        "protocolVersion": mcp_svc.MCP_PROTOCOL_VERSION,
        "tenant_name": (tenant.name or "").strip() or None,
        "scope": key.scope,
        "key_prefix": key.token_prefix,
        "tools": [t["name"] for t in tools],
    }
