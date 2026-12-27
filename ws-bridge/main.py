"""
WebSocket Bridge Microservice

Subscribes to Redis pub/sub channels and broadcasts messages to connected WebSocket clients.
- orders:table:{table_id} (for customers)
- orders:tenant:{tenant_id} (for restaurant owners - orders)
- reservations:tenant:{tenant_id} (for restaurant owners - reservations)

JWT verification uses the same SECRET_KEY as pos-back (must match /api/ws-token signing).
Mismatch or a CHANGE_THIS… placeholder on the bridge causes close code 1008
("Invalid authentication token") while HTTP auth still works (#532).
"""
import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional
from urllib.parse import unquote

import httpx
import redis.asyncio as redis
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send
from jose import JWTError, jwt

from jwt_access import payload_is_completed_staff_access
from log_redact import (
    redact_path,
    redact_query_mapping,
    redact_query_string,
    redact_uri,
    safe_headers,
)
from secret_key import (
    assert_secret_key_allowed,
    is_placeholder_secret,
    resolve_secret_key,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def _redact_log_fragment(value: str) -> str:
    if "?" in value:
        path, query = value.split("?", 1)
        return redact_uri(path, query)
    return redact_path(redact_query_string(value))


class _UvicornCredentialRedactFilter(logging.Filter):
    """Strip query/path credentials from uvicorn HTTP and WebSocket log args (#680).

    HTTP access lines use uvicorn.access. WebSocket accept/reject lines use
    uvicorn.error and include the raw path plus query string.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple):
            redacted_args = []
            changed = False
            for item in args:
                if isinstance(item, str):
                    red = _redact_log_fragment(item)
                    redacted_args.append(red)
                    changed = changed or red != item
                else:
                    redacted_args.append(item)
            if changed:
                record.args = tuple(redacted_args)
        if isinstance(record.msg, str):
            red_msg = _redact_log_fragment(record.msg)
            if red_msg != record.msg:
                record.msg = red_msg
        return True


_UVICORN_REDACT_FILTER = _UvicornCredentialRedactFilter()
logging.getLogger("uvicorn.access").addFilter(_UVICORN_REDACT_FILTER)
logging.getLogger("uvicorn.error").addFilter(_UVICORN_REDACT_FILTER)


# Store connected clients
# Key: "table:{table_id}" or "tenant:{tenant_id}"
table_connections: dict[int, set[WebSocket]] = {}  # table_id -> set of WebSockets
tenant_connections: dict[int, set[WebSocket]] = {}  # tenant_id -> set of WebSockets

# Configuration (resolved once at import; PRODUCTION placeholder fails fast)
SECRET_KEY = resolve_secret_key()
assert_secret_key_allowed(SECRET_KEY)
ALGORITHM = os.getenv("ALGORITHM", "HS256")
API_URL = os.getenv("API_URL", "http://localhost:8020")
SECRET_KEY_IS_PLACEHOLDER = is_placeholder_secret(SECRET_KEY)

if SECRET_KEY_IS_PLACEHOLDER:
    logger.warning(
        "ws-bridge SECRET_KEY still uses CHANGE_THIS… placeholder. "
        "Local/dev OK; production compose sets PRODUCTION=true and refuses boot. "
        "Must match pos-back exactly or staff WebSockets close with 1008."
    )
else:
    logger.info("ws-bridge SECRET_KEY loaded (non-placeholder); JWT verify ready")


async def validate_table_token(table_token: str) -> Optional[dict]:
    """Validate table token by calling backend API."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{API_URL}/internal/validate-table/{table_token}")
            if response.status_code == 200:
                return response.json()
            return None
    except Exception as e:
        logger.error("Error validating table token: %s", e, exc_info=True)
        return None


def validate_jwt_token(token: str) -> Optional[dict]:
    """Validate a completed staff access JWT and extract tenant_id."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if not payload_is_completed_staff_access(payload):
            return None
        tenant_id = payload.get("tenant_id")
        if tenant_id is None:
            return None
        return {"tenant_id": tenant_id, "email": payload.get("sub")}
    except JWTError:
        return None


async def backend_confirms_staff_session(token: str, tenant_id: int) -> bool:
    """Ask pos-back whether this staff JWT still matches the user (#681).

    HTTP auth already rejects a bumped ``token_version``. The bridge must do the
    same lookup; signature and tenant id alone are not enough after password
    change or reset. Fail closed if the API is unreachable.
    """
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{API_URL}/internal/validate-staff-ws",
                headers={"Authorization": f"Bearer {token}"},
            )
        if response.status_code != 200:
            return False
        data = response.json()
        return bool(data.get("valid")) and int(data.get("tenant_id")) == int(tenant_id)
    except Exception as e:
        logger.error("Error validating staff WebSocket session: %s", e, exc_info=True)
        return False


async def redis_listener():
    """Subscribe to Redis and broadcast to WebSocket clients."""
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
    
    while True:
        try:
            r = redis.from_url(redis_url)
            pubsub = r.pubsub()
            
            # Subscribe to orders and reservations channels
            await pubsub.psubscribe("orders:table:*", "orders:tenant:*", "reservations:tenant:*")

            async for message in pubsub.listen():
                if message["type"] == "pmessage":
                    channel = message["channel"].decode()
                    data = message["data"].decode()

                    # Parse channel: orders:table:{id}, orders:tenant:{id}, or reservations:tenant:{id}
                    parts = channel.split(":")
                    if len(parts) == 3:
                        channel_type = parts[1]  # "table" or "tenant"
                        entity_id = int(parts[2])
                        # orders:tenant:* and reservations:tenant:* both use tenant_connections

                        dead_connections = set()
                        
                        if channel_type == "table":
                            # Broadcast to all clients connected to this table
                            if entity_id in table_connections:
                                for ws in table_connections[entity_id]:
                                    try:
                                        await ws.send_text(data)
                                    except Exception:
                                        dead_connections.add(ws)
                                table_connections[entity_id] -= dead_connections
                        
                        elif channel_type == "tenant":
                            # Broadcast to all clients connected to this tenant
                            if entity_id in tenant_connections:
                                for ws in tenant_connections[entity_id]:
                                    try:
                                        await ws.send_text(data)
                                    except Exception:
                                        dead_connections.add(ws)
                                tenant_connections[entity_id] -= dead_connections
                        
        except Exception as e:
            logger.error(f"Redis connection error: {e}", exc_info=True)
            await asyncio.sleep(5)  # Retry after 5 seconds


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start Redis listener on startup
    task = asyncio.create_task(redis_listener())
    yield
    task.cancel()


app_base = FastAPI(title="WS Bridge", lifespan=lifespan)


class ASGIRequestLoggingMiddleware:
    """
    ASGI middleware to log all requests including malformed ones.
    
    Note: "Invalid HTTP request received" warnings from uvicorn occur when
    uvicorn itself cannot parse the HTTP request (before it reaches this middleware).
    This middleware logs all requests that successfully reach the ASGI layer.
    """
    def __init__(self, app: ASGIApp):
        self.app = app
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        # Log all incoming requests at ASGI level (catches malformed requests too)
        try:
            if scope["type"] == "http":
                client_host = scope.get("client", ("unknown", 0))[0] if scope.get("client") else "unknown"
                method = scope.get("method", "UNKNOWN")
                path = redact_path(scope.get("path", "UNKNOWN"))
                query_string = redact_query_string(
                    scope.get("query_string", b"").decode("utf-8", errors="replace")
                )
                headers = {k.decode("utf-8", errors="replace"): v.decode("utf-8", errors="replace") 
                          for k, v in scope.get("headers", [])}
                
                logger.info(
                    f"HTTP Request: {method} {path} "
                    f"from {client_host} "
                    f"(query: {query_string or 'none'}, "
                    f"headers: {json.dumps(safe_headers(headers), indent=2)})"
                )
            elif scope["type"] == "websocket":
                client_host = scope.get("client", ("unknown", 0))[0] if scope.get("client") else "unknown"
                path = redact_path(scope.get("path", "UNKNOWN"))
                query_string = redact_query_string(
                    scope.get("query_string", b"").decode("utf-8", errors="replace")
                )
                headers = {k.decode("utf-8", errors="replace"): v.decode("utf-8", errors="replace") 
                          for k, v in scope.get("headers", [])}
                
                logger.info(
                    f"WebSocket Request: {path} "
                    f"from {client_host} "
                    f"(query: {query_string or 'none'}, "
                    f"Upgrade: {headers.get('upgrade', 'N/A')}, "
                    f"Connection: {headers.get('connection', 'N/A')}, "
                    f"Sec-WebSocket-Key: {headers.get('sec-websocket-key', 'N/A')[:20] if headers.get('sec-websocket-key') else 'N/A'}..., "
                    f"Sec-WebSocket-Version: {headers.get('sec-websocket-version', 'N/A')})"
                )
            elif scope["type"] == "lifespan":
                # Lifespan events are normal (startup/shutdown), don't log as warning
                pass
            else:
                logger.warning(f"Unknown scope type: {scope.get('type', 'UNKNOWN')} from {scope.get('client', ('unknown', 0))[0] if scope.get('client') else 'unknown'}")
        except Exception as e:
            logger.error(f"Error logging request details: {e}", exc_info=True)
        
        try:
            await self.app(scope, receive, send)
        except Exception as e:
            logger.error(
                f"Error processing {scope.get('type', 'UNKNOWN')} request "
                f"{scope.get('method', '')} {redact_path(scope.get('path', 'UNKNOWN'))}: {e}",
                exc_info=True
            )
            raise


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """HTTP middleware to log all incoming requests for debugging."""
    async def dispatch(self, request: Request, call_next):
        # Log request details
        client_host = request.client.host if request.client else "unknown"
        logger.debug(
            f"Request: {request.method} {redact_path(request.url.path)} "
            f"from {client_host} "
            f"(query: {redact_query_mapping(request.query_params)}, "
            f"headers: {safe_headers(request.headers)})"
        )
        
        try:
            response = await call_next(request)
            return response
        except Exception as e:
            logger.error(
                f"Error processing request {request.method} {redact_path(request.url.path)}: {e}",
                exc_info=True,
            )
            raise


# Configure CORS
cors_origins_str = os.getenv("CORS_ORIGINS", "*")
allow_origins = ["*"] if cors_origins_str == "*" else [origin.strip() for origin in cors_origins_str.split(",") if origin.strip()]

# Add HTTP middleware to base app
app_base.add_middleware(RequestLoggingMiddleware)
app_base.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Wrap with ASGI middleware to catch all requests including malformed ones
# This must be the outermost wrapper to catch everything
app = ASGIRequestLoggingMiddleware(app_base)


@app_base.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """Log 404 errors with full request details."""
    client_host = request.client.host if request.client else "unknown"
    logger.warning(
        f"404 Not Found: {request.method} {redact_path(request.url.path)} "
        f"from {client_host} "
        f"(query: {redact_query_mapping(request.query_params)}, "
        f"headers: Upgrade={request.headers.get('upgrade', 'N/A')}, "
        f"Connection={request.headers.get('connection', 'N/A')}, "
        f"Sec-WebSocket-Key={request.headers.get('sec-websocket-key', 'N/A')})"
    )
    return JSONResponse(
        status_code=404,
        content={"detail": f"Not found: {redact_path(request.url.path)}"}
    )


@app_base.exception_handler(405)
async def method_not_allowed_handler(request: Request, exc):
    """Log 405 errors with full request details."""
    client_host = request.client.host if request.client else "unknown"
    logger.warning(
        f"405 Method Not Allowed: {request.method} {redact_path(request.url.path)} "
        f"from {client_host} "
        f"(query: {redact_query_mapping(request.query_params)}, "
        f"headers: {safe_headers(request.headers)})"
    )
    return JSONResponse(
        status_code=405,
        content={"detail": f"Method {request.method} not allowed for {request.url.path}"}
    )


@app_base.get("/health")
def health():
    """Health plus SECRET_KEY readiness.

    Always HTTP 200 so HAProxy Layer7 checks stay up. Placeholder secrets set
    status=degraded and config.secret_key_is_placeholder=true for operators (#532).
    Production refuses placeholder at startup instead.
    """
    table_count = sum(len(c) for c in table_connections.values())
    tenant_count = sum(len(c) for c in tenant_connections.values())
    placeholder = SECRET_KEY_IS_PLACEHOLDER
    return {
        "status": "degraded" if placeholder else "ok",
        "table_connections": table_count,
        "tenant_connections": tenant_count,
        "total_connections": table_count + tenant_count,
        "config": {
            "api_url_configured": bool(API_URL),
            # True only when SECRET_KEY is set and is not a CHANGE_THIS… placeholder.
            "secret_key_configured": bool(SECRET_KEY) and not placeholder,
            "secret_key_is_placeholder": placeholder,
            "algorithm": ALGORITHM,
        },
    }


@app_base.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
async def catch_all(request: Request, path: str):
    """Catch-all route to log unmatched requests."""
    client_host = request.client.host if request.client else "unknown"
    headers_dict = dict(request.headers)
    
    logger.warning(
        f"Unmatched request: {request.method} /{redact_path(path)} "
        f"from {client_host} "
        f"(query: {redact_query_mapping(request.query_params)}, "
        f"headers: {json.dumps(safe_headers(headers_dict), indent=2)})"
    )
    
    return JSONResponse(
        status_code=404,
        content={
            "detail": f"Endpoint not found: /{path}",
            "available_endpoints": [
                "/health",
                "/ws/table/{table_token}",
                "/ws/tenant/{tenant_id}"
            ]
        }
    )


@app_base.websocket("/ws/table/{table_token}")
@app_base.websocket("/table/{table_token}")  # Also accept without /ws prefix (for HAProxy)
async def websocket_table_endpoint(websocket: WebSocket, table_token: str):
    """WebSocket endpoint for customers - validates table_token and only sends table-specific updates."""
    client_host = websocket.client.host if websocket.client else "unknown"
    logger.info(f"WebSocket connection attempt: /ws/table/REDACTED from {client_host}")
    
    try:
        await websocket.accept()
    except Exception as e:
        logger.error(f"Failed to accept WebSocket connection for /ws/table/REDACTED: {e}")
        return
    
    # Validate table token
    table_info = await validate_table_token(table_token)
    if not table_info:
        logger.warning(f"Invalid table token from {client_host}")
        await websocket.close(code=1008, reason="Invalid table token")
        return
    
    table_id = table_info["table_id"]
    
    # Add to connections
    if table_id not in table_connections:
        table_connections[table_id] = set()
    table_connections[table_id].add(websocket)
    
    try:
        while True:
            # Keep connection alive, handle any incoming messages
            data = await websocket.receive_text()
            # Could handle client messages here if needed (e.g., ping/pong)
    except WebSocketDisconnect:
        pass
    finally:
        # Remove from connections
        if table_id in table_connections:
            table_connections[table_id].discard(websocket)
            if not table_connections[table_id]:
                del table_connections[table_id]


def _get_ws_token(websocket: WebSocket) -> Optional[str]:
    """Staff WS credential: session cookie first, then query fallback (#680).

    Same-origin browsers send the HttpOnly access_token cookie on the upgrade, so
    the staff UI does not put the JWT in the URL. Query auth remains for older
    clients; access logs must redact that value.
    """
    cookie = websocket.cookies.get("access_token")
    if cookie:
        return cookie
    query_string = websocket.scope.get("query_string", b"").decode("utf-8", errors="replace")
    if query_string:
        for part in query_string.split("&"):
            if "=" in part:
                k, v = part.split("=", 1)
                if k.strip().lower() == "token":
                    return unquote(v.strip()) or None
    return None


@app_base.websocket("/ws/tenant/{tenant_id}")
@app_base.websocket("/tenant/{tenant_id}")  # Also accept without /ws prefix (for HAProxy)
async def websocket_tenant_endpoint(websocket: WebSocket, tenant_id: int):
    """WebSocket endpoint for restaurant owners - requires JWT authentication."""
    client_host = websocket.client.host if websocket.client else "unknown"
    token = _get_ws_token(websocket)
    logger.info(f"WebSocket connection attempt: /ws/tenant/{tenant_id} from {client_host} (token present: {bool(token)})")

    try:
        await websocket.accept()
    except Exception as e:
        logger.error(f"Failed to accept WebSocket connection for /ws/tenant/{tenant_id}: {e}")
        return

    # Validate after accept(); reject with close(1008) so client sees auth failure, not 403
    if not token:
        logger.warning(f"WebSocket /ws/tenant/{tenant_id}: Missing token from {client_host}")
        await websocket.close(code=1008, reason="Missing authentication token")
        return

    token_info = validate_jwt_token(token)
    if not token_info:
        # Avoid SECRET_KEY-derived values in logs (CodeQL py/clear-text-logging-sensitive-data #2).
        logger.warning(
            f"WebSocket /ws/tenant/{tenant_id}: Invalid token from {client_host}. "
            "If HTTP login works but WS fails, SECRET_KEY likely differs from pos-back."
        )
        await websocket.close(code=1008, reason="Invalid authentication token")
        return

    if token_info["tenant_id"] != tenant_id:
        logger.warning(
            f"WebSocket /ws/tenant/{tenant_id}: Tenant ID mismatch from {client_host} "
            f"(token has {token_info['tenant_id']})"
        )
        await websocket.close(code=1008, reason="Tenant ID mismatch")
        return

    if not await backend_confirms_staff_session(token, tenant_id):
        logger.warning(
            f"WebSocket /ws/tenant/{tenant_id}: Revoked or unknown staff session from {client_host}"
        )
        await websocket.close(code=1008, reason="Invalid authentication token")
        return

    logger.info(f"WebSocket /ws/tenant/{tenant_id}: Successfully authenticated for tenant {tenant_id} from {client_host}")

    # Add to connections
    if tenant_id not in tenant_connections:
        tenant_connections[tenant_id] = set()
    tenant_connections[tenant_id].add(websocket)

    try:
        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                # Drop live sockets after password change / reset (#681).
                if not await backend_confirms_staff_session(token, tenant_id):
                    logger.warning(
                        f"WebSocket /ws/tenant/{tenant_id}: Closing revoked staff session from {client_host}"
                    )
                    await websocket.close(code=1008, reason="Invalid authentication token")
                    break
    except WebSocketDisconnect:
        pass
    finally:
        if tenant_id in tenant_connections:
            tenant_connections[tenant_id].discard(websocket)
            if not tenant_connections[tenant_id]:
                del tenant_connections[tenant_id]


