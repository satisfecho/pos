import asyncio
import base64
from contextlib import asynccontextmanager
import hashlib
import hmac
import json
import logging
import math
import os
import re
import secrets
import time as _time
from calendar import monthrange
from datetime import date, timedelta, datetime, time, timezone

import requests
from zoneinfo import ZoneInfo
import csv
from io import BytesIO, StringIO
from pathlib import Path
from typing import Annotated, Any, Dict, List, Tuple
from urllib.parse import quote
from uuid import uuid4

from PIL import Image
import redis
import stripe
from fastapi import BackgroundTasks, Body, Depends, FastAPI, Form, Header, HTTPException, UploadFile, File, status, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel as _BaseModel, Field
from sqlalchemy import event, exists, or_
from sqlalchemy.exc import (
    IntegrityError,
    InvalidRequestError,
    OperationalError,
    StatementError,
    TimeoutError as SATimeoutError,
)
from sqlmodel import Session, select

from . import models, security
from . import otp_recovery
from .db import (
    check_db_connection,
    create_db_and_tables,
    engine,
    get_session,
    pool_capacity,
    pool_checked_out,
    release_db_session,
)
from .provider_images import (
    provider_product_image_url,
    provider_product_stored_image_path,
    repair_product_image_filename,
)
from .settings import settings
from .inventory_routes import router as inventory_router
from .pricing_routes import router as pricing_router
from .promo_routes import router as promo_router
from .product_bulk_import_routes import router as product_bulk_import_router
from .tables_csv_import_routes import router as tables_csv_import_router
from .billing_customers_csv_import_routes import router as billing_customers_csv_import_router
from .orders_csv_import_routes import router as orders_csv_import_router
from .tenant_subcategory_routes import router as tenant_subcategory_router
from .reports_routes import router as reports_router
from .platform_routes import router as platform_router
from .platform_routes import public_router as platform_public_router
from .saas_routes import router as saas_router
from .attendance_routes import router as attendance_router
from .tenant_lifecycle_routes import router as tenant_lifecycle_router
from .staff_contract_routes import router as staff_contract_router
from .staff_contract_template_routes import router as staff_contract_template_router
from .delivery_integration_routes import (
    router as delivery_integration_router,
    public_router as delivery_public_router,
)
from .guest_payment_webhooks import (
    apply_completed_revolut_order,
    apply_succeeded_stripe_intent,
    public_router as guest_payment_webhook_router,
    stripe_metadata_get as _stripe_metadata_get,
)
from .social_routes import router as social_router
from .newsletter_routes import router as newsletter_router, public_router as newsletter_public_router
from .sms_marketing_routes import public_router as sms_marketing_public_router
from . import sms_marketing as sms_marketing_svc
from . import feature_digest as feature_digest_svc
from .feature_digest_routes import (
    router as feature_digest_router,
    public_router as feature_digest_public_router,
)
from .platform_activation_routes import router as platform_activation_router
from .careers_routes import router as careers_router, public_router as careers_public_router
from .print_routes import staff_router as print_staff_router, agent_router as print_agent_router
from .mcp_routes import staff_router as mcp_staff_router, mcp_router as mcp_http_router
from .customer_routes import router as customer_router
from .webauthn_routes import router as webauthn_router
from .service_run_routes import router as service_run_router
from .work_session_serialization import serialize_work_session, work_session_net_duration_minutes
from .clock_qr_util import (
    clock_qr_tokens_equal,
    decrypt_clock_qr_token_from_storage,
    encrypt_clock_qr_token_for_storage,
    generate_clock_qr_token,
    hash_clock_qr_token,
)
from .fiscal_invoice_service import (
    assert_fiscal_mode_allowed,
    assert_order_fiscally_mutable,
    cancel_fiscal_invoice,
    fiscal_invoice_public_dict,
    get_fiscal_alta,
    get_fiscal_alta_for_payment,
    issue_or_get_fiscal_invoice,
    issue_or_get_fiscal_invoice_for_payment,
)
from .tse_service import (
    assert_tse_mode_allowed,
    dsfinvk_export_stub,
    get_latest_tse,
    get_sale_tse,
    issue_or_get_sale as issue_or_get_tse_sale,
    maybe_sign_sale_after_paid,
    maybe_sign_storno_after_unmark,
    tse_transaction_public_dict,
)
from .inventory_service import deduct_inventory_for_order
from . import inventory_models
from . import table_cart as table_cart_svc
from .translation_service import TranslationService
from .messages import get_message
from .api_errors import api_error_payload
from .svg_sanitize import SvgSanitizeError, sanitize_svg

# Minimum advance booking for public (unauthenticated) reservations
RESERVATION_PUBLIC_MIN_LEAD_MINUTES = 10
from .permissions import (
    Permission,
    require_permission,
    require_role,
    has_permission,
    can_manage_all_schedules,
    can_unmark_order_paid,
    can_soft_delete_order,
    order_affects_sales_reports,
    normalize_unmark_paid_roles,
    unmark_roles_are_managers_only,
    UNMARK_PAID_CANDIDATE_ROLES,
)
from . import email_service as email_svc
from . import owner_signup as owner_signup_svc
from . import inactive_tenant_housekeeping as inactive_tenant_svc
from .reservation_email_template import MAX_BODY_LEN, MAX_SUBJECT_LEN
from . import whatsapp_service as whatsapp_svc
from .whatsapp_credentials import encrypt_whatsapp_auth_token
from .phone_utils import normalize_phone_to_e164
from .contact_validation import (
    normalize_email_address,
    normalize_phone_e164,
    normalize_signup_email,
)
from .tenant_currency import (
    apply_tenant_currency_api_dict,
    normalize_tenant_currency_fields,
    sync_tenant_currency_symbol_from_code,
)
from . import restaurant_groups as rg
from . import branch_fulfillment as hub_ff
from . import loyalty_service as loyalty_svc
from . import loyalty_wallet
from . import promo_service as promo_svc
from . import order_payment_service as order_pay_svc
from . import order_audit as order_audit_svc
from . import tenant_activity as tenant_activity_svc
from . import staff_otp_policy as staff_otp_policy_svc
from . import strict_must_pay as strict_must_pay_svc
from . import dish_ready_alert as dish_ready_alert_svc
from .order_discounts import order_level_discount_cents
from .tenant_ui_modules import (
    merge_tenant_ui_modules_patch,
    new_tenant_ui_modules_stored,
    resolve_tenant_ui_modules,
)
from .line_modifiers import (
    line_modifiers_equal,
    validate_and_normalize_line_modifiers,
)
from .product_customization import (
    MAX_ABS_PRICE_DELTA_CENTS,
    choice_options_is_multi,
    customization_dicts_equal,
    parse_choice_option_entry,
    validate_and_normalize_customization_answers,
)
from .order_notes import normalize_order_note, order_notes_equal
from .kitchen_stations_util import (
    initial_order_item_status,
    normalize_display_route,
    product_skips_kitchen,
    resolve_order_item_kds,
    validate_kitchen_station_belongs,
)
from .course_pacing import (
    line_pacing_fields,
    normalize_course,
    tenant_course_pacing_enabled,
)
from .schedule_export_i18n import planned_vs_export_labels, schedule_export_labels
from .opening_hours_effective import (
    effective_weekly_json_preview,
    opening_service_windows_for_date as _opening_service_windows_for_date,
)

from .rate_limits import (
    _rate_limit_key,
    _rate_limit_key_payment_order,
    _rate_limit_key_user,
    limiter,
    public_menu_ip_limit,
    rate_limit_redis_url,
    register_rate_limit_exception_handler,
)
from . import login_captcha

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def _enforce_reservation_delay_notice_rate_limit(request: Request, reservation_id: int) -> None:
    """Limit delay-notice submissions per IP per reservation (rolling 1h window)."""
    if not settings.rate_limit_enabled:
        return
    limit = settings.rate_limit_reservation_delay_per_hour
    if limit <= 0:
        return
    key = f"rl:delay_notice:{reservation_id}:{_rate_limit_key(request)}"
    try:
        r = redis.Redis.from_url(
            rate_limit_redis_url(),
            decode_responses=True,
            socket_connect_timeout=1.0,
            socket_timeout=1.0,
        )
        n = r.incr(key)
        if n == 1:
            r.expire(key, 3600)
        if n > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many delay notices. Please try again later.",
            )
    except HTTPException:
        raise
    except redis.RedisError as e:
        logger.warning("Reservation delay-notice rate limit Redis error (allowing request): %s", e)

# Configure Stripe (global fallback - will be overridden by tenant-specific keys)
# Note: stripe.api_key is set globally but individual API calls use api_key parameter
stripe.api_key = settings.stripe_secret_key or ""


def _get_stripe_currency_code(currency_symbol: str | None) -> str | None:
    """
    Map currency symbol to Stripe currency code.
    Returns None if symbol is not recognized.
    """
    if not currency_symbol:
        return None

    # Common currency symbol to Stripe currency code mapping
    currency_map = {
        "€": "eur",
        "$": "usd",
        "£": "gbp",
        "¥": "jpy",
        "₹": "inr",
        "₽": "rub",
        "₩": "krw",
        "₨": "pkr",
        "₦": "ngn",
        "₴": "uah",
        "₫": "vnd",
        "₪": "ils",
        "₡": "crc",
        "₱": "php",
        "₨": "lkr",
        "₦": "ngn",
        "₨": "npr",
        "₨": "mru",
        "MXN": "mxn",
        "mxn": "mxn",
        "EUR": "eur",
        "eur": "eur",
        "USD": "usd",
        "usd": "usd",
        "GBP": "gbp",
        "gbp": "gbp",
    }

    # Try direct lookup
    if currency_symbol in currency_map:
        return currency_map[currency_symbol]

    # Try case-insensitive lookup for 3-letter codes
    currency_upper = currency_symbol.upper()
    if currency_upper in currency_map:
        return currency_map[currency_upper]

    # If it's already a 3-letter code, return as-is (Stripe will validate)
    if len(currency_symbol) == 3:
        return currency_symbol.lower()

    return None


def _get_requested_language(
    request: Request,
    lang: str | None = Query(None, description="Language code (e.g. en, es, zh-CN)"),
    accept_language_query: str | None = Query(
        None,
        alias="accept-language",
        description="Legacy: same format as Accept-Language, passed as a query param",
    ),
) -> str:
    """
    Determine the requested language: ?lang=, then HTTP Accept-Language, then ?accept-language=.
    Returns normalized language code or 'en' as fallback.
    """
    from .language_service import normalize_language_code

    def _first_supported_from_accept_language(value: str) -> str | None:
        for part in value.split(","):
            lang_part = part.strip().split(";")[0].strip()
            if not lang_part:
                continue
            normalized = normalize_language_code(lang_part)
            if normalized:
                return normalized
        return None

    if lang:
        normalized = normalize_language_code(lang)
        if normalized:
            return normalized

    header = request.headers.get("accept-language")
    if header:
        parsed = _first_supported_from_accept_language(header)
        if parsed:
            return parsed

    if accept_language_query:
        parsed = _first_supported_from_accept_language(accept_language_query)
        if parsed:
            return parsed

    return "en"


# Backend serves the spec at /openapi.json when docs are enabled (HAProxy strips /api).
# When behind a proxy at ROOT_PATH=/api, Swagger UI must fetch the spec from /api/openapi.json
# so the browser request goes through HAProxy correctly; we pass that via swagger_ui_parameters.
# Production (is_production) disables /docs, /redoc, /openapi.json unless ENABLE_API_DOCS=true.
_swagger_ui_params = {"faviconUrl": "/favicon.ico"}
if settings.root_path:
    _swagger_ui_params["url"] = f"{settings.root_path.rstrip('/')}/openapi.json"
_api_docs_enabled = settings.api_docs_enabled
_docs_url = "/docs" if _api_docs_enabled else None
_redoc_url = "/redoc" if _api_docs_enabled else None
_openapi_url = "/openapi.json" if _api_docs_enabled else None


@asynccontextmanager
async def _app_lifespan(app: FastAPI):
    logger.info("Starting application...")
    create_db_and_tables()
    try:
        from .migrate import MigrationRunner
        from pathlib import Path

        migrations_dir = Path(__file__).parent.parent / "migrations"
        runner = MigrationRunner(migrations_dir)
        db_version = runner.run_migrations()
        logger.info(f"Database schema version: {db_version}")
    except Exception as e:
        logger.warning(f"Migration check failed: {e}", exc_info=True)
    from .reservation_reminder_heartbeat import reservation_reminder_heartbeat_loop

    stop_heartbeat = asyncio.Event()
    heartbeat_task = asyncio.create_task(
        reservation_reminder_heartbeat_loop(stop=stop_heartbeat)
    )
    app.state.reservation_reminder_stop = stop_heartbeat
    app.state.reservation_reminder_task = heartbeat_task
    logger.info("Reservation reminder heartbeat started (runs every 5 minutes)")

    from .sms_win_back_heartbeat import sms_win_back_heartbeat_loop

    stop_sms_win_back = asyncio.Event()
    sms_win_back_task = asyncio.create_task(
        sms_win_back_heartbeat_loop(stop=stop_sms_win_back)
    )
    app.state.sms_win_back_stop = stop_sms_win_back
    app.state.sms_win_back_task = sms_win_back_task
    logger.info("SMS win-back heartbeat started (runs every 60 minutes)")

    from .social_publish_worker import social_publish_worker_loop

    stop_social = asyncio.Event()
    social_task = asyncio.create_task(social_publish_worker_loop(stop=stop_social))
    app.state.social_publish_stop = stop_social
    app.state.social_publish_task = social_task
    logger.info("Social publish worker started")

    from .newsletter_worker import newsletter_worker_loop

    stop_newsletter = asyncio.Event()
    newsletter_task = asyncio.create_task(newsletter_worker_loop(stop=stop_newsletter))
    app.state.newsletter_stop = stop_newsletter
    app.state.newsletter_task = newsletter_task
    logger.info("Newsletter worker started (~30/min)")

    from .feature_digest_worker import feature_digest_worker_loop

    stop_feature_digest = asyncio.Event()
    feature_digest_task = asyncio.create_task(
        feature_digest_worker_loop(stop=stop_feature_digest)
    )
    app.state.feature_digest_stop = stop_feature_digest
    app.state.feature_digest_task = feature_digest_task
    logger.info("Platform feature digest worker started (~30/min)")

    from .owner_digest_worker import owner_digest_worker_loop

    stop_owner_digest = asyncio.Event()
    owner_digest_task = asyncio.create_task(
        owner_digest_worker_loop(stop=stop_owner_digest)
    )
    app.state.owner_digest_stop = stop_owner_digest
    app.state.owner_digest_task = owner_digest_task
    logger.info("Owner digest worker started (runs every 5 minutes)")

    from .platform_activation_worker import platform_activation_worker_loop

    stop_platform_activation = asyncio.Event()
    platform_activation_task = asyncio.create_task(
        platform_activation_worker_loop(stop=stop_platform_activation)
    )
    app.state.platform_activation_stop = stop_platform_activation
    app.state.platform_activation_task = platform_activation_task
    logger.info("Platform activation worker started (runs every 5 minutes)")

    yield

    stop_pa = getattr(app.state, "platform_activation_stop", None)
    task_pa = getattr(app.state, "platform_activation_task", None)
    if stop_pa:
        stop_pa.set()
    if task_pa and not task_pa.done():
        task_pa.cancel()
        try:
            await task_pa
        except asyncio.CancelledError:
            pass
    logger.info("Platform activation worker stopped")

    stop_od = getattr(app.state, "owner_digest_stop", None)
    task_od = getattr(app.state, "owner_digest_task", None)
    if stop_od:
        stop_od.set()
    if task_od and not task_od.done():
        task_od.cancel()
        try:
            await task_od
        except asyncio.CancelledError:
            pass
    logger.info("Owner digest worker stopped")

    stop_fd = getattr(app.state, "feature_digest_stop", None)
    task_fd = getattr(app.state, "feature_digest_task", None)
    if stop_fd:
        stop_fd.set()
    if task_fd and not task_fd.done():
        task_fd.cancel()
        try:
            await task_fd
        except asyncio.CancelledError:
            pass
    logger.info("Platform feature digest worker stopped")

    stop_nl = getattr(app.state, "newsletter_stop", None)
    task_nl = getattr(app.state, "newsletter_task", None)
    if stop_nl:
        stop_nl.set()
    if task_nl and not task_nl.done():
        task_nl.cancel()
        try:
            await task_nl
        except asyncio.CancelledError:
            pass
    logger.info("Newsletter worker stopped")

    stop_soc = getattr(app.state, "social_publish_stop", None)
    task_soc = getattr(app.state, "social_publish_task", None)
    if stop_soc:
        stop_soc.set()
    if task_soc and not task_soc.done():
        task_soc.cancel()
        try:
            await task_soc
        except asyncio.CancelledError:
            pass
    logger.info("Social publish worker stopped")

    stop = getattr(app.state, "reservation_reminder_stop", None)
    task = getattr(app.state, "reservation_reminder_task", None)
    if stop:
        stop.set()
    if task and not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    logger.info("Reservation reminder heartbeat stopped")

    stop_sms = getattr(app.state, "sms_win_back_stop", None)
    task_sms = getattr(app.state, "sms_win_back_task", None)
    if stop_sms:
        stop_sms.set()
    if task_sms and not task_sms.done():
        task_sms.cancel()
        try:
            await task_sms
        except asyncio.CancelledError:
            pass
    logger.info("SMS win-back heartbeat stopped")


app = FastAPI(
    title="POS API",
    docs_url=_docs_url,
    redoc_url=_redoc_url,
    openapi_url=_openapi_url,
    root_path=settings.root_path,
    swagger_ui_parameters=_swagger_ui_params if _api_docs_enabled else None,
    lifespan=_app_lifespan,
)

# Parse CORS origins from environment (comma-separated exact origins).
# Production rejects '*' via Settings (#421); allow_credentials requires an allowlist.
cors_origins_list = [
    origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _bearer_or_cookie_access_token(request: Request) -> str | None:
    token = request.cookies.get("access_token")
    if token:
        return token
    auth = request.headers.get("authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    """Attach X-Request-ID and emit a compact access log line for devops."""
    incoming = (request.headers.get("x-request-id") or "").strip()
    request_id = incoming[:128] if incoming else str(uuid4())
    request.state.request_id = request_id
    started = _time.perf_counter()
    tenant_id: int | None = None
    user_sub: str | None = None
    token = _bearer_or_cookie_access_token(request)
    if token:
        try:
            from jose import jwt

            payload = jwt.decode(
                token, settings.secret_key, algorithms=[settings.algorithm]
            )
            raw_tid = payload.get("tenant_id")
            if raw_tid is not None:
                tenant_id = int(raw_tid)
            sub = payload.get("sub")
            if isinstance(sub, str) and sub.strip():
                user_sub = sub.strip()[:120]
        except Exception:
            pass
    request.state.tenant_id = tenant_id
    request.state.user_sub = user_sub
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    path = request.url.path or ""
    if path not in ("/health", "/healthz", "/ready") and not path.startswith("/assets"):
        duration_ms = int((_time.perf_counter() - started) * 1000)
        logging.getLogger("pos.access").info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%s tenant_id=%s user=%s",
            request_id,
            request.method,
            path,
            getattr(response, "status_code", "?"),
            duration_ms,
            tenant_id if tenant_id is not None else "-",
            user_sub or "-",
        )
    return response


@app.middleware("http")
async def saas_paywall_middleware(request: Request, call_next):
    """Block staff APIs for tenants without trial/subscription when SAAS_PAYWALL_ENABLED."""
    from .saas_billing import (
        ensure_tenant_saas_access,
        path_is_saas_exempt,
        paywall_enabled,
    )

    if not paywall_enabled() or request.method == "OPTIONS":
        return await call_next(request)
    if path_is_saas_exempt(request.url.path):
        return await call_next(request)

    token = _bearer_or_cookie_access_token(request)
    if not token:
        return await call_next(request)

    try:
        from jose import jwt

        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
    except Exception:
        return await call_next(request)

    tenant_id = payload.get("tenant_id")
    if tenant_id is None:
        return await call_next(request)
    if payload.get("is_platform_operator") or payload.get("provider_id") is not None:
        return await call_next(request)

    try:
        with Session(engine) as session:
            ensure_tenant_saas_access(session, int(tenant_id))
    except HTTPException as exc:
        detail = exc.detail
        return JSONResponse(status_code=exc.status_code, content={"detail": detail})

    return await call_next(request)


@app.middleware("http")
async def staff_otp_enrollment_middleware(request: Request, call_next):
    """When tenant.require_staff_otp, block APIs until the user enables TOTP (#481)."""
    if request.method == "OPTIONS":
        return await call_next(request)
    if staff_otp_policy_svc.path_allowed_during_otp_enrollment(request.url.path):
        return await call_next(request)

    token = _bearer_or_cookie_access_token(request)
    if not token:
        return await call_next(request)

    try:
        from jose import jwt

        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
    except Exception:
        return await call_next(request)

    if payload.get("is_platform_operator") or payload.get("provider_id") is not None:
        return await call_next(request)
    tenant_id = payload.get("tenant_id")
    sub = payload.get("sub")
    if tenant_id is None or not sub:
        return await call_next(request)

    # Never await call_next while a Session is open (idle-in-transaction / pool leak #490).
    block_enrollment = False
    lang = "en"
    try:
        with Session(engine) as session:
            user = session.exec(
                select(models.User).where(models.User.email == sub)
            ).first()
            if user and user.tenant_id == int(tenant_id):
                tenant = session.get(models.Tenant, int(tenant_id))
                if staff_otp_policy_svc.request_needs_otp_enrollment_block(
                    request, user, tenant
                ):
                    block_enrollment = True
                    lang = request.headers.get("accept-language", "en")[:5] or "en"
    except Exception:
        logging.getLogger(__name__).exception("staff_otp_enrollment_middleware failed")
        return await call_next(request)

    if block_enrollment:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": api_error_payload("otp_enrollment_required", lang),
                "otp_enrollment_required": True,
            },
        )
    return await call_next(request)


register_rate_limit_exception_handler(app)


def _is_connection_or_pool_operational_failure(exc: BaseException) -> bool:
    """True when the failure is DB connectivity / server crash (503), not bad SQL or constraints."""
    if isinstance(exc, OperationalError):
        return True
    if isinstance(exc, StatementError):
        orig = getattr(exc, "orig", None)
        if isinstance(orig, OperationalError):
            return True
        # Psycopg (and other drivers) sometimes surface as the wrapped orig only
        if orig is not None:
            tn = type(orig).__name__
            if tn == "OperationalError" or "OperationalError" in tn:
                return True
    return False


@app.exception_handler(OperationalError)
async def database_operational_error_handler(request: Request, exc: OperationalError):
    logger.error("Database operational error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Database temporarily unavailable. Try again shortly."},
    )


@app.exception_handler(SATimeoutError)
async def database_pool_timeout_handler(request: Request, exc: SATimeoutError):
    """QueuePool checkout timeout - fail closed with 503 instead of hanging HAProxy."""
    logger.error(
        "Database pool timeout on %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Database temporarily unavailable. Try again shortly."},
    )


@app.exception_handler(StatementError)
async def database_statement_error_handler(request: Request, exc: StatementError):
    if _is_connection_or_pool_operational_failure(exc):
        logger.error(
            "Database statement/connection error on %s %s: %s",
            request.method,
            request.url.path,
            exc,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database temporarily unavailable. Try again shortly."},
        )
    raise exc


# Uploads directory for product images
UPLOADS_DIR = Path(__file__).parent.parent / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/avif"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5MB (optimized after upload via optimize_image)

# Image optimization settings
MAX_IMAGE_WIDTH = 1920  # Maximum width in pixels
MAX_IMAGE_HEIGHT = 1920  # Maximum height in pixels
JPEG_QUALITY = 85  # JPEG quality (1-100, 85 is a good balance)
PNG_OPTIMIZE = True  # Enable PNG optimization
WEBP_QUALITY = 85  # WebP quality (1-100)
AVIF_QUALITY = 85  # AVIF quality (1-100)

# Static files directory for favicon and other assets
STATIC_DIR = Path(__file__).parent.parent
STATIC_DIR.mkdir(exist_ok=True)

def _uploads_media_headers(*, is_svg: bool, download_name: str = "file") -> dict[str, str]:
    """Hardening for /uploads responses (#419): nosniff; SVG as attachment + restrictive CSP."""
    headers = {"X-Content-Type-Options": "nosniff"}
    if is_svg:
        safe_name = Path(download_name).name or "file.svg"
        if not safe_name.lower().endswith(".svg"):
            safe_name = f"{safe_name}.svg"
        headers["Content-Disposition"] = f'attachment; filename="{safe_name}"'
        headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        )
    return headers


# Serve tenant logos via explicit route so path resolution is reliable (StaticFiles 404 in some setups)
@app.get("/uploads/{tenant_id}/logo/{filename}", include_in_schema=False)
def serve_tenant_logo(tenant_id: int, filename: str):
    """Serve a tenant logo file. Filename must be a single path component (no slashes)."""
    if "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=404, detail="Invalid filename")
    path = UPLOADS_DIR / str(tenant_id) / "logo" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Logo not found")
    is_svg = filename.lower().endswith(".svg")
    media_type = "image/svg+xml" if is_svg else None
    return FileResponse(
        path,
        media_type=media_type,
        headers=_uploads_media_headers(is_svg=is_svg, download_name=filename),
    )


@app.get("/uploads/{tenant_id}/header/{filename}", include_in_schema=False)
def serve_tenant_header_background(tenant_id: int, filename: str):
    """Serve tenant header background image. Filename must be a single path component (no slashes)."""
    if "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=404, detail="Invalid filename")
    path = UPLOADS_DIR / str(tenant_id) / "header" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Header image not found")
    is_svg = filename.lower().endswith(".svg")
    media_type = "image/svg+xml" if is_svg else None
    return FileResponse(
        path,
        media_type=media_type,
        headers=_uploads_media_headers(is_svg=is_svg, download_name=filename),
    )


# Serve provider product images via explicit route (StaticFiles often 404s on nested paths behind a proxy)
@app.get("/uploads/providers/{provider_token}/products/{filename}", include_in_schema=False)
def serve_provider_product_image(provider_token: str, filename: str):
    """Serve a provider product image. Filename must be a single path component (no slashes)."""
    if "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=404, detail="Invalid filename")
    path = UPLOADS_DIR / "providers" / provider_token / "products" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Image not found")
    is_svg = filename.lower().endswith(".svg")
    return FileResponse(
        path,
        headers=_uploads_media_headers(is_svg=is_svg, download_name=filename),
    )


# Serve tenant product images (StaticFiles often 404s on nested paths behind a proxy)
@app.get("/uploads/{tenant_id}/products/{filename}", include_in_schema=False)
def serve_tenant_product_image(tenant_id: int, filename: str):
    """Serve a tenant product image. Filename must be a single path component (no slashes)."""
    if "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=404, detail="Invalid filename")
    path = UPLOADS_DIR / str(tenant_id) / "products" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Image not found")
    is_svg = filename.lower().endswith(".svg")
    return FileResponse(
        path,
        headers=_uploads_media_headers(is_svg=is_svg, download_name=filename),
    )


@app.get("/uploads/{tenant_id}/contracts/{filename}", include_in_schema=False)
def deny_public_staff_contract_uploads(tenant_id: int, filename: str):
    """
    Staff contract PDFs must only be served via authenticated GET /staff-contracts/{id}/document.
    Without this route, the /uploads StaticFiles mount would expose uploads/{tenant_id}/contracts/*.
    """
    if "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=404, detail="Invalid filename")
    raise HTTPException(
        status_code=403,
        detail="Staff contract files are not available at this URL",
    )


@app.get("/uploads/{tenant_id}/careers/{filename}", include_in_schema=False)
def deny_public_careers_uploads(tenant_id: int, filename: str):
    """Encrypted CV blobs are owner-only via GET /tenant/careers/applications/{id}/cv (#447)."""
    if "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=404, detail="Invalid filename")
    raise HTTPException(
        status_code=403,
        detail="Career application files are not available at this URL",
    )


# Mount static files for serving images (fallback for any other uploads paths)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

# Register Inventory API router
app.include_router(inventory_router, prefix="/inventory", tags=["Inventory"])
app.include_router(pricing_router, prefix="/pricing", tags=["Pricing"])
app.include_router(promo_router, prefix="/promos", tags=["Promotions"])
app.include_router(
    product_bulk_import_router,
    prefix="/products/bulk-import",
    tags=["Products"],
)
app.include_router(
    tables_csv_import_router,
    prefix="/tables/bulk-import",
    tags=["Tables"],
)
app.include_router(
    billing_customers_csv_import_router,
    prefix="/billing-customers/bulk-import",
    tags=["Billing customers"],
)
app.include_router(
    orders_csv_import_router,
    prefix="/orders/bulk-import",
    tags=["Orders"],
)
app.include_router(
    tenant_subcategory_router,
    prefix="/tenant/subcategories",
    tags=["Products"],
)
# Reports (sales / revenue analysis)
app.include_router(reports_router, prefix="/reports", tags=["Reports"])
app.include_router(attendance_router, prefix="/reports", tags=["Reports"])
app.include_router(platform_router, prefix="/platform", tags=["Platform"])
app.include_router(platform_public_router, tags=["Platform"])
app.include_router(
    feature_digest_router, prefix="/platform", tags=["Platform - feature digest"]
)
app.include_router(feature_digest_public_router, tags=["Platform - feature digest"])
app.include_router(
    platform_activation_router,
    prefix="/platform",
    tags=["Platform - activation notifications"],
)
app.include_router(saas_router, prefix="/saas", tags=["SaaS billing"])
# Owner-only data export & tenant purge (GitHub #96)
app.include_router(tenant_lifecycle_router, prefix="/tenant", tags=["Tenant lifecycle"])
app.include_router(staff_contract_router, prefix="/staff-contracts", tags=["Staff contracts"])
app.include_router(delivery_integration_router, prefix="/tenant", tags=["Delivery integrations"])
app.include_router(delivery_public_router, tags=["Delivery integrations"])
app.include_router(guest_payment_webhook_router, tags=["Guest payments"])
app.include_router(social_router, prefix="/tenant", tags=["Marketing — social"])
app.include_router(newsletter_router, prefix="/tenant", tags=["Marketing — newsletter"])
app.include_router(newsletter_public_router, tags=["Marketing — newsletter"])
app.include_router(sms_marketing_public_router, tags=["Marketing — SMS"])
app.include_router(careers_router, prefix="/tenant", tags=["Careers"])
app.include_router(careers_public_router, tags=["Careers"])
app.include_router(
    staff_contract_template_router,
    prefix="/staff-contract-templates",
    tags=["Staff contract templates"],
)
app.include_router(print_staff_router, tags=["Print jobs"])
app.include_router(print_agent_router, tags=["Print agent"])
app.include_router(mcp_staff_router, tags=["MCP keys"])
app.include_router(mcp_http_router, tags=["MCP"])
app.include_router(customer_router, prefix="/customer", tags=["Customer accounts"])
app.include_router(webauthn_router, tags=["WebAuthn"])
app.include_router(service_run_router, tags=["Service run"])


# ============ IMAGE OPTIMIZATION ============


def get_file_size(file_path: Path) -> int | None:
    """Get file size in bytes. Returns None if file doesn't exist."""
    try:
        if file_path.exists():
            return file_path.stat().st_size
    except Exception:
        pass
    return None


def format_file_size(size_bytes: int | None) -> str:
    """Format file size in human-readable format."""
    if size_bytes is None:
        return "Unknown"
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


def optimize_image(image_data: bytes, content_type: str) -> bytes:
    """
    Optimize image locally using Pillow.
    - Resizes if too large
    - Compresses JPEG/WebP with quality settings
    - Optimizes PNG files
    Returns optimized image data.
    """
    try:
        # Open image from bytes
        image = Image.open(BytesIO(image_data))
        original_format = image.format
        original_size = len(image_data)

        # Convert RGBA to RGB for JPEG (JPEG doesn't support transparency)
        if (
            content_type == "image/jpeg" or original_format == "JPEG"
        ) and image.mode in ("RGBA", "LA", "P"):
            # Create white background
            background = Image.new("RGB", image.size, (255, 255, 255))
            if image.mode == "P":
                image = image.convert("RGBA")
            background.paste(
                image, mask=image.split()[-1] if image.mode == "RGBA" else None
            )
            image = background
        elif image.mode not in ("RGB", "L"):
            image = image.convert("RGB")

        # Resize if image is too large
        width, height = image.size
        if width > MAX_IMAGE_WIDTH or height > MAX_IMAGE_HEIGHT:
            # Calculate new dimensions maintaining aspect ratio
            ratio = min(MAX_IMAGE_WIDTH / width, MAX_IMAGE_HEIGHT / height)
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            logger.info(f"Image resized: {width}x{height} -> {new_width}x{new_height}")

        # Save optimized image to bytes
        output = BytesIO()

        if content_type == "image/jpeg" or original_format == "JPEG":
            image.save(output, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        elif content_type == "image/webp" or original_format == "WEBP":
            image.save(output, format="WEBP", quality=WEBP_QUALITY, method=6)
        elif content_type == "image/png" or original_format == "PNG":
            # PNG optimization
            image.save(output, format="PNG", optimize=PNG_OPTIMIZE)
        elif content_type == "image/avif" or original_format == "AVIF":
            image.save(output, format="AVIF", quality=AVIF_QUALITY)
        else:
            # Default to JPEG
            image.save(output, format="JPEG", quality=JPEG_QUALITY, optimize=True)

        optimized_data = output.getvalue()
        optimized_size = len(optimized_data)
        reduction = ((original_size - optimized_size) / original_size) * 100

        logger.info(
            f"Image optimized: {original_size / 1024:.1f}KB -> "
            f"{optimized_size / 1024:.1f}KB ({reduction:.1f}% reduction)"
        )

        return optimized_data

    except Exception as e:
        logger.warning(f"Error optimizing image: {e}, using original image")
        return image_data


# Serve favicon for API docs (blue icon to distinguish from frontend)
@app.get("/favicon.ico", include_in_schema=False)
@app.head("/favicon.ico", include_in_schema=False)
async def favicon():
    from fastapi.responses import FileResponse, Response

    favicon_path = STATIC_DIR / "favicon.svg"
    if favicon_path.exists():
        response = FileResponse(
            str(favicon_path),
            media_type="image/svg+xml",
            headers={
                "Cache-Control": "public, max-age=3600",
                "X-Favicon-Source": "backend",
            },
        )
        return response
    raise HTTPException(status_code=404)


# Redis client for pub/sub
redis_client: redis.Redis | None = None


def get_redis() -> redis.Redis | None:
    global redis_client
    if redis_client is None:
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
        try:
            redis_client = redis.from_url(redis_url)
            redis_client.ping()
        except Exception:
            redis_client = None
    return redis_client


PIN_MAX_ATTEMPTS = 5
PIN_ATTEMPT_WINDOW_SECONDS = 600
PIN_LOCKOUT_SECONDS = 600


def get_pin_client_key(request: Request, session_id: str | None) -> str:
    ip = request.client.host if request.client else "unknown"
    if session_id:
        return f"{ip}:{session_id}"
    return ip

def publish_order_update(tenant_id: int, order_data: dict, table_id: int | None = None) -> None:
    """Publish order update to Redis for WebSocket bridge.
    
    Publishes to both:
    - orders:tenant:{tenant_id} - for restaurant owners (all tenant orders)
    - orders:table:{table_id} - for customers (table-specific orders, if table_id provided)
    """
    r = get_redis()
    if r:
        try:
            # Always publish to tenant channel for restaurant owners
            r.publish(f"orders:tenant:{tenant_id}", json.dumps(order_data))
            
            # Also publish to table channel if table_id is provided (for customers)
            if table_id is not None:
                r.publish(f"orders:table:{table_id}", json.dumps(order_data))
        except Exception:
            pass  # Fail silently if Redis unavailable


def publish_reservation_update(tenant_id: int, reservation_data: dict) -> None:
    """Publish reservation update to Redis for WebSocket bridge.
    Channel: reservations:tenant:{tenant_id} (for restaurant owners).
    """
    r = get_redis()
    if r:
        try:
            r.publish(f"reservations:tenant:{tenant_id}", json.dumps(reservation_data))
        except Exception:
            pass  # Fail silently if Redis unavailable


@app.get("/health")
def health():
    """Liveness for HAProxy. Fail closed when the QueuePool is fully checked out (#490)."""
    try:
        if pool_checked_out() >= pool_capacity():
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "status": "degraded",
                    "detail": "Database pool exhausted. Try again shortly.",
                },
            )
    except Exception:
        # Never let pool introspection take health down hard.
        pass
    return {"status": "ok"}


def _changelog_path() -> Path | None:
    """Resolve CHANGELOG.md: back dir (Docker mount) or project root (local)."""
    base = Path(__file__).resolve().parent.parent  # back/
    for candidate in (base / "CHANGELOG.md", base.parent / "CHANGELOG.md"):
        if candidate.is_file():
            return candidate
    return None


@app.get("/changelog", response_class=PlainTextResponse)
def get_changelog(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
) -> str:
    """Return the project CHANGELOG.md as plain text. Requires authentication."""
    path = _changelog_path()
    if not path:
        raise HTTPException(status_code=404, detail="Changelog not found")
    return path.read_text(encoding="utf-8")


@app.get("/health/db")
def health_db(session: Session = Depends(get_session)) -> dict:
    """Check database connection and version."""
    try:
        check_db_connection()

        # Get database schema version
        try:
            from .migrate import MigrationRunner
            from pathlib import Path

            migrations_dir = Path(__file__).parent.parent / "migrations"
            runner = MigrationRunner(migrations_dir)
            db_version = runner.get_current_version(session)
        except Exception:
            db_version = None

        return {"status": "ok", "database": "connected", "schema_version": db_version}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database error: {e}")


# ============ PUBLIC TENANTS (no auth) ============


class TenantSummary(_BaseModel):
    """Public tenant info for landing page / tenant picker / book page."""

    id: int
    name: str
    logo_filename: str | None = None
    header_background_filename: str | None = None
    description: str | None = None
    phone: str | None = None
    email: str | None = None
    whatsapp: str | None = None
    address: str | None = None
    city: str | None = None
    public_slug: str | None = None
    custom_domain: str | None = None
    public_layout_template: str = "menu_first"
    storefront_nav_about: bool = True
    storefront_nav_book: bool = True
    storefront_nav_waitlist: bool = True
    opening_hours: str | None = None
    public_background_color: str | None = None
    public_primary_color: str | None = None
    take_away_table_token: str | None = None  # Token for take-away/home ordering if a table is configured
    # Reservation rules (for book page and reservation view)
    reservation_prepayment_cents: int | None = None
    reservation_prepayment_text: str | None = None
    reservation_cancellation_policy: str | None = None
    reservation_arrival_tolerance_minutes: int | None = None
    reservation_dress_code: str | None = None
    public_google_review_url: str | None = None
    public_google_maps_url: str | None = None
    public_openstreetmap_url: str | None = None
    # Restaurant website (http(s) only; normalized)
    website: str | None = None
    # Effective legal links: tenant URL if set, else PUBLIC_* from server config
    terms_of_service_url: str | None = None
    privacy_policy_url: str | None = None
    # IANA timezone (e.g. Europe/Madrid) for public book page date/time UX
    timezone: str | None = None
    # Optional cap on guests per slot (for UI max party hint)
    reservation_max_guests_per_slot: int | None = None
    # Guest birthday capture (public book): show optional month/day + marketing consent when enabled
    guest_birthday_capture_enabled: bool = True
    guest_birthday_marketing_enabled: bool = False
    guest_birthday_consent_text: str | None = None
    # SMS marketing consent on public book (#592)
    sms_marketing_enabled: bool = False
    sms_consent_text: str | None = None
    # Public careers / Trabaja con nosotros (#447)
    careers_enabled: bool = False
    careers_why_text: str | None = None
    careers_retention_days: int = 180


TAKE_AWAY_TABLE_NAMES = ("take away", "home ordering", "takeaway", "take-away")


def _is_take_away_table(table) -> bool:
    """True if table name indicates take-away/home ordering (no PIN required for ordering)."""
    if not table or not getattr(table, "name", None):
        return False
    return (table.name or "").strip().lower() in TAKE_AWAY_TABLE_NAMES


# Staff menu link: time-limited signed token so staff can open public menu without PIN
STAFF_MENU_TOKEN_EXPIRY = 3600  # 1 hour


def _sign_staff_menu_token(table_token: str, staff_user_id: int | None = None) -> str:
    """Produce a signed token for staff to open menu for this table without PIN."""
    expiry = int(_time.time()) + STAFF_MENU_TOKEN_EXPIRY
    if staff_user_id is not None:
        payload = f"{table_token}:{expiry}:{int(staff_user_id)}"
    else:
        payload = f"{table_token}:{expiry}"
    sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(f"{payload}".encode("utf-8") + b"." + sig).decode("ascii").rstrip("=")


def _parse_staff_menu_token(table_token: str, token: str) -> tuple[bool, int | None]:
    """Verify staff_access; return (ok, staff_user_id). user_id may be None for legacy tokens."""
    if not token or not table_token:
        return False, None
    try:
        # Restore padding if stripped
        padded = token + "=" * (4 - len(token) % 4) if len(token) % 4 else token
        raw = base64.urlsafe_b64decode(padded)
        # Wire format: utf8(payload) + b"." + sha256_digest (32 bytes).
        # Do not rpartition on "." - the raw digest can contain 0x2e and would split wrong.
        if len(raw) < 34 or raw[-33:-32] != b".":
            return False, None
        payload_b = raw[:-33]
        sig_b = raw[-32:]
        payload = payload_b.decode("utf-8")
        parts = payload.split(":")
        staff_user_id: int | None = None
        if len(parts) == 2:
            tt, exp_str = parts
        elif len(parts) == 3:
            tt, exp_str, uid_str = parts
            staff_user_id = int(uid_str)
        else:
            return False, None
        if tt != table_token:
            return False, None
        if int(exp_str) < _time.time():
            return False, None
        expected = hmac.new(
            settings.secret_key.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(sig_b, expected):
            return False, None
        return True, staff_user_id
    except Exception:
        return False, None


def _verify_staff_menu_token(table_token: str, token: str) -> bool:
    """Verify staff_access token for this table_token; returns True if valid and not expired."""
    ok, _ = _parse_staff_menu_token(table_token, token)
    return ok


def _staff_display_name_from_access(
    session: Session, tenant_id: int | None, table_token: str, staff_access: str | None
) -> str | None:
    """Resolve waiter display name from a valid staff_access token (when user id is embedded)."""
    if not staff_access or tenant_id is None:
        return None
    ok, staff_user_id = _parse_staff_menu_token(table_token, staff_access)
    if not ok or staff_user_id is None:
        return None
    user = session.exec(
        select(models.User).where(
            models.User.id == staff_user_id,
            models.User.tenant_id == tenant_id,
        )
    ).first()
    if not user:
        return None
    name = (user.full_name or "").strip() or (user.email or "").strip()
    return name or None


# Public Satisfecho Delivery checkout + track: signed token covers pay and track (24h)
PUBLIC_DELIVERY_ORDER_TOKEN_EXPIRY = 86400  # 24 hours


def _sign_public_delivery_order_token(order_id: int, tenant_id: int) -> str:
    """Signed token proving guest ownership of a public Satisfecho Delivery order for pay/track."""
    expiry = int(_time.time()) + PUBLIC_DELIVERY_ORDER_TOKEN_EXPIRY
    payload = f"sd:{order_id}:{tenant_id}:{expiry}"
    sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return (
        base64.urlsafe_b64encode(payload.encode("utf-8") + b"." + sig)
        .decode("ascii")
        .rstrip("=")
    )


def _verify_public_delivery_order_token(order_id: int, tenant_id: int, token: str) -> bool:
    if not token or order_id is None or tenant_id is None:
        return False
    try:
        padded = token + "=" * (4 - len(token) % 4) if len(token) % 4 else token
        raw = base64.urlsafe_b64decode(padded)
        # Payload is ASCII "sd:oid:tid:exp" (no dots). Split on the FIRST "." —
        # rpartition breaks when the HMAC digest contains 0x2e.
        payload_b, sep, sig_b = raw.partition(b".")
        if sep != b"." or not payload_b or not sig_b:
            return False
        payload = payload_b.decode("utf-8")
        prefix, oid_str, tid_str, exp_str = payload.split(":", 3)
        if prefix != "sd":
            return False
        if int(oid_str) != int(order_id) or int(tid_str) != int(tenant_id):
            return False
        if int(exp_str) < _time.time():
            return False
        expected = hmac.new(
            settings.secret_key.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        return hmac.compare_digest(sig_b, expected)
    except Exception:
        return False


def _resolve_guest_payment_order(
    session: Session,
    order_id: int,
    *,
    table_token: str | None,
    public_order_token: str | None,
) -> tuple[models.Order, models.Table | None, str]:
    """
    Resolve an order for guest Stripe/Revolut pay.
    Returns (order, table_or_none, display_name_for_ws).
    """
    tt = (table_token or "").strip() or None
    pot = (public_order_token or "").strip() or None
    if bool(tt) == bool(pot):
        raise HTTPException(
            status_code=400,
            detail="Provide exactly one of table_token or public_order_token",
        )

    if tt:
        table = session.exec(
            select(models.Table).where(models.Table.token == tt)
        ).first()
        if not table:
            raise HTTPException(status_code=404, detail="Invalid table")
        order = session.exec(
            select(models.Order).where(
                models.Order.id == order_id, models.Order.table_id == table.id
            )
        ).first()
        if not order or order.deleted_at is not None:
            raise HTTPException(status_code=404, detail="Order not found")
        return order, table, table.name or "Table"

    order = session.exec(
        select(models.Order).where(models.Order.id == order_id)
    ).first()
    if (
        not order
        or order.deleted_at is not None
        or _order_channel_value(order) != models.OrderChannel.satisfecho_delivery.value
        or order.table_id is not None
    ):
        raise HTTPException(status_code=404, detail="Order not found")
    if not _verify_public_delivery_order_token(order.id, order.tenant_id, pot or ""):
        raise HTTPException(status_code=404, detail="Order not found")
    return order, None, "Satisfecho Delivery"


def _guest_order_payable_total_cents(session: Session, order: models.Order) -> int:
    """Guest payable (no tip): lines + delivery fee + floor surcharge − loyalty (#482)."""
    return order_pay_svc.order_due_cents(session, order, include_tip=False)


def _mask_tenant_secret_fields(tenant_dict: dict) -> None:
    """Redact payment and SMTP secrets in tenant settings API responses."""
    for key in (
        "stripe_secret_key",
        "stripe_webhook_secret",
        "revolut_merchant_secret",
        "revolut_webhook_secret",
        "fiscal_aeat_api_secret",
        "tse_api_secret",
    ):
        val = tenant_dict.get(key)
        if val:
            tenant_dict[key] = (
                f"{val[:7]}...{val[-4:]}" if len(str(val)) > 11 else "***"
            )
    if tenant_dict.get("smtp_password"):
        tenant_dict["smtp_password"] = "********"
    enc_wa = tenant_dict.pop("whatsapp_twilio_auth_token_encrypted", None)
    tenant_dict.pop("whatsapp_twilio_auth_token", None)
    tenant_dict["whatsapp_twilio_auth_token_set"] = bool((enc_wa or "").strip())


def _tenant_stripe_crypto_configured(tenant: models.Tenant | None) -> bool:
    """True when owner enabled crypto and Stripe keys exist (tenant or platform fallback)."""
    if tenant is None or not getattr(tenant, "stripe_crypto_enabled", False):
        return False
    secret = (
        (tenant.stripe_secret_key or "").strip()
        or (settings.stripe_secret_key or "").strip()
    )
    publishable = (
        (tenant.stripe_publishable_key or "").strip()
        or (settings.stripe_publishable_key or "").strip()
    )
    return bool(secret and publishable)


def _take_away_table_token(session: Session, tenant_id: int) -> str | None:
    """Return token of the first active table named 'Take away' or 'Home ordering' (case-insensitive) for tenant."""
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == tenant_id).where(models.Table.is_active == True)
    ).all()
    for t in tables:
        if _is_take_away_table(t):
            return t.token
    return None


def _config_public_http_url(raw: str | None) -> str | None:
    """Normalize optional legal URL from app settings (env)."""
    if not raw or not isinstance(raw, str):
        return None
    s = raw.replace("\x00", "").strip()
    return _normalize_public_http_url(s) if s else None


def _public_url_from_app_base(suffix: str) -> str | None:
    """If PUBLIC_APP_BASE_URL is a valid http(s) URL, return it joined with suffix (e.g. /terms)."""
    raw = settings.public_app_base_url
    if not raw or not isinstance(raw, str):
        return None
    base = _normalize_public_http_url(raw.replace("\x00", "").strip())
    if not base:
        return None
    path = suffix if suffix.startswith("/") else f"/{suffix}"
    return base.rstrip("/") + path


def _global_terms_url() -> str | None:
    explicit = _config_public_http_url(settings.public_terms_of_service_url)
    if explicit:
        return explicit
    return _public_url_from_app_base("/terms")


def _global_privacy_url() -> str | None:
    explicit = _config_public_http_url(settings.public_privacy_policy_url)
    if explicit:
        return explicit
    return _public_url_from_app_base("/privacy")


def _legal_urls_effective(tenant: models.Tenant) -> tuple[str | None, str | None]:
    g_tos = _global_terms_url()
    g_priv = _global_privacy_url()
    t_tos = _normalize_public_http_url(tenant.public_terms_of_service_url)
    t_priv = _normalize_public_http_url(tenant.public_privacy_policy_url)
    return (t_tos or g_tos, t_priv or g_priv)


def _public_layout_summary_kwargs(t: models.Tenant) -> dict:
    from .public_layout import public_layout_api_fields

    return public_layout_api_fields(t)


def _tenant_to_summary(t: models.Tenant, session: Session) -> TenantSummary:
    take_away_token = _take_away_table_token(session, t.id)
    tos, priv = _legal_urls_effective(t)
    return TenantSummary(
        id=t.id,
        name=t.name,
        logo_filename=t.logo_filename,
        header_background_filename=t.header_background_filename,
        description=t.description,
        phone=t.phone,
        email=t.email,
        whatsapp=t.whatsapp,
        address=t.address,
        city=getattr(t, "city", None),
        public_slug=getattr(t, "public_slug", None),
        # Public surfaces only advertise verified BYOD hosts (#574)
        custom_domain=(
            getattr(t, "custom_domain", None)
            if getattr(t, "custom_domain_verified_at", None) is not None
            else None
        ),
        **_public_layout_summary_kwargs(t),
        opening_hours=t.opening_hours,
        public_background_color=t.public_background_color,
        public_primary_color=getattr(t, "public_primary_color", None),
        take_away_table_token=take_away_token,
        reservation_prepayment_cents=t.reservation_prepayment_cents,
        reservation_prepayment_text=t.reservation_prepayment_text,
        reservation_cancellation_policy=t.reservation_cancellation_policy,
        reservation_arrival_tolerance_minutes=t.reservation_arrival_tolerance_minutes,
        reservation_dress_code=t.reservation_dress_code,
        public_google_review_url=t.public_google_review_url,
        public_google_maps_url=t.public_google_maps_url,
        public_openstreetmap_url=t.public_openstreetmap_url,
        website=_normalize_public_http_url(t.website),
        terms_of_service_url=tos,
        privacy_policy_url=priv,
        timezone=t.timezone,
        reservation_max_guests_per_slot=t.reservation_max_guests_per_slot,
        guest_birthday_capture_enabled=bool(
            getattr(t, "guest_birthday_capture_enabled", True)
        ),
        guest_birthday_marketing_enabled=bool(
            getattr(t, "guest_birthday_marketing_enabled", False)
        ),
        guest_birthday_consent_text=getattr(t, "guest_birthday_consent_text", None),
        sms_marketing_enabled=bool(getattr(t, "sms_marketing_enabled", False)),
        sms_consent_text=getattr(t, "sms_consent_text", None),
        careers_enabled=bool(getattr(t, "careers_enabled", False)),
        careers_why_text=(getattr(t, "careers_why_text", None) or None)
        if bool(getattr(t, "careers_enabled", False))
        else None,
        careers_retention_days=int(getattr(t, "careers_retention_days", 180) or 180)
        if bool(getattr(t, "careers_enabled", False))
        else 180,
    )


def _normalize_public_http_url(raw: str | None) -> str | None:
    """Allow only http(s) URLs for public tenant links (review, maps); bounded length."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        return None
    s = raw.replace("\x00", "").strip()
    if not s:
        return None
    if len(s) > 2048:
        s = s[:2048]
    low = s.lower()
    if not (low.startswith("https://") or low.startswith("http://")):
        return None
    return s


@app.get("/public/tenants", response_model=list[TenantSummary])
@public_menu_ip_limit()
def list_public_tenants(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> list:
    """List all tenants (id, name, logo, description, phone, email). Public, no authentication."""
    tenants = session.exec(select(models.Tenant).order_by(models.Tenant.name)).all()
    return [_tenant_to_summary(t, session) for t in tenants]


@app.get("/public/legal-urls")
@public_menu_ip_limit()
def get_public_legal_urls(
    request: Request,
    response: Response,
) -> dict[str, str | None]:
    """Product-wide terms and privacy URLs from server config (for landing/auth when no tenant context)."""
    return {
        "terms_of_service_url": _global_terms_url(),
        "privacy_policy_url": _global_privacy_url(),
    }


@app.get("/public/resolve-host")
@public_menu_ip_limit()
def resolve_public_host(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
    host: str | None = None,
) -> dict:
    """
    Resolve HTTP Host (or ``?host=`` for tests) to a tenant custom domain (#570/#574).

    Returns tenant id, public_slug, custom_domain, and public_menu_path when matched.
    Platform hosts, unknown Hosts, soft-deleted tenants, and **unverified** claims return 404.
    """
    from .tenant_custom_domain import (
        is_platform_host,
        normalize_custom_domain,
        resolve_tenant_by_host,
        strip_host_port,
    )
    from .tenant_public_slug import ensure_tenant_public_slug

    raw_host = (host or "").strip()
    if not raw_host:
        # Prefer X-Forwarded-Host (first hop) when behind HAProxy/nginx
        xf = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
        raw_host = xf or (request.headers.get("host") or "")
    raw_host = strip_host_port(raw_host)

    if is_platform_host(raw_host):
        raise HTTPException(status_code=404, detail="not a custom domain host")

    tenant = resolve_tenant_by_host(session, raw_host)
    if not tenant:
        raise HTTPException(status_code=404, detail="no tenant for host")

    had_slug = (tenant.public_slug or "").strip()
    ensure_tenant_public_slug(session, tenant)
    if (tenant.public_slug or "").strip() != had_slug:
        session.commit()

    slug = (tenant.public_slug or "").strip() or str(tenant.id)
    domain = getattr(tenant, "custom_domain", None) or normalize_custom_domain(raw_host)
    from .public_layout import public_layout_api_fields, root_path_for_tenant

    payload = {
        "tenant_id": tenant.id,
        "name": tenant.name,
        "public_slug": tenant.public_slug,
        "custom_domain": domain,
        "public_menu_path": f"/public-menu/{slug}",
        "root_path": root_path_for_tenant(tenant),
    }
    payload.update(public_layout_api_fields(tenant))
    return payload


@app.get("/.well-known/satisfecho-domain-verification")
@public_menu_ip_limit()
def public_custom_domain_verification(
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
    host: str | None = None,
) -> PlainTextResponse:
    """
    HTTP ownership challenge body for BYOD (#574).

    Looks up Host (or ``?host=``) among tenants with a pending/verified custom_domain
    and returns the challenge token as text/plain.
    """
    from .tenant_custom_domain import lookup_tenant_for_well_known, strip_host_port

    raw_host = (host or "").strip()
    if not raw_host:
        xf = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
        raw_host = xf or (request.headers.get("host") or "")
    raw_host = strip_host_port(raw_host)

    tenant = lookup_tenant_for_well_known(session, raw_host)
    if not tenant:
        raise HTTPException(status_code=404, detail="no challenge for host")
    token = (getattr(tenant, "custom_domain_challenge", None) or "").strip()
    if not token:
        raise HTTPException(status_code=404, detail="no challenge for host")
    return PlainTextResponse(token, media_type="text/plain; charset=utf-8")


@app.get("/public/tenants/{tenant_ref}")
@public_menu_ip_limit()
def get_public_tenant(
    request: Request,
    response: Response,
    tenant_ref: str,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> JSONResponse:
    """Get one tenant's public info for book page (name, logo, phone, email, whatsapp, opening_hours). Public, no authentication.

    ``tenant_ref`` may be the numeric id or ``public_slug`` (name-city).
    """
    from .tenant_public_slug import ensure_tenant_public_slug, resolve_tenant_by_ref

    tenant = resolve_tenant_by_ref(session, tenant_ref)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    had_slug = (tenant.public_slug or "").strip()
    ensure_tenant_public_slug(session, tenant)
    if (tenant.public_slug or "").strip() != had_slug:
        session.commit()
    summary = _tenant_to_summary(tenant, session)
    # Return explicit JSON so whatsapp is always present (same tenant as /tenant/settings)
    body = {
        "id": summary.id,
        "name": summary.name,
        "logo_filename": summary.logo_filename,
        "header_background_filename": summary.header_background_filename,
        "description": summary.description,
        "phone": summary.phone,
        "email": summary.email,
        "whatsapp": summary.whatsapp,
        "address": summary.address,
        "city": summary.city,
        "public_slug": summary.public_slug,
        "custom_domain": summary.custom_domain,
        "public_layout_template": summary.public_layout_template,
        "storefront_nav_about": summary.storefront_nav_about,
        "storefront_nav_book": summary.storefront_nav_book,
        "storefront_nav_waitlist": summary.storefront_nav_waitlist,
        "opening_hours": summary.opening_hours,
        "public_background_color": summary.public_background_color,
        "public_primary_color": summary.public_primary_color,
        "take_away_table_token": summary.take_away_table_token,
        "reservation_prepayment_cents": summary.reservation_prepayment_cents,
        "reservation_prepayment_text": summary.reservation_prepayment_text,
        "reservation_cancellation_policy": summary.reservation_cancellation_policy,
        "reservation_arrival_tolerance_minutes": summary.reservation_arrival_tolerance_minutes,
        "reservation_dress_code": summary.reservation_dress_code,
        "public_google_review_url": summary.public_google_review_url,
        "public_google_maps_url": summary.public_google_maps_url,
        "public_openstreetmap_url": summary.public_openstreetmap_url,
        "website": summary.website,
        "terms_of_service_url": summary.terms_of_service_url,
        "privacy_policy_url": summary.privacy_policy_url,
        "timezone": summary.timezone,
        "reservation_max_guests_per_slot": summary.reservation_max_guests_per_slot,
        "guest_birthday_capture_enabled": summary.guest_birthday_capture_enabled,
        "guest_birthday_marketing_enabled": summary.guest_birthday_marketing_enabled,
        "guest_birthday_consent_text": summary.guest_birthday_consent_text,
        "sms_marketing_enabled": summary.sms_marketing_enabled,
        "sms_consent_text": summary.sms_consent_text,
        "careers_enabled": summary.careers_enabled,
        "careers_why_text": summary.careers_why_text,
        "careers_retention_days": summary.careers_retention_days,
    }
    return JSONResponse(content=body)


@app.get(
    "/public/tenants/{tenant_ref}/menu",
    summary="Public tenant menu for marketing websites",
    tags=["Public"],
)
@public_menu_ip_limit()
def get_public_tenant_menu(
    request: Request,
    response: Response,
    tenant_ref: str,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """
    Read-only grouped menu for a tenant (no auth).

    Used by external marketing sites. Reuses product visibility rules from
    ``GET /menu/{table_token}`` (active catalog items, availability window).
    ``tenant_ref`` may be numeric id or ``public_slug``.
    """
    from .public_tenant_menu import build_public_tenant_menu
    from .tenant_public_slug import resolve_tenant_by_ref

    tenant = resolve_tenant_by_ref(session, tenant_ref)
    if tenant is None or tenant.id is None:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    body = build_public_tenant_menu(session, tenant.id, lang)
    if body is None:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    return body


@app.get(
    "/public/tenants/{tenant_id}/satisfecho-delivery-config",
    summary="Public Satisfecho Delivery fee and coverage config",
    tags=["Public"],
)
@public_menu_ip_limit()
def get_public_satisfecho_delivery_config(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
) -> dict:
    """Unauthenticated: fee + coverage hints for public checkout (no secrets)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    from app.delivery_order_service import (
        parse_delivery_postal_codes,
        tenant_delivery_fee_cents,
    )
    from app.price_display import tenant_price_display_mode

    postal = parse_delivery_postal_codes(getattr(tenant, "delivery_postal_codes", None))
    radius = getattr(tenant, "delivery_radius_meters", None)
    has_center = tenant.latitude is not None and tenant.longitude is not None
    radius_active = (
        radius is not None and int(radius) > 0 and has_center
    )
    return {
        "delivery_fee_cents": tenant_delivery_fee_cents(tenant),
        "delivery_radius_meters": int(radius) if radius_active else None,
        "postal_codes_required": bool(postal),
        "postal_codes": postal if postal else [],
        "restaurant_latitude": float(tenant.latitude) if radius_active else None,
        "restaurant_longitude": float(tenant.longitude) if radius_active else None,
        "currency_code": tenant.currency_code,
        "currency": tenant.currency,
        "price_display_mode": tenant_price_display_mode(tenant),
    }


@app.get(
    "/public/orders/{order_id}/delivery-status",
    summary="Public Satisfecho Delivery order track status",
    tags=["Public"],
)
@public_menu_ip_limit()
def get_public_delivery_order_status(
    request: Request,
    response: Response,
    order_id: int,
    public_order_token: str,
    session: Session = Depends(get_session),
) -> dict:
    """Token-gated coarse live status for customer track page (no maps)."""
    order = session.exec(
        select(models.Order).where(models.Order.id == order_id)
    ).first()
    if (
        not order
        or order.deleted_at is not None
        or _order_channel_value(order) != models.OrderChannel.satisfecho_delivery.value
        or order.table_id is not None
    ):
        raise HTTPException(status_code=404, detail="Order not found")
    if not _verify_public_delivery_order_token(
        order.id, order.tenant_id, (public_order_token or "").strip()
    ):
        raise HTTPException(status_code=404, detail="Order not found")

    items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    from app.delivery_order_service import (
        customer_delivery_track_status,
        order_delivery_fee_cents,
    )

    subtotal = sum((item.price_cents or 0) * item.quantity for item in items)
    fee = order_delivery_fee_cents(order)
    tenant = session.get(models.Tenant, order.tenant_id)
    return {
        "order_id": order.id,
        "tenant_id": order.tenant_id,
        "tenant_name": tenant.name if tenant else None,
        "status": customer_delivery_track_status(order, list(items)),
        "order_status": order.status.value if hasattr(order.status, "value") else str(order.status),
        "paid": order.paid_at is not None,
        "delivery_address": order.delivery_address,
        "subtotal_cents": subtotal,
        "delivery_fee_cents": fee,
        "total_cents": subtotal + fee,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_hint": order.paid_at.isoformat() if order.paid_at else (
            order.created_at.isoformat() if order.created_at else None
        ),
    }


@app.post(
    "/public/tenants/{tenant_id}/satisfecho-delivery",
    summary="Public Satisfecho Delivery checkout create",
    tags=["Public"],
)
@public_menu_ip_limit()
def create_public_satisfecho_delivery_order(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.PublicSatisfechoDeliveryOrderCreate,
    customer: Annotated[
        models.Customer | None, Depends(security.get_current_customer_optional)
    ] = None,
    session: Session = Depends(get_session),
) -> dict:
    """
    Public Satisfecho Delivery checkout (no table). Guests need no auth; when a
    verified end-user customer cookie is present, the new order gets customer_id (#585).
    Kitchen is notified only after successful payment (via public_order_token pay endpoints).
    """
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not body.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")
    address = (body.delivery_address or "").strip()
    if not address:
        raise HTTPException(status_code=400, detail="delivery_address is required")
    raw_phone = (body.customer_phone or "").strip()
    if not raw_phone:
        raise HTTPException(status_code=400, detail="customer_phone is required")
    try:
        phone = normalize_phone_e164(raw_phone, settings.default_phone_country)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid customer_phone")

    from app.delivery_order_service import (
        create_satisfecho_delivery_order,
        order_delivery_fee_cents,
        tenant_delivery_fee_cents,
        validate_delivery_coverage,
    )

    coverage_err = validate_delivery_coverage(
        tenant,
        postal_code=body.postal_code,
        delivery_latitude=body.delivery_latitude,
        delivery_longitude=body.delivery_longitude,
    )
    if coverage_err == "postal_code_required":
        raise HTTPException(status_code=400, detail="postal_code is required for delivery")
    if coverage_err == "outside_delivery_zone":
        raise HTTPException(
            status_code=400, detail="Address is outside the delivery zone"
        )
    if coverage_err == "delivery_location_required":
        raise HTTPException(
            status_code=400,
            detail="Delivery location is required to check delivery radius",
        )
    if coverage_err == "delivery_location_invalid":
        raise HTTPException(status_code=400, detail="Invalid delivery location")
    if coverage_err == "outside_delivery_radius":
        raise HTTPException(
            status_code=400, detail="Address is outside the delivery radius"
        )
    if coverage_err:
        raise HTTPException(status_code=400, detail=str(coverage_err))

    lines = [
        {"product_id": it.product_id, "quantity": it.quantity, "notes": it.notes}
        for it in body.items
    ]
    fee = tenant_delivery_fee_cents(tenant)
    from app.customer_order_link import verified_customer_id

    order, outcome = create_satisfecho_delivery_order(
        session,
        tenant_id=tenant_id,
        lines=lines,
        delivery_address=address,
        customer_phone=phone,
        customer_name=body.customer_name,
        notes=body.notes,
        courier_user_id=None,
        notify_kitchen=False,
        delivery_fee_cents=fee,
        delivery_latitude=body.delivery_latitude,
        delivery_longitude=body.delivery_longitude,
        customer_id=verified_customer_id(customer),
    )
    if not order:
        detail = outcome.get("detail", "create_failed")
        if detail == "delivery_address_required":
            raise HTTPException(status_code=400, detail="delivery_address is required")
        if detail == "no_lines":
            raise HTTPException(status_code=400, detail="Order must have at least one item")
        if str(detail).startswith("product_not_found"):
            raise HTTPException(
                status_code=400, detail=f"Product not found: {detail.split(':', 1)[-1]}"
            )
        raise HTTPException(status_code=400, detail=str(detail))

    items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    subtotal_cents = sum((item.price_cents or 0) * item.quantity for item in items)
    delivery_fee = order_delivery_fee_cents(order)
    total_cents = subtotal_cents + delivery_fee
    revolut_configured = bool(
        (tenant.revolut_merchant_secret and tenant.revolut_merchant_secret.strip())
        or (settings.revolut_merchant_secret and settings.revolut_merchant_secret.strip())
    )
    stripe_key = tenant.stripe_publishable_key or settings.stripe_publishable_key or None

    return {
        "id": order.id,
        "status": order.status.value,
        "order_channel": _order_channel_value(order),
        "delivery_address": order.delivery_address,
        "customer_phone": order.customer_phone,
        "customer_name": order.customer_name,
        "notes": order.notes,
        "table_id": order.table_id,
        "subtotal_cents": subtotal_cents,
        "delivery_fee_cents": delivery_fee,
        "total_cents": total_cents,
        "public_order_token": _sign_public_delivery_order_token(order.id, tenant_id),
        "stripe_publishable_key": stripe_key,
        "revolut_configured": revolut_configured,
        "stripe_crypto_configured": _tenant_stripe_crypto_configured(tenant),
        "created_at": order.created_at.isoformat() if order.created_at else None,
    }


@app.get("/public/tenants/{tenant_id}/reservation-agent")
@public_menu_ip_limit()
def get_public_reservation_agent_status(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Public: whether LiveKit reservation agent (voice + chat) is enabled for this tenant."""
    from . import livekit_reservation as lk_res

    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    tenant_toggle = bool(getattr(tenant, "reservation_agent_enabled", False))
    enabled = lk_res.livekit_reservation_agent_enabled_for_tenant(
        tenant_id, tenant_toggle=tenant_toggle
    )
    channels = lk_res.reservation_agent_channels(
        enabled=enabled,
        chat_enabled=bool(getattr(tenant, "reservation_agent_chat_enabled", True)),
        voice_enabled=bool(getattr(tenant, "reservation_agent_voice_enabled", True)),
    )
    # Master on but both channels off → treat as unavailable for guests
    if enabled and not channels:
        enabled = False
    return {
        "enabled": enabled,
        "channels": channels if enabled else [],
        "actions": ["availability", "create", "cancel_by_token"] if enabled else [],
    }


@app.post("/public/tenants/{tenant_id}/reservation-agent/session")
@public_menu_ip_limit()
def create_public_reservation_agent_session(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Public: mint a LiveKit guest token for the reservation agent room.

    Allowed when platform LiveKit is configured, env allowlist permits the tenant
    (empty allowlist = all), and the tenant Settings toggle is on (#466).
    The optional LiveKit Agents worker joins the same room and calls existing public
    reservation APIs (availability / create / cancel-by-token). No second booking store.
    """
    from . import livekit_reservation as lk_res

    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    tenant_toggle = bool(getattr(tenant, "reservation_agent_enabled", False))
    enabled = lk_res.livekit_reservation_agent_enabled_for_tenant(
        tenant_id, tenant_toggle=tenant_toggle
    )
    channels = lk_res.reservation_agent_channels(
        enabled=enabled,
        chat_enabled=bool(getattr(tenant, "reservation_agent_chat_enabled", True)),
        voice_enabled=bool(getattr(tenant, "reservation_agent_voice_enabled", True)),
    )
    if not enabled or not channels:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "reservation_agent_unavailable",
                "message": "Reservation agent is not enabled for this tenant",
            },
        )
    room_name = lk_res.new_reservation_agent_room_name(tenant_id)
    identity = lk_res.guest_identity_for_room(room_name)
    try:
        token = lk_res.mint_livekit_guest_token(
            room_name=room_name,
            identity=identity,
            name="Guest",
            ttl_seconds=settings.livekit_reservation_agent_token_ttl_seconds,
        )
    except ValueError:
        raise HTTPException(
            status_code=503,
            detail={"error": "livekit_not_configured", "message": "LiveKit is not configured"},
        )
    return {
        "url": (settings.livekit_url or "").strip(),
        "token": token,
        "room_name": room_name,
        "identity": identity,
        "tenant_id": tenant_id,
        "channels": channels,
        "actions": ["availability", "create", "cancel_by_token"],
    }


@app.get("/public/tenants/{tenant_id}/reservation-book-zones")
@public_menu_ip_limit()
def get_public_reservation_book_zones(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Public: active floors/zones that have at least one table (for /book location selector)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))
    floors = _bookable_floors_for_public(session, tenant_id)
    return {
        "floors": [
            {
                "id": f.id,
                "name": f.name,
                "sort_order": f.sort_order,
                "seating_zone": _normalize_floor_seating_zone_value(getattr(f, "seating_zone", None)),
            }
            for f in floors
            if f.id is not None
        ]
    }


@app.get("/public/table-lookup")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute",
    key_func=_rate_limit_key,
)
def public_table_lookup(
    request: Request,
    response: Response,
    q: str = Query(
        ...,
        min_length=1,
        max_length=80,
        description="Menu URL token (from QR) or printed table name, e.g. T01",
    ),
    session: Session = Depends(get_session),
) -> dict:
    """Resolve printed table name or full token to the table's menu token (GitHub #38). Public, no auth."""
    from sqlalchemy import func

    raw = str(q).replace("\x00", "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Query required")

    by_token = session.exec(select(models.Table).where(models.Table.token == raw)).first()
    if by_token:
        return {"table_token": by_token.token, "ambiguous": False, "choices": []}

    key = raw.casefold()
    stmt = (
        select(models.Table, models.Tenant)
        .join(models.Tenant, models.Table.tenant_id == models.Tenant.id)
        .where(func.lower(func.trim(models.Table.name)) == key)
    )
    rows = list(session.exec(stmt).all())
    if not rows:
        raise HTTPException(status_code=404, detail="Table not found")
    if len(rows) == 1:
        table, _tenant = rows[0]
        return {"table_token": table.token, "ambiguous": False, "choices": []}

    choices = [
        {
            "table_token": table.token,
            "tenant_id": tenant.id,
            "tenant_name": tenant.name,
            "table_name": table.name,
        }
        for table, tenant in rows
    ]
    choices.sort(key=lambda c: (c["tenant_name"].casefold(), c["table_name"].casefold()))
    return {"table_token": None, "ambiguous": True, "choices": choices}


@app.post("/public/tenants/{tenant_id}/guest-feedback")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_guest_feedback_per_hour', 15)}/hour",
    key_func=_rate_limit_key,
)
def submit_public_guest_feedback(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.GuestFeedbackCreate,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Anonymous guest feedback (rating + optional comment and contact). Optional reservation_token must match this tenant."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))

    comment = None
    if body.comment is not None and str(body.comment).strip():
        comment = str(body.comment).replace("\x00", "").strip()[:4000]

    cname = None
    if body.contact_name is not None and str(body.contact_name).strip():
        cname = str(body.contact_name).replace("\x00", "").strip()[:200]

    cemail = None
    if body.contact_email is not None and str(body.contact_email).strip():
        try:
            cemail = normalize_email_address(body.contact_email)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))

    cphone = None
    if body.contact_phone is not None and str(body.contact_phone).strip():
        try:
            cphone = normalize_phone_e164(body.contact_phone, settings.default_phone_country)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))

    reservation_id = None
    if body.reservation_token is not None and str(body.reservation_token).strip():
        tok = str(body.reservation_token).strip()[:128]
        res = session.exec(
            select(models.Reservation).where(
                models.Reservation.tenant_id == tenant_id,
                models.Reservation.token == tok,
            )
        ).first()
        if not res:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_reservation_token", lang))
        reservation_id = res.id

    client_ip = _client_ip_from_request(request)
    user_agent = (request.headers.get("user-agent") or "")[:512]

    row = models.GuestFeedback(
        tenant_id=tenant_id,
        rating=body.rating,
        comment=comment,
        contact_name=cname,
        contact_email=cemail,
        contact_phone=cphone,
        reservation_id=reservation_id,
        client_ip=client_ip,
        client_user_agent=user_agent or None,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"ok": True, "id": row.id}


def _waiting_list_create_fields(
    body: models.WaitingListEntryCreate,
    lang: str,
) -> tuple[str, str | None, str | None, int, bool, bool]:
    """Validate waiting-list create body: name, party, phone and/or email, notify prefs."""
    name = str(body.customer_name or "").replace("\x00", "").strip()
    if not name:
        raise HTTPException(status_code=400, detail=api_error_payload("customer_name_required", lang))
    if len(name) > 200:
        name = name[:200]

    party_size = int(body.party_size)
    if party_size < 1 or party_size > 99:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_party_size", lang))

    phone_raw = (body.customer_phone or "").strip()
    email_raw = (body.customer_email or "").strip()
    phone_e164: str | None = None
    email_norm: str | None = None
    if phone_raw:
        try:
            phone_e164 = normalize_phone_e164(phone_raw, settings.default_phone_country)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))
    if email_raw:
        try:
            email_norm = normalize_email_address(email_raw)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))
    if not phone_e164 and not email_norm:
        raise HTTPException(
            status_code=400, detail=api_error_payload("waiting_list_contact_required", lang)
        )

    notify_whatsapp = bool(body.notify_whatsapp)
    notify_email = bool(body.notify_email)
    if notify_whatsapp and not phone_e164:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("waiting_list_notify_whatsapp_needs_phone", lang),
        )
    if notify_email and not email_norm:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("waiting_list_notify_email_needs_email", lang),
        )
    return name, phone_e164, email_norm, party_size, notify_whatsapp, notify_email


@app.post("/public/tenants/{tenant_id}/waiting-list")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_waiting_list_per_hour', 10)}/hour",
    key_func=_rate_limit_key,
)
def submit_public_waiting_list(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.WaitingListEntryCreate,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Public waiting-list signup: name, party size, phone and/or email (no login)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))

    name, phone_e164, email_norm, party_size, notify_whatsapp, notify_email = (
        _waiting_list_create_fields(body, lang)
    )
    # Public waitlist stays same-day walk-in (ignore preferred_date from clients).

    client_ip = _client_ip_from_request(request)
    user_agent = (request.headers.get("user-agent") or "")[:512]
    now = datetime.now(timezone.utc)

    row = models.WaitingListEntry(
        tenant_id=tenant_id,
        customer_name=name,
        customer_phone=phone_e164,
        customer_email=email_norm,
        party_size=party_size,
        status=models.WaitingListStatus.waiting,
        notify_whatsapp=notify_whatsapp,
        notify_email=notify_email,
        preferred_date=None,
        client_ip=client_ip,
        client_user_agent=user_agent or None,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    out = _waiting_list_entry_to_dict(row, include_client_tech=False)
    publish_reservation_update(tenant_id, {"type": "waiting_list_update", "entry": out})
    return out


def _guest_feedback_to_dict(session: Session, gf: models.GuestFeedback) -> dict:
    out: dict = {
        "id": gf.id,
        "created_at": gf.created_at.isoformat() if gf.created_at else None,
        "rating": gf.rating,
        "comment": gf.comment,
        "contact_name": gf.contact_name,
        "contact_email": gf.contact_email,
        "contact_phone": gf.contact_phone,
        "reservation_id": gf.reservation_id,
        "client_ip": gf.client_ip,
        "client_user_agent": gf.client_user_agent,
    }
    if gf.reservation_id:
        r = session.get(models.Reservation, gf.reservation_id)
        if r and r.tenant_id == gf.tenant_id:
            out["reservation_date"] = str(r.reservation_date)
            out["reservation_time"] = str(r.reservation_time)
            out["reservation_customer_name"] = r.customer_name
    return out


def _waiting_list_preferred_date_from_body(
    body: models.WaitingListEntryCreate, lang: str
) -> date | None:
    """Optional preferred_date for multi-day host calendar (#579)."""
    raw = getattr(body, "preferred_date", None)
    if raw is None or raw == "":
        return None
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    try:
        return _parse_reservation_date(str(raw))
    except ValueError:
        raise HTTPException(
            status_code=400, detail=api_error_payload("invalid_reservation_datetime", lang)
        )


def _waiting_list_entry_to_dict(
    entry: models.WaitingListEntry, include_client_tech: bool = False
) -> dict:
    pref = getattr(entry, "preferred_date", None)
    out = {
        "id": entry.id,
        "tenant_id": entry.tenant_id,
        "customer_name": entry.customer_name,
        "customer_phone": entry.customer_phone,
        "customer_email": entry.customer_email,
        "party_size": entry.party_size,
        "status": entry.status.value,
        "notify_whatsapp": bool(getattr(entry, "notify_whatsapp", False)),
        "notify_email": bool(getattr(entry, "notify_email", False)),
        "notified_at": entry.notified_at.isoformat() if entry.notified_at else None,
        "preferred_date": pref.isoformat() if pref else None,
        "table_id": getattr(entry, "table_id", None),
        "seated_at": (
            entry.seated_at.isoformat()
            if getattr(entry, "seated_at", None)
            else None
        ),
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "updated_at": entry.updated_at.isoformat() if entry.updated_at else None,
        "deleted_at": entry.deleted_at.isoformat() if getattr(entry, "deleted_at", None) else None,
    }
    if include_client_tech:
        out["client_ip"] = entry.client_ip
        out["client_user_agent"] = entry.client_user_agent
        out["deleted_by_user_id"] = getattr(entry, "deleted_by_user_id", None)
    return out


@app.get("/tenant/guest-feedback")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_tenant_guest_feedback(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    limit: int = Query(200, ge=1, le=500),
) -> list[dict]:
    """List guest feedback for the current tenant (newest first)."""
    rows = session.exec(
        select(models.GuestFeedback)
        .where(models.GuestFeedback.tenant_id == current_user.tenant_id)
        .order_by(models.GuestFeedback.created_at.desc())
        .limit(limit)
    ).all()
    return [_guest_feedback_to_dict(session, gf) for gf in rows]


def _guest_feedback_cutoff(days: int | None) -> datetime | None:
    """UTC lower bound for created_at when days is set; None means all time."""
    if days is None:
        return None
    return datetime.now(timezone.utc) - timedelta(days=int(days))


def _guest_feedback_rows_for_tenant(
    session: Session,
    tenant_id: int,
    *,
    days: int | None = None,
    limit: int | None = None,
) -> list[models.GuestFeedback]:
    q = select(models.GuestFeedback).where(models.GuestFeedback.tenant_id == tenant_id)
    cutoff = _guest_feedback_cutoff(days)
    if cutoff is not None:
        q = q.where(models.GuestFeedback.created_at >= cutoff)
    q = q.order_by(models.GuestFeedback.created_at.desc())
    if limit is not None:
        q = q.limit(limit)
    return list(session.exec(q).all())


def _guest_feedback_summary_payload(rows: list[models.GuestFeedback], days: int | None) -> dict:
    """Aggregate counts / averages / daily trend from in-memory rows (tenant-scoped)."""
    rating_counts = {str(i): 0 for i in range(1, 6)}
    total = len(rows)
    rating_sum = 0
    with_comment = 0
    with_contact = 0
    by_day_map: dict[str, list[int]] = {}

    for gf in rows:
        r = int(gf.rating)
        if 1 <= r <= 5:
            rating_counts[str(r)] = rating_counts.get(str(r), 0) + 1
            rating_sum += r
        if gf.comment and str(gf.comment).strip():
            with_comment += 1
        if gf.contact_name or gf.contact_email or gf.contact_phone:
            with_contact += 1
        if gf.created_at:
            day_key = gf.created_at.astimezone(timezone.utc).date().isoformat()
            by_day_map.setdefault(day_key, []).append(r)

    by_day = [
        {
            "date": day,
            "count": len(ratings),
            "average_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        }
        for day, ratings in sorted(by_day_map.items())
    ]

    return {
        "days": days,
        "total_count": total,
        "average_rating": round(rating_sum / total, 2) if total else None,
        "rating_counts": rating_counts,
        "with_comment_count": with_comment,
        "with_contact_count": with_contact,
        "by_day": by_day,
    }


@app.get("/tenant/guest-feedback/summary")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def guest_feedback_summary(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    days: int = Query(90, ge=1, le=730, description="Lookback window in days (UTC)"),
) -> dict:
    """Staff analytics: averages, star histogram, and daily counts for the lookback window."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    rows = _guest_feedback_rows_for_tenant(session, current_user.tenant_id, days=days)
    return _guest_feedback_summary_payload(rows, days)


@app.get("/tenant/guest-feedback/export")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def export_tenant_guest_feedback(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    days: int | None = Query(
        None,
        ge=1,
        le=730,
        description="Optional lookback window in days (UTC). Omit for all rows (capped).",
    ),
    limit: int = Query(5000, ge=1, le=10000),
) -> StreamingResponse:
    """CSV export of guest feedback for the current tenant (UTF-8 BOM for Excel)."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    rows = _guest_feedback_rows_for_tenant(
        session, current_user.tenant_id, days=days, limit=limit
    )
    # Oldest first for readable exports
    rows = list(reversed(rows))

    keys = [
        "id",
        "created_at",
        "rating",
        "comment",
        "contact_name",
        "contact_email",
        "contact_phone",
        "reservation_id",
        "reservation_date",
        "reservation_time",
        "reservation_customer_name",
    ]
    header = [
        "id",
        "created_at",
        "rating",
        "comment",
        "contact_name",
        "contact_email",
        "contact_phone",
        "reservation_id",
        "reservation_date",
        "reservation_time",
        "reservation_customer_name",
    ]
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    for gf in rows:
        d = _guest_feedback_to_dict(session, gf)
        writer.writerow([d.get(k) if d.get(k) is not None else "" for k in keys])

    payload = buf.getvalue().encode("utf-8-sig")
    fn = f"guest-feedback-{current_user.tenant_id}.csv"
    return StreamingResponse(
        iter([payload]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'},
    )


# ============ CLUB LOYALTY (#327) ============


@app.get("/public/tenants/{tenant_id}/loyalty")
@public_menu_ip_limit()
def public_loyalty_program_info(
    request: Request,
    response: Response,
    tenant_id: int,
    session: Session = Depends(get_session),
) -> dict:
    """Public program summary when enabled (join page)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    program = loyalty_svc.get_program(session, tenant_id)
    if not program or not program.enabled:
        raise HTTPException(status_code=404, detail="Loyalty program is not enabled")
    return {
        "tenant_id": tenant_id,
        "tenant_name": tenant.name,
        "program_name": program.program_name,
        "mode": program.mode,
        "earn_units_per_order": program.earn_units_per_order,
        "redemption_threshold": program.redemption_threshold,
        "reward_discount_cents": program.reward_discount_cents,
        "vip_silver_min_lifetime_units": int(
            getattr(program, "vip_silver_min_lifetime_units", 0) or 0
        ),
        "vip_gold_min_lifetime_units": int(
            getattr(program, "vip_gold_min_lifetime_units", 0) or 0
        ),
        "referral_bonus_units": int(getattr(program, "referral_bonus_units", 0) or 0),
        "wallet": loyalty_svc.wallet_pass_status(program, include_detail=False),
    }


@app.post("/public/tenants/{tenant_id}/loyalty/join")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_loyalty_join_per_hour', 20)}/hour",
    key_func=_rate_limit_key,
)
def public_loyalty_join(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.LoyaltyJoinCreate,
    session: Session = Depends(get_session),
) -> dict:
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    email = normalize_email_address(body.email) if body.email else None
    phone = None
    if body.phone:
        try:
            phone = normalize_phone_e164(body.phone, settings.default_phone_country)
        except ValueError:
            phone = body.phone.strip()[:40] or None
    membership = loyalty_svc.join_program(
        session,
        tenant_id=tenant_id,
        display_name=body.display_name,
        email=email,
        phone=phone,
        birthday_month=body.birthday_month,
        birthday_day=body.birthday_day,
        referral_code=body.referral_code,
    )
    program = loyalty_svc.get_program(session, tenant_id)
    pass_info = {}
    if program:
        pass_info = loyalty_wallet.prepare_passes_on_join(
            session, membership=membership, program=program, tenant=tenant
        )
    session.commit()
    session.refresh(membership)
    program = loyalty_svc.get_program(session, tenant_id)
    payload = {
        "ok": True,
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=True, program=program
        ),
        "wallet": pass_info.get("wallet")
        or loyalty_svc.wallet_pass_status(program, include_detail=False),
    }
    if pass_info.get("apple_pkpass_path"):
        payload["apple_pkpass_path"] = pass_info["apple_pkpass_path"]
    if pass_info.get("google_save_url"):
        payload["google_save_url"] = pass_info["google_save_url"]
    return payload


@app.post("/public/tenants/{tenant_id}/loyalty/recover")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_loyalty_join_per_hour', 20)}/hour",
    key_func=_rate_limit_key,
)
def public_loyalty_recover(
    request: Request,
    response: Response,
    tenant_id: int,
    body: models.LoyaltyRecoverCreate,
    session: Session = Depends(get_session),
) -> dict:
    """Find an existing membership by email or phone and return the card token (#372)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    program = loyalty_svc.get_program(session, tenant_id)
    if not program or not program.enabled:
        raise HTTPException(status_code=404, detail="Loyalty program is not enabled")
    email = normalize_email_address(body.email) if body.email else None
    phone = None
    if body.phone:
        try:
            phone = normalize_phone_e164(body.phone, settings.default_phone_country)
        except ValueError:
            phone = body.phone.strip()[:40] or None
    if not email and not phone:
        raise HTTPException(status_code=400, detail="email or phone is required")
    membership = loyalty_svc.find_membership_by_contact(
        session, tenant_id=tenant_id, email=email, phone=phone
    )
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    pass_info = loyalty_wallet.prepare_passes_on_join(
        session, membership=membership, program=program, tenant=tenant
    )
    session.commit()
    session.refresh(membership)
    payload = {
        "ok": True,
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=True, program=program
        ),
        "wallet": pass_info.get("wallet")
        or loyalty_svc.wallet_pass_status(program, include_detail=False),
    }
    if pass_info.get("apple_pkpass_path"):
        payload["apple_pkpass_path"] = pass_info["apple_pkpass_path"]
    if pass_info.get("google_save_url"):
        payload["google_save_url"] = pass_info["google_save_url"]
    return payload


@app.get("/public/loyalty/members/{member_token}")
@public_menu_ip_limit()
def public_loyalty_balance(
    request: Request,
    response: Response,
    member_token: str,
    session: Session = Depends(get_session),
) -> dict:
    membership = session.exec(
        select(models.LoyaltyMembership).where(
            models.LoyaltyMembership.member_token == member_token
        )
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    return {
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=False, program=program
        ),
        "program": loyalty_svc.program_to_dict(program) if program else None,
        "wallet": loyalty_svc.wallet_pass_status(program, include_detail=False),
    }


@app.get("/public/loyalty/members/{member_token}/wallet")
@public_menu_ip_limit()
def public_loyalty_wallet_status(
    request: Request,
    response: Response,
    member_token: str,
    session: Session = Depends(get_session),
) -> dict:
    membership = session.exec(
        select(models.LoyaltyMembership).where(
            models.LoyaltyMembership.member_token == member_token
        )
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    status_payload = loyalty_svc.wallet_pass_status(program, include_detail=False)
    status_payload["membership_id"] = membership.id
    if status_payload.get("apple_wallet_available"):
        status_payload["apple_pkpass_path"] = (
            f"/public/loyalty/members/{member_token}/wallet/apple.pkpass"
        )
    if status_payload.get("google_wallet_available") and getattr(
        membership, "google_loyalty_object_id", None
    ):
        try:
            status_payload["google_save_url"] = loyalty_wallet.google_save_url(
                membership.google_loyalty_object_id  # type: ignore[arg-type]
            )
        except Exception:
            pass
    elif status_payload.get("google_wallet_available"):
        tenant = session.get(models.Tenant, membership.tenant_id)
        if program and tenant:
            oid = loyalty_wallet.ensure_google_loyalty_object(
                session, membership=membership, program=program, tenant=tenant
            )
            session.commit()
            if oid:
                try:
                    status_payload["google_save_url"] = loyalty_wallet.google_save_url(oid)
                except Exception:
                    pass
    return status_payload


@app.get("/public/loyalty/members/{member_token}/wallet/apple.pkpass")
@public_menu_ip_limit()
def public_loyalty_apple_pkpass(
    request: Request,
    response: Response,
    member_token: str,
    session: Session = Depends(get_session),
):
    """Download a signed Apple Wallet .pkpass when platform certs are configured."""
    membership = session.exec(
        select(models.LoyaltyMembership).where(
            models.LoyaltyMembership.member_token == member_token
        )
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    tenant = session.get(models.Tenant, membership.tenant_id)
    if not program or not tenant:
        raise HTTPException(status_code=404, detail="Membership not found")
    status = loyalty_svc.wallet_pass_status(program, include_detail=False)
    if not status.get("apple_wallet_available"):
        raise HTTPException(
            status_code=503,
            detail="Apple Wallet passes are not available",
        )
    try:
        data = loyalty_wallet.build_pkpass_bytes(
            membership=membership, program=program, tenant=tenant
        )
        session.add(membership)
        session.commit()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to build pass: {exc}") from exc
    return Response(
        content=data,
        media_type="application/vnd.apple.pkpass",
        headers={
            "Content-Disposition": f'attachment; filename="loyalty-{membership.id}.pkpass"',
        },
    )


@app.get("/public/loyalty/members/{member_token}/wallet/google")
@public_menu_ip_limit()
def public_loyalty_google_save(
    request: Request,
    response: Response,
    member_token: str,
    session: Session = Depends(get_session),
) -> dict:
    """Return Google Wallet save URL (JWT) when issuer is configured."""
    membership = session.exec(
        select(models.LoyaltyMembership).where(
            models.LoyaltyMembership.member_token == member_token
        )
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Membership not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    tenant = session.get(models.Tenant, membership.tenant_id)
    if not program or not tenant:
        raise HTTPException(status_code=404, detail="Membership not found")
    status = loyalty_svc.wallet_pass_status(program, include_detail=False)
    if not status.get("google_wallet_available"):
        raise HTTPException(
            status_code=503,
            detail="Google Wallet passes are not available",
        )
    oid = loyalty_wallet.ensure_google_loyalty_object(
        session, membership=membership, program=program, tenant=tenant
    )
    session.commit()
    if not oid:
        raise HTTPException(status_code=503, detail="Could not create Google Wallet object")
    try:
        save_url = loyalty_wallet.google_save_url(oid)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to build save URL: {exc}") from exc
    return {"ok": True, "google_save_url": save_url, "object_id": oid}


# ---- PassKit web service (Apple Wallet push-update) ----
# webServiceURL = {PUBLIC_APP_BASE_URL}{ROOT_PATH}/public/passkit


class _PassKitRegisterBody(_BaseModel):
    pushToken: str = Field(min_length=1, max_length=255)


@app.post(
    "/public/passkit/v1/devices/{device_library_identifier}/registrations/"
    "{pass_type_identifier}/{serial_number}"
)
def passkit_register_device(
    device_library_identifier: str,
    pass_type_identifier: str,
    serial_number: str,
    body: _PassKitRegisterBody,
    request: Request,
    session: Session = Depends(get_session),
):
    membership = loyalty_wallet.membership_by_apple_serial(session, serial_number)
    if not membership:
        raise HTTPException(status_code=404, detail="Pass not found")
    auth = request.headers.get("Authorization")
    if not loyalty_wallet.verify_apple_pass_auth(membership, auth):
        raise HTTPException(status_code=401, detail="Unauthorized")
    if pass_type_identifier != (settings.loyalty_apple_pass_type_id or "").strip():
        raise HTTPException(status_code=404, detail="Pass type not found")
    already = session.exec(
        select(models.LoyaltyAppleDevice).where(
            models.LoyaltyAppleDevice.membership_id == membership.id,
            models.LoyaltyAppleDevice.device_library_identifier == device_library_identifier,
        )
    ).first()
    loyalty_wallet.register_apple_device(
        session,
        membership=membership,
        device_library_identifier=device_library_identifier,
        push_token=body.pushToken,
    )
    session.commit()
    return Response(status_code=200 if already else 201)


@app.delete(
    "/public/passkit/v1/devices/{device_library_identifier}/registrations/"
    "{pass_type_identifier}/{serial_number}"
)
def passkit_unregister_device(
    device_library_identifier: str,
    pass_type_identifier: str,
    serial_number: str,
    request: Request,
    session: Session = Depends(get_session),
):
    membership = loyalty_wallet.membership_by_apple_serial(session, serial_number)
    if not membership:
        raise HTTPException(status_code=404, detail="Pass not found")
    auth = request.headers.get("Authorization")
    if not loyalty_wallet.verify_apple_pass_auth(membership, auth):
        raise HTTPException(status_code=401, detail="Unauthorized")
    loyalty_wallet.unregister_apple_device(
        session,
        membership=membership,
        device_library_identifier=device_library_identifier,
    )
    session.commit()
    return Response(status_code=200)


@app.get(
    "/public/passkit/v1/devices/{device_library_identifier}/registrations/{pass_type_identifier}"
)
def passkit_list_updatable_passes(
    device_library_identifier: str,
    pass_type_identifier: str,
    passesUpdatedSince: str | None = None,
    session: Session = Depends(get_session),
):
    serials, last_updated = loyalty_wallet.apple_serials_updated_since(
        session,
        device_library_identifier=device_library_identifier,
        pass_type_id=pass_type_identifier,
        passes_updated_since=passesUpdatedSince,
    )
    if not serials:
        return Response(status_code=204)
    return {"serialNumbers": serials, "lastUpdated": last_updated}


@app.get("/public/passkit/v1/passes/{pass_type_identifier}/{serial_number}")
def passkit_get_latest_pass(
    pass_type_identifier: str,
    serial_number: str,
    request: Request,
    session: Session = Depends(get_session),
):
    membership = loyalty_wallet.membership_by_apple_serial(session, serial_number)
    if not membership:
        raise HTTPException(status_code=404, detail="Pass not found")
    auth = request.headers.get("Authorization")
    if not loyalty_wallet.verify_apple_pass_auth(membership, auth):
        raise HTTPException(status_code=401, detail="Unauthorized")
    if pass_type_identifier != (settings.loyalty_apple_pass_type_id or "").strip():
        raise HTTPException(status_code=404, detail="Pass type not found")
    program = session.get(models.LoyaltyProgram, membership.program_id)
    tenant = session.get(models.Tenant, membership.tenant_id)
    if not program or not tenant:
        raise HTTPException(status_code=404, detail="Pass not found")
    data = loyalty_wallet.build_pkpass_bytes(
        membership=membership, program=program, tenant=tenant
    )
    session.commit()
    return Response(
        content=data,
        media_type="application/vnd.apple.pkpass",
        headers={
            "Last-Modified": datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
        },
    )


@app.post("/public/passkit/v1/log")
def passkit_log() -> dict:
    return {"ok": True}


@app.get("/loyalty/program")
def get_loyalty_program(
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_READ))],
    session: Session = Depends(get_session),
) -> dict:
    program = loyalty_svc.get_or_create_program(session, current_user.tenant_id)
    session.commit()
    session.refresh(program)
    return {
        **loyalty_svc.program_to_dict(program),
        "wallet": loyalty_svc.wallet_pass_status(program),
        "join_path": f"/loyalty/{current_user.tenant_id}",
    }


@app.put("/loyalty/program")
def update_loyalty_program(
    body: models.LoyaltyProgramUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    program = loyalty_svc.get_or_create_program(session, current_user.tenant_id)
    if body.enabled is not None:
        program.enabled = body.enabled
    if body.program_name is not None:
        name = body.program_name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="program_name cannot be empty")
        program.program_name = name[:120]
    if body.mode is not None:
        mode = body.mode.strip().lower()
        if mode not in ("points", "stamps"):
            raise HTTPException(status_code=400, detail="mode must be points or stamps")
        program.mode = mode
    if body.earn_units_per_order is not None:
        program.earn_units_per_order = body.earn_units_per_order
    if body.redemption_threshold is not None:
        program.redemption_threshold = body.redemption_threshold
    if body.reward_discount_cents is not None:
        program.reward_discount_cents = body.reward_discount_cents
    if body.birthday_bonus_units is not None:
        program.birthday_bonus_units = body.birthday_bonus_units
    if body.vip_silver_min_lifetime_units is not None:
        program.vip_silver_min_lifetime_units = body.vip_silver_min_lifetime_units
    if body.vip_gold_min_lifetime_units is not None:
        program.vip_gold_min_lifetime_units = body.vip_gold_min_lifetime_units
    if body.referral_bonus_units is not None:
        program.referral_bonus_units = body.referral_bonus_units
    if body.referral_invitee_bonus_units is not None:
        program.referral_invitee_bonus_units = body.referral_invitee_bonus_units
    if body.wallet_passes_enabled is not None:
        program.wallet_passes_enabled = body.wallet_passes_enabled
    silver = int(getattr(program, "vip_silver_min_lifetime_units", 0) or 0)
    gold = int(getattr(program, "vip_gold_min_lifetime_units", 0) or 0)
    if silver > 0 and gold > 0 and gold < silver:
        raise HTTPException(
            status_code=400,
            detail="vip_gold_min_lifetime_units must be >= vip_silver_min_lifetime_units",
        )
    program.updated_at = datetime.now(timezone.utc)
    session.add(program)
    session.commit()
    session.refresh(program)
    return loyalty_svc.program_to_dict(program)


@app.get("/loyalty/memberships")
def list_loyalty_memberships(
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_READ))],
    session: Session = Depends(get_session),
    search: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    q = select(models.LoyaltyMembership).where(
        models.LoyaltyMembership.tenant_id == current_user.tenant_id
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.where(
            (models.LoyaltyMembership.display_name.ilike(term))
            | (models.LoyaltyMembership.email.ilike(term))
            | (models.LoyaltyMembership.phone.ilike(term))
        )
    q = q.order_by(models.LoyaltyMembership.joined_at.desc()).limit(limit)
    rows = session.exec(q).all()
    program = loyalty_svc.get_program(session, current_user.tenant_id)
    return [
        loyalty_svc.membership_to_dict(m, include_token=True, program=program) for m in rows
    ]


@app.get("/loyalty/memberships/{membership_id}")
def get_loyalty_membership(
    membership_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_READ))],
    session: Session = Depends(get_session),
) -> dict:
    membership = session.get(models.LoyaltyMembership, membership_id)
    if not membership or membership.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Membership not found")
    entries = session.exec(
        select(models.LoyaltyLedgerEntry)
        .where(models.LoyaltyLedgerEntry.membership_id == membership_id)
        .order_by(models.LoyaltyLedgerEntry.created_at.desc())
        .limit(50)
    ).all()
    program = loyalty_svc.get_program(session, current_user.tenant_id)
    return {
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=True, program=program
        ),
        "ledger": [loyalty_svc.ledger_to_dict(e) for e in entries],
    }


@app.post("/loyalty/memberships/{membership_id}/adjust")
def adjust_loyalty_membership(
    membership_id: int,
    body: models.LoyaltyAdjustCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    membership = session.get(models.LoyaltyMembership, membership_id)
    if not membership or membership.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Membership not found")
    entry = loyalty_svc.adjust_balance(
        session,
        membership=membership,
        delta_units=body.delta_units,
        note=body.note,
        created_by_user_id=current_user.id,  # type: ignore[arg-type]
    )
    session.commit()
    session.refresh(membership)
    program = loyalty_svc.get_program(session, current_user.tenant_id)
    return {
        "membership": loyalty_svc.membership_to_dict(
            membership, include_token=True, program=program
        ),
        "entry": loyalty_svc.ledger_to_dict(entry),
    }


@app.delete("/loyalty/memberships/{membership_id}")
def delete_loyalty_membership(
    membership_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Hard-delete a loyalty membership (tenant-scoped). Ledger/devices cascade; orders unlink."""
    membership = session.get(models.LoyaltyMembership, membership_id)
    if not membership or membership.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Membership not found")
    session.delete(membership)
    session.commit()
    return {"ok": True, "id": membership_id}


@app.put("/orders/{order_id}/loyalty-membership")
def set_order_loyalty_membership(
    order_id: int,
    body: models.OrderLoyaltyMembershipSet,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_REDEEM))],
    session: Session = Depends(get_session),
) -> dict:
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.paid_at or order.status == models.OrderStatus.paid:
        raise HTTPException(status_code=400, detail="Cannot change loyalty member on a paid order")
    mid = body.loyalty_membership_id
    if mid is not None:
        membership = session.get(models.LoyaltyMembership, mid)
        if not membership or membership.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Membership not found")
        order.loyalty_membership_id = mid
    else:
        order.loyalty_membership_id = None
    session.add(order)
    session.commit()
    return {
        "order_id": order.id,
        "loyalty_membership_id": order.loyalty_membership_id,
        "loyalty_discount_cents": order.loyalty_discount_cents,
        "loyalty_units_redeemed": order.loyalty_units_redeemed,
    }


@app.post("/orders/{order_id}/loyalty/redeem")
def redeem_loyalty_on_order(
    order_id: int,
    body: models.LoyaltyRedeemCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.LOYALTY_REDEEM))],
    session: Session = Depends(get_session),
) -> dict:
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")

    membership: models.LoyaltyMembership | None = None
    if body.membership_id is not None:
        membership = session.get(models.LoyaltyMembership, body.membership_id)
    elif body.member_token:
        membership = session.exec(
            select(models.LoyaltyMembership).where(
                models.LoyaltyMembership.member_token == body.member_token,
                models.LoyaltyMembership.tenant_id == current_user.tenant_id,
            )
        ).first()
    elif order.loyalty_membership_id:
        membership = session.get(models.LoyaltyMembership, order.loyalty_membership_id)

    if not membership or membership.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Membership not found")

    result = loyalty_svc.redeem_on_order(
        session,
        order=order,
        membership=membership,
        created_by_user_id=current_user.id,
    )
    session.commit()
    return result


# ============ AUTH ============


class OnboardingStarterProductItem(_BaseModel):
    name: str
    price_cents: int | None = None
    enabled: bool = True


class OnboardingStarterProductsBody(_BaseModel):
    products: list[OnboardingStarterProductItem]


@app.post("/register")
@limiter.limit(f"{getattr(settings, 'rate_limit_register_per_hour', 3)}/hour")
async def register(
    request: Request,
    tenant_name: str,
    email: str,
    password: str,
    full_name: str | None = None,
    address: str | None = None,
    phone: str | None = None,
    maps_url: str | None = None,
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    try:
        email = normalize_signup_email(email)
    except ValueError as exc:
        code = (
            "email_domain_not_allowed"
            if str(exc) == "email_domain_not_allowed"
            else "invalid_email"
        )
        raise HTTPException(status_code=400, detail=api_error_payload(code, lang))
    existing_user = session.exec(
        select(models.User).where(models.User.email == email)
    ).first()
    if existing_user:
        raise HTTPException(
            status_code=400, detail=api_error_payload("email_already_registered", lang)
        )

    # Virgin deployment: if exactly one tenant exists and has no users, first registrant becomes its owner
    from .saas_billing import initial_status_for_new_tenant

    tenant = owner_signup_svc.get_virgin_bootstrap_tenant(session)
    if tenant is None:
        tenant = models.Tenant(
            name=tenant_name,
            ui_modules=new_tenant_ui_modules_stored(),
            saas_subscription_status=initial_status_for_new_tenant(),
        )
        session.add(tenant)
        session.commit()
        session.refresh(tenant)

    if address and str(address).strip():
        tenant.address = str(address).strip()
    if phone and str(phone).strip():
        try:
            tenant.phone = normalize_phone_e164(phone, settings.default_phone_country)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))
    if maps_url and str(maps_url).strip():
        from .onboarding import assign_maps_url

        normalized_maps = _normalize_public_http_url(str(maps_url).strip())
        if normalized_maps:
            assign_maps_url(tenant, normalized_maps)
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    hashed_password = security.get_password_hash(password)
    user = models.User(
        email=email,
        hashed_password=hashed_password,
        full_name=full_name,
        tenant_id=tenant.id,
        role=models.UserRole.owner,  # First user of a tenant is always the owner
        email_verified=False,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    email_sent = await owner_signup_svc.issue_and_send_owner_code(user, session, lang)

    # JSONResponse so slowapi can inject rate-limit headers (sync + headers_enabled)
    return JSONResponse(
        content={
            "status": "created",
            "tenant_id": tenant.id,
            "email": email,
            "email_verified": False,
            "verification_required": True,
            "verification_email_sent": email_sent,
        },
        status_code=status.HTTP_201_CREATED,
    )


@app.post("/register/verify-email")
@limiter.limit(f"{getattr(settings, 'rate_limit_password_reset_per_hour', 5)}/hour")
async def register_verify_email(
    request: Request,
    body: models.OwnerSignupVerifyBody,
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Confirm restaurant owner email with the 6-digit code from signup mail (#442)."""
    try:
        email = normalize_email_address(body.email)
    except ValueError:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))
    code = (body.code or "").strip()
    if len(code) != 6 or not code.isdigit():
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("owner_signup_verification_invalid", lang),
        )

    user = session.exec(select(models.User).where(models.User.email == email)).first()
    if (
        not user
        or user.role != models.UserRole.owner
        or user.tenant_id is None
        or not user.email_verification_code_hash
    ):
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("owner_signup_verification_invalid", lang),
        )
    if owner_signup_svc.code_is_expired(user.email_verification_sent_at):
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("owner_signup_verification_invalid", lang),
        )
    if owner_signup_svc.hash_code(code) != user.email_verification_code_hash:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("owner_signup_verification_invalid", lang),
        )

    user.email_verified = True
    user.email_verification_code_hash = None
    user.email_verification_sent_at = None
    # Monthly feature digest (#453): subscribed by default; opaque unsub token for later mail.
    user.feature_digest_subscribed = True
    if not (getattr(user, "feature_digest_unsub_token", None) or "").strip():
        feature_digest_svc.ensure_unsub_token(user, session, commit=False)
    session.add(user)
    session.commit()
    session.refresh(user)

    tenant = session.get(models.Tenant, user.tenant_id) if user.tenant_id else None
    await owner_signup_svc.notify_platform_of_verified_owner(
        owner_email=user.email,
        tenant_id=user.tenant_id,
        tenant_name=tenant.name if tenant else None,
        lang=lang,
    )

    return JSONResponse(
        content={
            "status": "ok",
            "email": user.email,
            "tenant_id": user.tenant_id,
            "email_verified": True,
        }
    )


@app.post("/register/resend-verification")
@limiter.limit(f"{getattr(settings, 'rate_limit_password_reset_per_hour', 5)}/hour")
async def register_resend_verification(
    request: Request,
    body: models.OwnerSignupResendBody,
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Always return ok to avoid email enumeration; send only when owner is unverified."""
    # JSONResponse so slowapi can inject rate-limit headers (headers_enabled)
    msg = get_message("owner_signup_verification_resent", lang)
    try:
        email = normalize_email_address(body.email)
    except ValueError:
        return JSONResponse(content={"status": "ok", "message": msg})

    user = owner_signup_svc.find_unverified_owner_by_email(session, email)
    if user is None:
        return JSONResponse(content={"status": "ok", "message": msg})
    await owner_signup_svc.issue_and_send_owner_code(user, session, lang)
    return JSONResponse(content={"status": "ok", "message": msg})


@app.post("/onboarding/starter-products")
@limiter.limit(f"{getattr(settings, 'rate_limit_register_per_hour', 10)}/hour", key_func=_rate_limit_key_user)
def onboarding_starter_products(
    request: Request,
    body: OnboardingStarterProductsBody,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Create or update default beverage products during guided signup (idempotent)."""
    from .onboarding import STARTER_PRODUCTS, seed_starter_products

    if not body.products:
        raise HTTPException(status_code=400, detail="At least one product selection is required")
    for item in body.products:
        if item.name.strip() not in STARTER_PRODUCTS:
            raise HTTPException(status_code=400, detail=f"Unknown starter product: {item.name}")

    products = seed_starter_products(
        session,
        current_user.tenant_id,
        [p.model_dump() for p in body.products],
    )
    return JSONResponse(
        content={
            "status": "ok",
            "products": [
                {
                    "id": p.id,
                    "name": p.name,
                    "price_cents": p.price_cents,
                    "image_filename": p.image_filename,
                }
                for p in products
            ],
        }
    )


# ============ OWNER ONBOARDING CHECKLIST (#463) ============


@app.get("/tenant/onboarding-checklist")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def get_onboarding_checklist(
    request: Request,
    response: Response,
    current_user: Annotated[
        models.User, Depends(require_role(models.UserRole.owner, models.UserRole.admin))
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Computed setup checklist for owner/admin (tenant-scoped readiness)."""
    from .onboarding_checklist import build_onboarding_checklist

    if current_user.tenant_id is None:
        raise HTTPException(status_code=400, detail="No tenant")
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return build_onboarding_checklist(session, tenant, current_user)


@app.post("/users/me/onboarding-checklist/dismiss")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def dismiss_onboarding_checklist_endpoint(
    request: Request,
    response: Response,
    current_user: Annotated[
        models.User, Depends(require_role(models.UserRole.owner, models.UserRole.admin))
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Per-user dismiss of the home checklist (re-open from Settings → Setup)."""
    from .onboarding_checklist import dismiss_onboarding_checklist

    user = session.get(models.User, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    dismissed_at = dismiss_onboarding_checklist(user)
    session.add(user)
    session.commit()
    return {"dismissed": True, "dismissed_at": dismissed_at.isoformat()}


@app.post("/users/me/onboarding-checklist/undismiss")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def undismiss_onboarding_checklist_endpoint(
    request: Request,
    response: Response,
    current_user: Annotated[
        models.User, Depends(require_role(models.UserRole.owner, models.UserRole.admin))
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Clear per-user dismiss so the checklist can show on staff home again."""
    from .onboarding_checklist import undismiss_onboarding_checklist

    user = session.get(models.User, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    undismiss_onboarding_checklist(user)
    session.add(user)
    session.commit()
    return {"dismissed": False, "dismissed_at": None}


@app.post("/register/provider")
@limiter.limit(f"{getattr(settings, 'rate_limit_register_per_hour', 3)}/hour")
def register_provider(
    request: Request,
    body: models.ProviderRegister,
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Provider self-registration: creates Provider and first provider user."""
    try:
        norm_email = normalize_signup_email(body.email)
    except ValueError as exc:
        code = (
            "email_domain_not_allowed"
            if str(exc) == "email_domain_not_allowed"
            else "invalid_email"
        )
        raise HTTPException(status_code=400, detail=api_error_payload(code, lang))
    norm_phone = body.phone
    if norm_phone and str(norm_phone).strip():
        try:
            norm_phone = normalize_phone_e164(norm_phone, settings.default_phone_country)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))
    existing = session.exec(
        select(models.User).where(models.User.email == norm_email)
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("email_already_registered", lang),
        )
    existing_provider = session.exec(
        select(models.Provider).where(models.Provider.name == body.provider_name)
    ).first()
    if existing_provider:
        raise HTTPException(
            status_code=400,
            detail="Provider name already registered",
        )
    provider = models.Provider(
        name=body.provider_name,
        is_active=True,
        full_company_name=body.full_company_name,
        address=body.address,
        tax_number=body.tax_number,
        phone=norm_phone,
        email=norm_email,
        bank_iban=body.bank_iban,
        bank_bic=body.bank_bic,
        bank_name=body.bank_name,
        bank_account_holder=body.bank_account_holder,
    )
    session.add(provider)
    session.commit()
    session.refresh(provider)
    hashed_password = security.get_password_hash(body.password)
    user = models.User(
        email=norm_email,
        hashed_password=hashed_password,
        full_name=body.full_name,
        tenant_id=None,
        provider_id=provider.id,
        role=models.UserRole.provider,
    )
    session.add(user)
    session.commit()
    return JSONResponse(
        content={"status": "created", "provider_id": provider.id, "email": norm_email},
        status_code=status.HTTP_201_CREATED,
    )


def _token_data_for_user(user: models.User) -> dict:
    """Build JWT payload for user (tenant, provider, or platform operator)."""
    is_platform = user.role == models.UserRole.platform_operator
    return {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
        "is_platform_operator": is_platform,
    }


def _record_login_event(session: Session, user: models.User, scope: str | None) -> None:
    """Password / OTP success path; delegates to shared login_events helper (#552)."""
    from . import login_events as login_events_svc

    login_events_svc.record_login_success(
        session, user, scope=scope, method="password"
    )


def _record_login_failure(
    session: Session,
    *,
    email: str,
    user: models.User | None,
    tenant_id_hint: int | None,
    scope: str | None,
) -> None:
    """Owner-visible failed login when we can attribute a tenant. No password stored."""
    tid = user.tenant_id if user is not None else tenant_id_hint
    if tid is None:
        logging.getLogger("pos.access").warning(
            "login_fail scope=%s email_hint=%s tenant=-",
            scope or "-",
            tenant_activity_svc.mask_email(email),
        )
        return
    tenant_activity_svc.record_activity(
        session,
        tenant_id=int(tid),
        actor_user_id=user.id if user is not None else None,
        action=tenant_activity_svc.ACTION_LOGIN_FAIL,
        summary=f"Failed login ({scope or 'tenant'}) for {tenant_activity_svc.mask_email(email)}",
        payload={
            "scope": scope or "tenant",
            "email_hint": tenant_activity_svc.mask_email(email),
            "user_found": user is not None,
            "role": user.role.value if user is not None and user.role else None,
        },
    )
    try:
        session.commit()
    except Exception:
        session.rollback()
        logging.getLogger(__name__).exception("login_fail activity commit failed")


@app.get("/captcha/challenge")
@limiter.limit("30/minute")
def get_login_captcha_challenge(request: Request, response: Response) -> dict:
    """Self-hosted SVG CAPTCHA challenge for login (#452). No third-party provider."""
    if not login_captcha.is_enabled():
        raise HTTPException(status_code=404, detail="CAPTCHA disabled")
    return login_captcha.create_challenge()


@app.post("/token")
@limiter.limit(f"{getattr(settings, 'rate_limit_login_per_15min', 5)}/15 minutes")
def login_for_access_token(
    request: Request,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    captcha_id: Annotated[str | None, Form()] = None,
    captcha_answer: Annotated[str | None, Form()] = None,
    tenant_id: int | None = Query(None, description="Optional tenant id from tenant picker"),
    scope: str | None = Query(None, description="Login scope: 'provider' for provider portal, 'courier' for courier portal, 'platform' for platform operator"),
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    client_key = login_captcha.client_key_from_request(request)
    if login_captcha.requires_captcha(client_key):
        if not login_captcha.verify_and_consume(captcha_id, captcha_answer):
            code = "captcha_invalid" if (captcha_id or captcha_answer) else "captcha_required"
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "detail": api_error_payload(code, lang),
                    "require_captcha": True,
                    "captcha": login_captcha.create_challenge(),
                },
            )

    statement = select(models.User).where(models.User.email == form_data.username)
    if scope == "provider":
        statement = statement.where(
            models.User.provider_id.is_not(None),
            models.User.tenant_id.is_(None),
        )
    elif scope == "courier":
        statement = statement.where(
            models.User.role == models.UserRole.courier,
            models.User.tenant_id.is_not(None),
        )
    elif scope == "platform":
        statement = statement.where(
            models.User.role == models.UserRole.platform_operator,
            models.User.tenant_id.is_(None),
            models.User.provider_id.is_(None),
        )
    elif tenant_id is not None:
        statement = statement.where(models.User.tenant_id == tenant_id)
    user = session.exec(statement).first()

    if not user or not security.verify_password(
        form_data.password, user.hashed_password
    ):
        login_captcha.record_failure(client_key)
        _record_login_failure(
            session,
            email=form_data.username,
            user=user,
            tenant_id_hint=tenant_id,
            scope=scope,
        )
        content: dict[str, Any] = {
            "detail": api_error_payload("incorrect_username_or_password", lang),
        }
        if login_captcha.requires_captcha(client_key):
            content["require_captcha"] = True
            content["captcha"] = login_captcha.create_challenge()
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content=content,
            headers={"WWW-Authenticate": "Bearer"},
        )

    gate = owner_signup_svc.owner_email_gate_blocks_login(session, user)
    if gate:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=api_error_payload(gate, lang),
        )

    login_captcha.clear_failures(client_key)

    # If OTP is enabled, require second factor; do not issue tokens yet
    if getattr(user, "otp_enabled", False) and getattr(user, "otp_secret", None):
        token_data = _token_data_for_user(user)
        temp_token = security.create_otp_pending_token(token_data)
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": api_error_payload("otp_required", lang),
                "require_otp": True,
                "temp_token": temp_token,
            },
        )

    token_data = _token_data_for_user(user)

    access_token = security.create_access_token(
        data=token_data,
        expires_delta=security.timedelta(minutes=settings.access_token_expire_minutes),
    )

    _record_login_event(session, user, scope)
    refresh_token = security.issue_refresh_token(session, user, token_data)

    response = JSONResponse(content={"status": "success", "message": "Logged in"})
    security.set_access_cookie(response, access_token)
    security.set_refresh_cookie(response, refresh_token)
    return response


class OTPVerifyBody(_BaseModel):
    """Body for POST /token/otp: exchange temp token + OTP code for real tokens."""
    temp_token: str
    code: str


@app.post("/token/otp")
@limiter.limit(f"{getattr(settings, 'rate_limit_login_per_15min', 5)}/15 minutes")
def login_with_otp(
    request: Request,
    body: OTPVerifyBody,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> JSONResponse:
    """After password login returned require_otp, submit OTP code to get access and refresh tokens."""
    try:
        payload = security.decode_otp_pending_token(body.temp_token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("otp_session_expired", lang),
        )
    email = payload.get("sub")
    tenant_id = payload.get("tenant_id")
    provider_id = payload.get("provider_id")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("otp_token_invalid", lang),
        )
    statement = select(models.User).where(models.User.email == email)
    if tenant_id is not None:
        statement = statement.where(models.User.tenant_id == tenant_id)
    elif provider_id is not None:
        statement = statement.where(models.User.provider_id == provider_id)
    elif payload.get("is_platform_operator"):
        statement = (
            statement.where(models.User.role == models.UserRole.platform_operator)
            .where(models.User.tenant_id.is_(None))
            .where(models.User.provider_id.is_(None))
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("otp_token_invalid", lang),
        )
    user = session.exec(statement).first()
    if not user or not getattr(user, "otp_secret", None) or not getattr(user, "otp_enabled", False):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("otp_session_invalid", lang),
        )
    import pyotp

    code_ok = False
    raw_code = (body.code or "").strip()
    if otp_recovery.looks_like_totp_code(raw_code):
        totp = pyotp.TOTP(user.otp_secret)
        code_ok = bool(totp.verify(raw_code, valid_window=1))
    else:
        # Single-use recovery code (#400); mark consumed only on success path below.
        code_ok = otp_recovery.try_consume_recovery_code(session, user.id, raw_code)
        if code_ok:
            session.commit()
    if not code_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("invalid_otp_code", lang),
        )
    gate = owner_signup_svc.owner_email_gate_blocks_login(session, user)
    if gate:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=api_error_payload(gate, lang),
        )
    token_data = _token_data_for_user(user)
    access_token = security.create_access_token(
        data=token_data,
        expires_delta=security.timedelta(minutes=settings.access_token_expire_minutes),
    )
    login_scope = "platform" if payload.get("is_platform_operator") else (
        "provider" if provider_id is not None else "tenant"
    )
    _record_login_event(session, user, login_scope)
    refresh_token = security.issue_refresh_token(session, user, token_data)
    response = JSONResponse(content={"status": "success", "message": "Logged in"})
    security.set_access_cookie(response, access_token)
    security.set_refresh_cookie(response, refresh_token)
    return response


@app.post("/logout")
def logout(
    request: Request,
    session: Session = Depends(get_session),
):
    security.revoke_refresh_family_from_raw(session, request.cookies.get("refresh_token"))
    response = JSONResponse(content={"status": "success", "message": "Logged out"})
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/")
    return response


def _password_reset_token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _resolve_user_for_password_reset(
    session: Session,
    email: str,
    tenant_id: int | None,
    scope: str | None,
) -> models.User | None:
    statement = select(models.User).where(models.User.email == email)
    if scope == "provider":
        statement = statement.where(
            models.User.provider_id.is_not(None),
            models.User.tenant_id.is_(None),
        )
    elif tenant_id is not None:
        statement = statement.where(models.User.tenant_id == tenant_id)
    return session.exec(statement).first()


class PasswordResetRequestBody(_BaseModel):
    email: str
    tenant_id: int | None = None
    scope: str | None = None


class PasswordResetConfirmBody(_BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=256)


@app.post("/password-reset/request")
@limiter.limit(f"{getattr(settings, 'rate_limit_password_reset_per_hour', 5)}/hour")
async def password_reset_request(
    request: Request,
    response: Response,
    body: PasswordResetRequestBody,
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Request a password reset email. Response is always generic (no email enumeration)."""
    if body.scope is not None and body.scope != "provider":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid scope",
        )
    try:
        email = normalize_email_address(body.email)
    except ValueError:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))
    base = (settings.public_app_base_url or "").strip().rstrip("/")
    if not base:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=api_error_payload("password_reset_not_configured", lang),
        )
    user = _resolve_user_for_password_reset(session, email, body.tenant_id, body.scope)
    msg = get_message("password_reset_sent", lang)
    if not user:
        return JSONResponse({"status": "ok", "message": msg})
    pending = session.exec(
        select(models.PasswordResetToken).where(
            models.PasswordResetToken.user_id == user.id,
            models.PasswordResetToken.used_at.is_(None),
        )
    ).all()
    for pr in pending:
        session.delete(pr)
    raw = secrets.token_urlsafe(32)
    th = _password_reset_token_hash(raw)
    exp = datetime.now(timezone.utc) + timedelta(
        minutes=settings.password_reset_token_expire_minutes
    )
    prt = models.PasswordResetToken(user_id=user.id, token_hash=th, expires_at=exp)
    session.add(prt)
    session.commit()
    session.refresh(prt)
    reset_url = f"{base}/reset-password?token={quote(raw, safe='')}"
    tenant_for_smtp = None
    if user.tenant_id is not None:
        tenant_for_smtp = session.get(models.Tenant, user.tenant_id)
        if tenant_for_smtp is not None:
            session.expunge(tenant_for_smtp)
    user_email = user.email
    user_id = user.id
    prt_id = prt.id
    # Release pool connection before SMTP (avoid idle-in-transaction #490).
    release_db_session(session)
    sent = await email_svc.send_password_reset_email(
        user_email, reset_url, tenant=tenant_for_smtp, lang=lang
    )
    if not sent:
        logger.warning(
            "password reset: email was not sent (check SMTP / tenant email settings); user_id=%s",
            user_id,
        )
        with Session(engine) as cleanup:
            row = cleanup.get(models.PasswordResetToken, prt_id)
            if row is not None and row.used_at is None:
                cleanup.delete(row)
                cleanup.commit()
    return JSONResponse({"status": "ok", "message": msg})


@app.post("/password-reset/confirm")
@limiter.limit(f"{getattr(settings, 'rate_limit_password_reset_per_hour', 5)}/hour")
def password_reset_confirm(
    request: Request,
    response: Response,
    body: PasswordResetConfirmBody,
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    """Set a new password using a one-time token from the reset email."""
    raw = (body.token or "").strip()
    th = _password_reset_token_hash(raw)
    row = session.exec(
        select(models.PasswordResetToken).where(
            models.PasswordResetToken.token_hash == th
        )
    ).first()
    now = datetime.now(timezone.utc)
    if row is None or row.used_at is not None or row.expires_at < now:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("password_reset_invalid", lang),
        )
    user = session.get(models.User, row.user_id)
    if user is None:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("password_reset_invalid", lang),
        )
    row.used_at = now
    user.hashed_password = security.get_password_hash(body.new_password)
    user.token_version = (user.token_version or 0) + 1
    security.revoke_all_refresh_families(session, user.id)
    session.add(row)
    session.add(user)
    session.commit()
    return {"status": "ok"}


@app.post("/refresh")
def refresh_access_token(
    request: Request,
    session: Session = Depends(get_session),
) -> JSONResponse:
    """
    Exchange a valid refresh token for a new access token and a rotated refresh token.
    Presenting a spent refresh token revokes that token family.
    """
    refresh_token = request.cookies.get("refresh_token")
    
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No refresh token provided",
        )
    
    user, new_refresh = security.rotate_refresh_token(session, refresh_token)
    token_data = _token_data_for_user(user)
    
    access_token = security.create_access_token(
        data=token_data,
        expires_delta=security.timedelta(minutes=settings.access_token_expire_minutes),
    )
    
    response = JSONResponse(content={"status": "success", "message": "Token refreshed"})
    security.set_access_cookie(response, access_token)
    security.set_refresh_cookie(response, new_refresh)
    return response


@app.get("/ws-token")
def get_ws_token(
    request: Request,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
) -> dict:
    """Return the current access token for WebSocket auth (query param). Cookie may not be sent on WS upgrade from some origins."""
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No access token")
    return {"access_token": token}


@app.get("/users/me", response_model=models.UserResponse | None)
def read_users_me(
    current_user: Annotated[models.User | None, Depends(security.get_current_user_optional)],
) -> models.UserResponse | None:
    """Current user when a valid session cookie is present; **200 with JSON `null`** when anonymous (no 401 noise for SPA bootstrap)."""
    if current_user is None:
        return None
    return models.UserResponse.from_user(current_user)


# ============ USER OTP (optional two-factor) ============


@app.get("/users/me/otp/status")
def get_otp_status(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Return OTP status, tenant enforce flag, and enrollment need (#400 / #481)."""
    enabled = getattr(current_user, "otp_enabled", False)
    remaining = 0
    if enabled and current_user.id is not None:
        remaining = otp_recovery.unused_recovery_code_count(session, current_user.id)
    tenant = (
        session.get(models.Tenant, current_user.tenant_id)
        if current_user.tenant_id is not None
        else None
    )
    require_staff = staff_otp_policy_svc.tenant_requires_staff_otp(tenant)
    enrollment = staff_otp_policy_svc.user_needs_otp_enrollment(current_user, tenant)
    return {
        "otp_enabled": enabled,
        "recovery_codes_remaining": remaining,
        "require_staff_otp": require_staff,
        "otp_enrollment_required": enrollment,
        "can_disable_otp": bool(enabled) and not require_staff,
    }


class OTPConfirmBody(_BaseModel):
    code: str


class OTPDisableBody(_BaseModel):
    """Disable OTP for the authenticated user by re-entering the account password (#401)."""

    password: str = Field(..., min_length=1, max_length=256)


class OTPRecoveryRegenerateBody(_BaseModel):
    """Regenerate recovery codes; requires account password (#400)."""

    password: str = Field(..., min_length=1, max_length=256)


@app.post("/users/me/otp/setup")
def otp_setup(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Generate a new OTP secret and return provisioning URI and secret for QR. OTP is not enabled until confirm is called."""
    import pyotp
    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret)
    issuer = "POS"
    label = current_user.email or "user"
    provisioning_uri = totp.provisioning_uri(name=label, issuer_name=issuer)
    # Store secret but do not enable OTP until user confirms with a code
    user = session.get(models.User, current_user.id)
    if user:
        user.otp_secret = secret
        user.otp_enabled = False
        otp_recovery.delete_recovery_codes_for_user(session, user.id)
        session.add(user)
        session.commit()
    return {"secret": secret, "provisioning_uri": provisioning_uri}


@app.post("/users/me/otp/confirm")
def otp_confirm(
    body: OTPConfirmBody,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Verify the OTP code, enable OTP, and return one-time recovery codes (#400)."""
    import pyotp
    user = session.get(models.User, current_user.id)
    if not user or not getattr(user, "otp_secret", None):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Run setup first")
    totp = pyotp.TOTP(user.otp_secret)
    if not totp.verify(body.code, valid_window=1):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired code")
    plain_codes = otp_recovery.generate_recovery_codes()
    otp_recovery.replace_recovery_codes(session, user.id, plain_codes)
    user.otp_enabled = True
    session.add(user)
    session.commit()
    return {
        "status": "ok",
        "otp_enabled": True,
        "recovery_codes": plain_codes,
    }


@app.post("/users/me/otp/recovery-codes/regenerate")
def otp_regenerate_recovery_codes(
    body: OTPRecoveryRegenerateBody,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Replace unused recovery codes after password re-entry. Plaintext returned once (#400)."""
    user = session.get(models.User, current_user.id)
    if not user or not getattr(user, "otp_enabled", False) or not getattr(user, "otp_secret", None):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP is not enabled",
        )
    if not security.verify_password(body.password.strip(), user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("incorrect_actor_password", lang),
        )
    plain_codes = otp_recovery.generate_recovery_codes()
    otp_recovery.replace_recovery_codes(session, user.id, plain_codes)
    session.commit()
    return {
        "status": "ok",
        "recovery_codes": plain_codes,
        "recovery_codes_remaining": len(plain_codes),
    }


@app.post("/users/me/otp/disable")
def otp_disable(
    body: OTPDisableBody,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Disable OTP for the current user after password re-entry (logged-in session; #401).

    Does not require a working authenticator code so lost-device lockout does not block disable.
    When tenant.require_staff_otp is on, disable is blocked - use reset instead (#481).
    """
    user = session.get(models.User, current_user.id)
    if not user or not getattr(user, "otp_secret", None):
        return {"status": "ok", "otp_enabled": False}
    tenant = (
        session.get(models.Tenant, user.tenant_id) if user.tenant_id is not None else None
    )
    if staff_otp_policy_svc.tenant_requires_staff_otp(tenant):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=api_error_payload("otp_disable_blocked_enforced", lang),
        )
    if not security.verify_password(body.password.strip(), user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("incorrect_actor_password", lang),
        )
    otp_recovery.delete_recovery_codes_for_user(session, user.id)
    user.otp_secret = None
    user.otp_enabled = False
    session.add(user)
    session.commit()
    return {"status": "ok", "otp_enabled": False}


@app.post("/users/me/otp/reset")
def otp_reset(
    body: OTPDisableBody,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Replace OTP secret after password re-entry (enforce-2FA friendly reset; #481)."""
    import pyotp

    user = session.get(models.User, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not security.verify_password(body.password.strip(), user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("incorrect_actor_password", lang),
        )
    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret)
    issuer = "POS"
    label = user.email or "user"
    provisioning_uri = totp.provisioning_uri(name=label, issuer_name=issuer)
    otp_recovery.delete_recovery_codes_for_user(session, user.id)
    user.otp_secret = secret
    user.otp_enabled = False
    session.add(user)
    session.commit()
    return {
        "status": "ok",
        "secret": secret,
        "provisioning_uri": provisioning_uri,
        "otp_enabled": False,
    }


# ============ STAFF WORK SESSION (clock in / out) ============


class WorkSessionClockBody(_BaseModel):
    """Optional venue QR token and GPS for clock actions when the tenant requires them."""

    clock_qr: str | None = None
    latitude: float | None = None
    longitude: float | None = None


def _tenant_requires_clock_qr(tenant: models.Tenant) -> bool:
    return bool((tenant.clock_qr_token_hash or "").strip())


def _verify_clock_qr_token(tenant: models.Tenant, body: WorkSessionClockBody | None) -> None:
    if not _tenant_requires_clock_qr(tenant):
        return
    token = (body.clock_qr if body else None) or None
    if not clock_qr_tokens_equal(tenant.clock_qr_token_hash, token):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or missing venue QR token",
        )


def _verify_clock_location_if_required(
    tenant: models.Tenant,
    body: WorkSessionClockBody | None,
) -> None:
    if not tenant.clock_qr_location_verify:
        return
    if tenant.latitude is None or tenant.longitude is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Venue coordinates must be set in Settings to require GPS for clock actions",
        )
    lat = body.latitude if body else None
    lon = body.longitude if body else None
    if lat is None or lon is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Location permission required for clock at this venue",
        )
    distance = haversine_distance(
        float(tenant.latitude),
        float(tenant.longitude),
        float(lat),
        float(lon),
    )
    radius = float(tenant.location_radius_meters or 100)
    if distance > radius:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Clock action blocked: location is outside the venue radius",
        )


def _close_open_break_for_session(
    session: Session,
    ws: models.WorkSession,
    *,
    end_at: datetime,
) -> None:
    """End in-progress break row and clear break_started_at (e.g. before clock-out)."""
    if ws.break_started_at is None:
        return
    open_br = session.exec(
        select(models.WorkSessionBreak)
        .where(models.WorkSessionBreak.work_session_id == ws.id)
        .where(models.WorkSessionBreak.ended_at.is_(None))
    ).first()
    if open_br:
        open_br.ended_at = end_at
        session.add(open_br)
    ws.break_started_at = None
    session.add(ws)


def _require_tenant_staff_for_work_session(user: models.User) -> None:
    if user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Work sessions are only for restaurant staff accounts",
        )


@app.get("/users/me/clock-qr-status")
def get_my_clock_qr_status(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Whether venue QR / GPS is required for clock actions (no secrets exposed)."""
    _require_tenant_staff_for_work_session(current_user)
    assert current_user.tenant_id is not None
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return {
        "clock_qr_required": _tenant_requires_clock_qr(tenant),
        "clock_qr_location_verify": bool(tenant.clock_qr_location_verify),
    }


@app.get("/users/me/work-session")
def get_my_open_work_session(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> dict | None:
    """Current open clock-in for this user, or null if not on shift."""
    _require_tenant_staff_for_work_session(current_user)
    open_row = session.exec(
        select(models.WorkSession).where(
            models.WorkSession.user_id == current_user.id,
            models.WorkSession.ended_at.is_(None),
        )
    ).first()
    if not open_row:
        return None
    name = current_user.full_name or current_user.email or ""
    return serialize_work_session(open_row, name, session=session)


@app.post("/users/me/work-session/start")
def start_my_work_session(
    request: Request,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
    body: WorkSessionClockBody | None = Body(default=None),
) -> dict:
    """Clock in: start a work session. At most one open session per user."""
    _require_tenant_staff_for_work_session(current_user)
    assert current_user.tenant_id is not None
    payload = body or WorkSessionClockBody()
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    _verify_clock_qr_token(tenant, payload)
    _verify_clock_location_if_required(tenant, payload)

    existing = session.exec(
        select(models.WorkSession).where(
            models.WorkSession.user_id == current_user.id,
            models.WorkSession.ended_at.is_(None),
        )
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already clocked in; clock out first",
        )
    ip = _client_ip_from_request(request)
    ws = models.WorkSession(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        started_at=datetime.now(timezone.utc),
        start_ip=ip,
    )
    session.add(ws)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not start session (already clocked in?)",
        )
    session.refresh(ws)
    name = current_user.full_name or current_user.email or ""
    return serialize_work_session(ws, name, session=session)


@app.post("/users/me/work-session/end")
def end_my_work_session(
    request: Request,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
    body: WorkSessionClockBody | None = Body(default=None),
) -> dict:
    """Clock out: close the current open work session."""
    _require_tenant_staff_for_work_session(current_user)
    assert current_user.tenant_id is not None
    payload = body or WorkSessionClockBody()
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    _verify_clock_qr_token(tenant, payload)
    _verify_clock_location_if_required(tenant, payload)

    open_row = session.exec(
        select(models.WorkSession).where(
            models.WorkSession.user_id == current_user.id,
            models.WorkSession.ended_at.is_(None),
        )
    ).first()
    if not open_row:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No open work session to end",
        )
    now = datetime.now(timezone.utc)
    _close_open_break_for_session(session, open_row, end_at=now)
    open_row.ended_at = now
    open_row.end_ip = _client_ip_from_request(request)
    session.add(open_row)
    session.commit()
    session.refresh(open_row)
    name = current_user.full_name or current_user.email or ""
    return serialize_work_session(open_row, name, session=session)


@app.post("/users/me/work-session/break/start")
def start_my_work_session_break(
    request: Request,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Start a break (pause work timer). No venue QR required."""
    _require_tenant_staff_for_work_session(current_user)
    open_row = session.exec(
        select(models.WorkSession).where(
            models.WorkSession.user_id == current_user.id,
            models.WorkSession.ended_at.is_(None),
        )
    ).first()
    if not open_row:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No open work session to pause",
        )
    if open_row.break_started_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already on break",
        )
    now = datetime.now(timezone.utc)
    br = models.WorkSessionBreak(
        tenant_id=open_row.tenant_id,
        work_session_id=open_row.id,
        started_at=now,
        ended_at=None,
    )
    open_row.break_started_at = now
    session.add(br)
    session.add(open_row)
    session.commit()
    session.refresh(open_row)
    name = current_user.full_name or current_user.email or ""
    return serialize_work_session(open_row, name, session=session)


@app.post("/users/me/work-session/break/end")
def end_my_work_session_break(
    request: Request,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
    body: WorkSessionClockBody | None = Body(default=None),
) -> dict:
    """End break (resume work timer). Requires venue QR when the tenant has clock QR enabled."""
    _require_tenant_staff_for_work_session(current_user)
    assert current_user.tenant_id is not None
    payload = body or WorkSessionClockBody()
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    _verify_clock_qr_token(tenant, payload)
    _verify_clock_location_if_required(tenant, payload)

    open_row = session.exec(
        select(models.WorkSession).where(
            models.WorkSession.user_id == current_user.id,
            models.WorkSession.ended_at.is_(None),
        )
    ).first()
    if not open_row:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No open work session",
        )
    if open_row.break_started_at is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not on break",
        )
    now = datetime.now(timezone.utc)
    open_br = session.exec(
        select(models.WorkSessionBreak)
        .where(models.WorkSessionBreak.work_session_id == open_row.id)
        .where(models.WorkSessionBreak.ended_at.is_(None))
    ).first()
    if open_br:
        open_br.ended_at = now
        session.add(open_br)
    open_row.break_started_at = None
    session.add(open_row)
    session.commit()
    session.refresh(open_row)
    name = current_user.full_name or current_user.email or ""
    return serialize_work_session(open_row, name, session=session)


@app.get("/users/me/work-sessions")
def list_my_work_sessions(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD (UTC day)"),
    to_date: str = Query(..., description="End date YYYY-MM-DD (UTC day, inclusive)"),
) -> list[dict]:
    """List this user's completed and open sessions in a date range (by started_at, UTC calendar days)."""
    _require_tenant_staff_for_work_session(current_user)
    try:
        fd = datetime.strptime(from_date, "%Y-%m-%d").date()
        td = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    start_utc = datetime.combine(fd, time.min, tzinfo=timezone.utc)
    end_exclusive = datetime.combine(td + timedelta(days=1), time.min, tzinfo=timezone.utc)
    rows = session.exec(
        select(models.WorkSession)
        .where(models.WorkSession.user_id == current_user.id)
        .where(models.WorkSession.started_at >= start_utc)
        .where(models.WorkSession.started_at < end_exclusive)
        .order_by(models.WorkSession.started_at.desc())
    ).all()
    name = current_user.full_name or current_user.email or ""
    return [serialize_work_session(r, name, session=session) for r in rows]


# ============ USER MANAGEMENT ============


@app.get("/users")
def list_users(
    current_user: Annotated[models.User, Depends(require_permission(Permission.USER_READ))],
    session: Session = Depends(get_session),
) -> list[models.UserResponse]:
    """List all users in the tenant."""
    users = session.exec(
        select(models.User).where(models.User.tenant_id == current_user.tenant_id)
    ).all()
    return [
        models.UserResponse(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            tenant_id=u.tenant_id,
            provider_id=getattr(u, "provider_id", None),
        )
        for u in users
    ]


@app.get("/users/couriers")
def list_courier_users(
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> list[models.UserResponse]:
    """List courier-role users in the tenant (for Satisfecho Delivery assign)."""
    users = session.exec(
        select(models.User).where(
            models.User.tenant_id == current_user.tenant_id,
            models.User.role == models.UserRole.courier,
        )
    ).all()
    return [
        models.UserResponse(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            tenant_id=u.tenant_id,
            provider_id=getattr(u, "provider_id", None),
        )
        for u in users
    ]


@app.post("/users")
def create_user(
    user_data: models.UserCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.USER_CREATE))],
    session: Session = Depends(get_session),
) -> models.UserResponse:
    """Create a new user in the tenant."""
    from .permissions import can_manage_user
    
    # Check if current user can create users with the specified role
    if not can_manage_user(current_user, user_data.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Cannot create user with role '{user_data.role.value}'"
        )
    
    try:
        norm_email = normalize_email_address(user_data.email)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email address",
        )

    # Check if email already exists
    existing = session.exec(
        select(models.User).where(models.User.email == norm_email)
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create the user
    new_user = models.User(
        email=norm_email,
        hashed_password=security.get_password_hash(user_data.password),
        full_name=user_data.full_name,
        role=user_data.role,
        tenant_id=current_user.tenant_id,
    )
    session.add(new_user)
    session.flush()
    if current_user.tenant_id is not None and new_user.id is not None:
        tenant_activity_svc.record_activity(
            session,
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action=tenant_activity_svc.ACTION_USER_CREATE,
            summary=f"Created user {tenant_activity_svc.mask_email(new_user.email)} ({new_user.role.value})",
            payload={
                "target_user_id": new_user.id,
                "role": new_user.role.value,
                "email_hint": tenant_activity_svc.mask_email(new_user.email),
            },
        )
    session.commit()
    session.refresh(new_user)

    if new_user.role != models.UserRole.owner:
        from . import platform_activation as platform_activation_svc

        platform_activation_svc.claim_activation_event_best_effort(
            current_user.tenant_id, platform_activation_svc.EVENT_FIRST_STAFF
        )

    return models.UserResponse(
        id=new_user.id,
        email=new_user.email,
        full_name=new_user.full_name,
        role=new_user.role,
        tenant_id=new_user.tenant_id,
        provider_id=getattr(new_user, "provider_id", None),
    )


@app.put("/users/{user_id}")
def update_user(
    user_id: int,
    user_data: models.UserUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.USER_UPDATE))],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> models.UserResponse:
    """Update a user's details."""
    from .permissions import can_modify_user, can_manage_user
    
    # Get the target user
    target_user = session.exec(
        select(models.User).where(
            models.User.id == user_id,
            models.User.tenant_id == current_user.tenant_id
        )
    ).first()
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check if current user can modify this user
    if not can_modify_user(current_user, target_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify this user"
        )
    
    # Check if trying to change role
    role_changed_from: str | None = None
    role_changed_to: str | None = None
    if user_data.role is not None and user_data.role != target_user.role:
        # Verify can assign this role
        if not can_manage_user(current_user, user_data.role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Cannot assign role '{user_data.role.value}'"
            )
        
        # Prevent owner from demoting themselves
        if current_user.id == target_user.id and current_user.role == models.UserRole.owner:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote yourself from owner role"
            )
        
        role_changed_from = target_user.role.value if target_user.role else None
        role_changed_to = user_data.role.value
        target_user.role = user_data.role
    
    # Update other fields
    if user_data.email is not None:
        try:
            norm_email = normalize_email_address(user_data.email)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid email address",
            )
        # Check if email is already taken
        existing = session.exec(
            select(models.User).where(
                models.User.email == norm_email,
                models.User.id != user_id
            )
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already in use"
            )
        target_user.email = norm_email
    
    if user_data.full_name is not None:
        target_user.full_name = user_data.full_name

    new_password = (
        user_data.password.strip() if user_data.password is not None else None
    )
    if new_password:
        actor_pw = (
            (user_data.actor_current_password or "").strip()
            if user_data.actor_current_password is not None
            else ""
        )
        if not actor_pw:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=api_error_payload("actor_current_password_required", lang),
            )
        if not security.verify_password(actor_pw, current_user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=api_error_payload("incorrect_actor_password", lang),
            )
        target_user.hashed_password = security.get_password_hash(new_password)
        # Increment token version to invalidate existing tokens
        target_user.token_version += 1
        security.revoke_all_refresh_families(session, target_user.id)
    
    session.add(target_user)
    if (
        role_changed_from is not None
        and role_changed_to is not None
        and current_user.tenant_id is not None
    ):
        tenant_activity_svc.record_activity(
            session,
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action=tenant_activity_svc.ACTION_USER_ROLE_CHANGE,
            summary=(
                f"Role change {tenant_activity_svc.mask_email(target_user.email)}: "
                f"{role_changed_from} -> {role_changed_to}"
            ),
            payload={
                "target_user_id": target_user.id,
                "from_role": role_changed_from,
                "to_role": role_changed_to,
                "email_hint": tenant_activity_svc.mask_email(target_user.email),
            },
        )
    session.commit()
    session.refresh(target_user)
    
    return models.UserResponse(
        id=target_user.id,
        email=target_user.email,
        full_name=target_user.full_name,
        role=target_user.role,
        tenant_id=target_user.tenant_id,
        provider_id=getattr(target_user, "provider_id", None),
    )


@app.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.USER_DELETE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a user (owner only)."""
    # Get the target user
    target_user = session.exec(
        select(models.User).where(
            models.User.id == user_id,
            models.User.tenant_id == current_user.tenant_id
        )
    ).first()
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Cannot delete yourself
    if target_user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete yourself"
        )
    
    # Cannot delete another owner
    if target_user.role == models.UserRole.owner:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete an owner"
        )

    if current_user.tenant_id is not None:
        tenant_activity_svc.record_activity(
            session,
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action=tenant_activity_svc.ACTION_USER_DELETE,
            summary=(
                f"Deleted user {tenant_activity_svc.mask_email(target_user.email)} "
                f"({target_user.role.value if target_user.role else '?'})"
            ),
            payload={
                "target_user_id": target_user.id,
                "role": target_user.role.value if target_user.role else None,
                "email_hint": tenant_activity_svc.mask_email(target_user.email),
            },
        )
    
    session.delete(target_user)
    session.commit()
    
    return {"message": "User deleted successfully"}


# ============ TRANSLATIONS ============


@app.get("/i18n/{entity_type}/{entity_id}")
def get_translations_for_entity(
    entity_type: str,
    entity_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TRANSLATION_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get all translations for a specific entity."""
    # Validate entity type and ensure user has access
    allowed_types = ["tenant", "product", "tenant_product", "product_catalog"]
    if entity_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid entity type. Allowed: {', '.join(allowed_types)}",
        )

    # Check tenant ownership for tenant-scoped entities
    if entity_type in ["tenant", "product", "tenant_product"]:
        # For tenant entity, entity_id should match current tenant
        if entity_type == "tenant" and entity_id != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        # For products, check tenant ownership
        elif entity_type == "product":
            product = session.exec(
                select(models.Product).where(models.Product.id == entity_id)
            ).first()
            if not product or product.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=404, detail="Product not found")
        elif entity_type == "tenant_product":
            tp = session.exec(
                select(models.TenantProduct).where(models.TenantProduct.id == entity_id)
            ).first()
            if not tp or tp.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=404, detail="Product not found")

    # Get all translations for this entity
    translations = TranslationService.get_all_translations_for_entity(
        session, current_user.tenant_id, entity_type, entity_id
    )

    return {
        "entity_type": entity_type,
        "entity_id": entity_id,
        "translations": translations,
    }


@app.put("/i18n/{entity_type}/{entity_id}")
def update_translations_for_entity(
    entity_type: str,
    entity_id: int,
    translations: Dict[str, Dict[str, str]],  # {field: {lang: text}}
    current_user: Annotated[models.User, Depends(require_permission(Permission.TRANSLATION_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update translations for a specific entity."""
    # Validate entity type
    allowed_types = ["tenant", "product", "tenant_product", "product_catalog"]
    if entity_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid entity type. Allowed: {', '.join(allowed_types)}",
        )

    # Check tenant ownership for tenant-scoped entities
    if entity_type in ["tenant", "product", "tenant_product"]:
        if entity_type == "tenant" and entity_id != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied")
        elif entity_type == "product":
            product = session.exec(
                select(models.Product).where(models.Product.id == entity_id)
            ).first()
            if not product or product.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=404, detail="Product not found")
        elif entity_type == "tenant_product":
            tp = session.exec(
                select(models.TenantProduct).where(models.TenantProduct.id == entity_id)
            ).first()
            if not tp or tp.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=404, detail="Product not found")

    # Update translations
    updated_fields = []
    for field, lang_translations in translations.items():
        for lang, text in lang_translations.items():
            # Skip empty strings (use None to delete)
            if text.strip() == "":
                continue

            TranslationService.set_translation(
                session,
                current_user.tenant_id,
                entity_type,
                entity_id,
                field,
                lang,
                text.strip(),
            )
            updated_fields.append(f"{field}.{lang}")

    session.commit()
    return {
        "message": f"Updated {len(updated_fields)} translations",
        "updated": updated_fields,
    }


# ============ TENANT SETTINGS ============


def _attach_platform_readiness_to_tenant_dict(
    tenant_dict: dict, tenant: models.Tenant
) -> None:
    """Add non-secret platform readiness flags for Settings UX (#466, #468)."""
    from . import fiscal_invoice_service as fiscal_svc
    from . import livekit_reservation as lk_res
    from . import tse_service as tse_svc
    from .fiscal_providers import live_credentials_ready as fiscal_creds_ready
    from .tse_providers import live_credentials_ready as tse_creds_ready

    tenant_dict["reservation_agent_platform_configured"] = (
        lk_res.livekit_reservation_agent_configured()
    )
    tenant_dict["reservation_agent_platform_allowlisted"] = (
        lk_res.livekit_reservation_agent_allowlist_allows(tenant.id)
    )

    fiscal_unlock = bool(getattr(settings, "fiscal_live_unlock", False))
    fiscal_creds = bool(fiscal_creds_ready())
    tenant_dict["fiscal_live_unlock"] = fiscal_unlock
    tenant_dict["fiscal_middleware_credentials_ready"] = fiscal_creds
    tenant_dict["fiscal_live_platform_ready"] = bool(fiscal_svc.live_mode_allowed())

    tse_unlock = bool(getattr(settings, "tse_live_unlock", False))
    tse_creds = bool(tse_creds_ready())
    tenant_dict["tse_live_unlock"] = tse_unlock
    tenant_dict["tse_provider_credentials_ready"] = tse_creds
    tenant_dict["tse_live_platform_ready"] = bool(tse_svc.live_mode_allowed())


@app.get("/tenant/settings")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def get_tenant_settings(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get tenant/business profile settings."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Get logo file size if exists
    logo_size = None
    if tenant.logo_filename:
        logo_path = (
            UPLOADS_DIR / str(current_user.tenant_id) / "logo" / tenant.logo_filename
        )
        logo_size = get_file_size(logo_path)

    # Convert tenant to dict and add file size (ensure id is present for client logo URL)
    # Exclude relationship to avoid serialization issues (users list)
    tenant_dict = tenant.model_dump(exclude={"users"})
    tenant_dict["id"] = tenant.id
    tenant_dict["logo_size_bytes"] = logo_size
    tenant_dict["logo_size_formatted"] = format_file_size(logo_size)

    _mask_tenant_secret_fields(tenant_dict)

    apply_tenant_currency_api_dict(tenant_dict)
    tenant_dict["ui_modules"] = resolve_tenant_ui_modules(tenant.ui_modules)
    from .staff_home import tenant_staff_home_mode
    from .waiter_floor_settings import tenant_waiter_floor_recent_orders_limit

    tenant_dict["staff_home_mode"] = tenant_staff_home_mode(tenant)
    tenant_dict["waiter_floor_recent_orders_limit"] = tenant_waiter_floor_recent_orders_limit(
        tenant
    )
    from .public_layout import apply_public_layout_api_dict

    apply_public_layout_api_dict(tenant_dict, tenant)

    tenant_dict.pop("clock_qr_token_hash", None)
    tenant_dict.pop("clock_qr_token_encrypted", None)
    tenant_dict["clock_qr_active"] = bool(tenant.clock_qr_token_hash)
    tenant_dict["clock_qr_downloadable"] = bool(
        tenant.clock_qr_token_hash and (tenant.clock_qr_token_encrypted or "").strip()
    )

    _attach_platform_readiness_to_tenant_dict(tenant_dict, tenant)

    # BYOD ownership UX (#574): status + challenge instructions for Settings
    from .tenant_custom_domain import (
        WELL_KNOWN_PATH,
        custom_domain_status,
        custom_domain_txt_name,
    )

    status = custom_domain_status(tenant)
    tenant_dict["custom_domain_status"] = status
    domain = (tenant.custom_domain or "").strip()
    challenge = (getattr(tenant, "custom_domain_challenge", None) or "").strip() or None
    tenant_dict["custom_domain_challenge"] = challenge
    tenant_dict["custom_domain_txt_name"] = (
        custom_domain_txt_name(domain) if domain else None
    )
    tenant_dict["custom_domain_http_path"] = WELL_KNOWN_PATH if domain else None
    verified_at = getattr(tenant, "custom_domain_verified_at", None)
    tenant_dict["custom_domain_verified_at"] = (
        verified_at.isoformat() if verified_at is not None else None
    )

    return tenant_dict


@app.put("/tenant/settings")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def update_tenant_settings(
    request: Request,
    response: Response,
    tenant_update: models.TenantUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update tenant/business profile settings."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    cash_before = tenant_activity_svc.snapshot_cash_settings(tenant)

    # Update fields if provided (convert empty strings to None)
    if tenant_update.name is not None:
        tenant.name = (
            tenant_update.name.strip()
            if isinstance(tenant_update.name, str)
            else tenant_update.name
        )
    if tenant_update.business_type is not None:
        tenant.business_type = (
            tenant_update.business_type if tenant_update.business_type else None
        )
    if tenant_update.description is not None:
        tenant.description = (
            tenant_update.description.strip() if tenant_update.description else None
        )
    if tenant_update.phone is not None:
        tenant.phone = tenant_update.phone.strip() if tenant_update.phone else None
    if tenant_update.whatsapp is not None:
        tenant.whatsapp = (
            tenant_update.whatsapp.strip() if tenant_update.whatsapp else None
        )
    if tenant_update.email is not None:
        tenant.email = tenant_update.email.strip() if tenant_update.email else None
    if tenant_update.address is not None:
        tenant.address = (
            tenant_update.address.strip() if tenant_update.address else None
        )
    if tenant_update.city is not None:
        tenant.city = (
            tenant_update.city.strip()[:120] if tenant_update.city else None
        )
    if tenant_update.public_slug is not None:
        from .tenant_public_slug import normalize_public_slug

        raw_slug = (
            tenant_update.public_slug.strip()
            if isinstance(tenant_update.public_slug, str)
            else ""
        )
        if not raw_slug:
            # Empty clears so ensure can regenerate from name+city below
            tenant.public_slug = None
        else:
            norm = normalize_public_slug(raw_slug)
            if not norm:
                raise HTTPException(
                    status_code=400,
                    detail="public_slug must be a URL-safe slug (letters, numbers, hyphens)",
                )
            taken = session.exec(
                select(models.Tenant).where(
                    models.Tenant.public_slug == norm,
                    models.Tenant.id != tenant.id,
                )
            ).first()
            if taken:
                raise HTTPException(
                    status_code=400,
                    detail="public_slug is already in use by another restaurant",
                )
            tenant.public_slug = norm
    if tenant_update.custom_domain is not None:
        from .tenant_custom_domain import (
            CustomDomainError,
            assign_custom_domain_pending,
            clear_custom_domain,
            normalize_custom_domain,
        )

        raw_domain = (
            tenant_update.custom_domain.strip()
            if isinstance(tenant_update.custom_domain, str)
            else ""
        )
        if not raw_domain:
            clear_custom_domain(tenant)
        else:
            try:
                norm_domain = normalize_custom_domain(raw_domain)
            except CustomDomainError as exc:
                raise HTTPException(status_code=400, detail=exc.message) from exc
            if not norm_domain:
                clear_custom_domain(tenant)
            else:
                taken = session.exec(
                    select(models.Tenant).where(
                        models.Tenant.custom_domain == norm_domain,
                        models.Tenant.id != tenant.id,
                    )
                ).first()
                if taken:
                    raise HTTPException(
                        status_code=400,
                        detail="custom_domain is already in use by another restaurant",
                    )
                assign_custom_domain_pending(tenant, norm_domain)
    if tenant_update.website is not None:
        tenant.website = (
            tenant_update.website.strip() if tenant_update.website else None
        )
    if tenant_update.tax_id is not None:
        tenant.tax_id = (
            tenant_update.tax_id.strip() if tenant_update.tax_id else None
        )
    if tenant_update.cif is not None:
        tenant.cif = (
            tenant_update.cif.strip() if tenant_update.cif else None
        )
    if tenant_update.ccc is not None:
        tenant.ccc = (
            tenant_update.ccc.strip() if tenant_update.ccc else None
        )
    if tenant_update.opening_hours is not None:
        tenant.opening_hours = (
            tenant_update.opening_hours.strip() if tenant_update.opening_hours else None
        )
    if tenant_update.immediate_payment_required is not None:
        tenant.immediate_payment_required = tenant_update.immediate_payment_required
    if tenant_update.strict_must_pay_to_close is not None:
        tenant.strict_must_pay_to_close = bool(tenant_update.strict_must_pay_to_close)
    if tenant_update.inventory_allow_negative_stock is not None:
        tenant.inventory_allow_negative_stock = bool(
            tenant_update.inventory_allow_negative_stock
        )
    if tenant_update.strict_must_pay_dine_in is not None:
        tenant.strict_must_pay_dine_in = bool(tenant_update.strict_must_pay_dine_in)
    if tenant_update.strict_must_pay_takeaway is not None:
        tenant.strict_must_pay_takeaway = bool(tenant_update.strict_must_pay_takeaway)
    if tenant_update.strict_must_pay_delivery is not None:
        tenant.strict_must_pay_delivery = bool(tenant_update.strict_must_pay_delivery)
    if tenant_update.strict_must_pay_allow_override is not None:
        tenant.strict_must_pay_allow_override = bool(
            tenant_update.strict_must_pay_allow_override
        )
    if tenant_update.unmark_paid_roles is not None:
        roles = normalize_unmark_paid_roles(tenant_update.unmark_paid_roles, managers_only=True)
        # Reject unknown roles outside the candidate set (already filtered); require owner.
        tenant.unmark_paid_roles = sorted(roles)
        tenant.unmark_paid_managers_only = unmark_roles_are_managers_only(roles)
    elif tenant_update.unmark_paid_managers_only is not None:
        # Legacy boolean: map to role list.
        managers_only = bool(tenant_update.unmark_paid_managers_only)
        tenant.unmark_paid_managers_only = managers_only
        tenant.unmark_paid_roles = sorted(
            normalize_unmark_paid_roles(None, managers_only=managers_only)
        )
    if tenant_update.delete_paid_orders_owner_only is not None:
        tenant.delete_paid_orders_owner_only = bool(
            tenant_update.delete_paid_orders_owner_only
        )
    if tenant_update.require_staff_otp is not None:
        want = bool(tenant_update.require_staff_otp)
        if want and not (
            getattr(current_user, "otp_enabled", False)
            and getattr(current_user, "otp_secret", None)
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=api_error_payload(
                    "otp_enforce_requires_own_otp",
                    request.headers.get("accept-language", "en")[:5] or "en",
                ),
            )
        tenant.require_staff_otp = want
    # Use model_fields_set so explicit null clears the default (None alone is the unset default).
    if "default_tax_id" in tenant_update.model_fields_set:
        if tenant_update.default_tax_id:
            tax = session.get(models.Tax, tenant_update.default_tax_id)
            if not tax or tax.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=400, detail="Invalid default tax")
        tenant.default_tax_id = tenant_update.default_tax_id or None

    if tenant_update.currency_code is not None:
        currency_code = (
            tenant_update.currency_code.strip().upper()
            if isinstance(tenant_update.currency_code, str)
            else None
        )
        if currency_code:
            if len(currency_code) != 3 or not currency_code.isalpha():
                raise HTTPException(
                    status_code=400,
                    detail="currency_code must be a 3-letter ISO code (e.g. EUR)",
                )
            tenant.currency_code = currency_code
        else:
            tenant.currency_code = None

    # Legacy currency symbol (still accepted; not used for Stripe anymore if currency_code is set)
    if tenant_update.currency is not None:
        tenant.currency = (
            tenant_update.currency.strip()
            if isinstance(tenant_update.currency, str)
            and tenant_update.currency.strip()
            else None
        )

    if tenant.currency_code:
        sym = sync_tenant_currency_symbol_from_code(tenant.currency_code)
        if sym is not None:
            tenant.currency = sym

    if tenant_update.default_language is not None:
        lang = (
            tenant_update.default_language.strip()
            if isinstance(tenant_update.default_language, str)
            else None
        )
        tenant.default_language = lang or None

    if tenant_update.timezone is not None:
        tz_val = (
            tenant_update.timezone.strip()
            if isinstance(tenant_update.timezone, str)
            else None
        )
        if tz_val:
            try:
                ZoneInfo(tz_val)
            except (KeyError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid timezone: {tz_val}. Use IANA format (e.g. America/Mazatlan)",
                )
            tenant.timezone = tz_val
        else:
            tenant.timezone = None

    if tenant_update.country_code is not None:
        cc_raw = (
            tenant_update.country_code.strip().upper()
            if isinstance(tenant_update.country_code, str)
            else None
        )
        if cc_raw:
            if len(cc_raw) != 2 or not cc_raw.isalpha():
                raise HTTPException(
                    status_code=400,
                    detail="country_code must be a 2-letter ISO 3166-1 code (e.g. ES, IN)",
                )
            tenant.country_code = cc_raw
        else:
            tenant.country_code = None

    if tenant_update.stripe_secret_key is not None:
        # Only update if a non-empty value is provided
        # Empty string or None means don't change the existing value
        if (
            tenant_update.stripe_secret_key
            and isinstance(tenant_update.stripe_secret_key, str)
            and tenant_update.stripe_secret_key.strip()
        ):
            tenant.stripe_secret_key = tenant_update.stripe_secret_key.strip()
        # If empty/None, we don't update (keep existing value)
    if tenant_update.stripe_publishable_key is not None:
        tenant.stripe_publishable_key = (
            tenant_update.stripe_publishable_key.strip()
            if isinstance(tenant_update.stripe_publishable_key, str)
            and tenant_update.stripe_publishable_key.strip()
            else None
        )
    if tenant_update.revolut_merchant_secret is not None:
        if (
            isinstance(tenant_update.revolut_merchant_secret, str)
            and tenant_update.revolut_merchant_secret.strip()
        ):
            tenant.revolut_merchant_secret = tenant_update.revolut_merchant_secret.strip()
        # Empty = don't change (same as Stripe secret)
    if tenant_update.stripe_webhook_secret is not None:
        if (
            isinstance(tenant_update.stripe_webhook_secret, str)
            and tenant_update.stripe_webhook_secret.strip()
        ):
            tenant.stripe_webhook_secret = tenant_update.stripe_webhook_secret.strip()
    if tenant_update.revolut_webhook_secret is not None:
        if (
            isinstance(tenant_update.revolut_webhook_secret, str)
            and tenant_update.revolut_webhook_secret.strip()
        ):
            tenant.revolut_webhook_secret = tenant_update.revolut_webhook_secret.strip()
    if tenant_update.stripe_crypto_enabled is not None:
        tenant.stripe_crypto_enabled = bool(tenant_update.stripe_crypto_enabled)
    if tenant_update.cash_only_payments_ack is not None:
        tenant.cash_only_payments_ack = bool(tenant_update.cash_only_payments_ack)

    if tenant_update.fiscal_mode is not None:
        fm = tenant_update.fiscal_mode.strip().lower() if isinstance(tenant_update.fiscal_mode, str) else ""
        if fm in ("off", "test", "live"):
            assert_fiscal_mode_allowed(fm)
            tenant.fiscal_mode = fm
        elif fm == "":
            tenant.fiscal_mode = "off"
        else:
            raise HTTPException(status_code=400, detail="fiscal_mode must be off, test, or live")
    if tenant_update.fiscal_invoice_series is not None:
        s = tenant_update.fiscal_invoice_series.strip() if isinstance(tenant_update.fiscal_invoice_series, str) else ""
        if s:
            if len(s) > 32:
                raise HTTPException(status_code=400, detail="fiscal_invoice_series too long")
            tenant.fiscal_invoice_series = s
        else:
            tenant.fiscal_invoice_series = "VF"
    if tenant_update.fiscal_aeat_api_secret is not None:
        if isinstance(tenant_update.fiscal_aeat_api_secret, str) and tenant_update.fiscal_aeat_api_secret.strip():
            tenant.fiscal_aeat_api_secret = tenant_update.fiscal_aeat_api_secret.strip()[:512]
        # Empty = keep existing

    if tenant_update.precuenta_print_disclaimer_mode is not None:
        pdm = (
            tenant_update.precuenta_print_disclaimer_mode.strip().lower()
            if isinstance(tenant_update.precuenta_print_disclaimer_mode, str)
            else ""
        )
        if pdm in ("auto", "on", "off"):
            tenant.precuenta_print_disclaimer_mode = pdm
        elif pdm == "":
            tenant.precuenta_print_disclaimer_mode = "auto"
        else:
            raise HTTPException(
                status_code=400,
                detail="precuenta_print_disclaimer_mode must be auto, on, or off",
            )
    if tenant_update.thermal_paper_mm is not None:
        from .print_service import normalize_thermal_paper_mm

        tenant.thermal_paper_mm = normalize_thermal_paper_mm(
            tenant_update.thermal_paper_mm
        )
    if tenant_update.thermal_print_protocol is not None:
        from .print_service import normalize_thermal_print_protocol

        raw_proto = (
            tenant_update.thermal_print_protocol.strip().lower()
            if isinstance(tenant_update.thermal_print_protocol, str)
            else ""
        )
        if raw_proto and raw_proto not in ("escpos", "plain"):
            raise HTTPException(
                status_code=400,
                detail="thermal_print_protocol must be escpos or plain",
            )
        tenant.thermal_print_protocol = normalize_thermal_print_protocol(
            raw_proto or "escpos"
        )
    if tenant_update.mcp_enabled is not None:
        from . import mcp_service as mcp_svc

        if not mcp_svc.can_manage_mcp_keys(current_user, tenant):
            raise HTTPException(
                status_code=403,
                detail="Only owner (or admin when allowed) may change MCP settings",
            )
        tenant.mcp_enabled = bool(tenant_update.mcp_enabled)
    if tenant_update.mcp_admin_may_manage_keys is not None:
        if current_user.role != models.UserRole.owner:
            raise HTTPException(
                status_code=403,
                detail="Only owner may change who can manage MCP keys",
            )
        tenant.mcp_admin_may_manage_keys = bool(tenant_update.mcp_admin_may_manage_keys)
    if tenant_update.dish_ready_alert_enabled is not None:
        tenant.dish_ready_alert_enabled = bool(tenant_update.dish_ready_alert_enabled)
    if tenant_update.dish_ready_alert_sound is not None:
        tenant.dish_ready_alert_sound = dish_ready_alert_svc.normalize_dish_ready_sound(
            tenant_update.dish_ready_alert_sound
        )
    if tenant_update.dish_ready_alert_vibrate is not None:
        tenant.dish_ready_alert_vibrate = bool(tenant_update.dish_ready_alert_vibrate)
    if tenant_update.dish_ready_alert_broadcast is not None:
        tenant.dish_ready_alert_broadcast = bool(tenant_update.dish_ready_alert_broadcast)
    if tenant_update.fiscal_country is not None:
        fc = (
            tenant_update.fiscal_country.strip().upper()
            if isinstance(tenant_update.fiscal_country, str)
            else ""
        )
        if fc == "":
            tenant.fiscal_country = None
        elif len(fc) == 2 and fc.isalpha():
            tenant.fiscal_country = fc
        else:
            raise HTTPException(
                status_code=400,
                detail="fiscal_country must be a 2-letter ISO code (e.g. DE, ES) or empty",
            )
    if tenant_update.tse_mode is not None:
        tm = tenant_update.tse_mode.strip().lower() if isinstance(tenant_update.tse_mode, str) else ""
        if tm in ("off", "test", "live"):
            assert_tse_mode_allowed(tm)
            tenant.tse_mode = tm
        elif tm == "":
            tenant.tse_mode = "off"
        else:
            raise HTTPException(status_code=400, detail="tse_mode must be off, test, or live")
    if tenant_update.tse_client_id is not None:
        cid = (
            tenant_update.tse_client_id.strip()
            if isinstance(tenant_update.tse_client_id, str)
            else ""
        )
        tenant.tse_client_id = cid[:128] if cid else None
    if tenant_update.tse_api_secret is not None:
        if isinstance(tenant_update.tse_api_secret, str) and tenant_update.tse_api_secret.strip():
            tenant.tse_api_secret = tenant_update.tse_api_secret.strip()[:512]
        # Empty = keep existing

    # Per-tenant SMTP / email (optional; fallback to global config)
    if tenant_update.smtp_host is not None:
        tenant.smtp_host = (
            tenant_update.smtp_host.strip()
            if isinstance(tenant_update.smtp_host, str) and tenant_update.smtp_host.strip()
            else None
        )
    if tenant_update.smtp_port is not None:
        tenant.smtp_port = tenant_update.smtp_port if tenant_update.smtp_port > 0 else None
    if tenant_update.smtp_use_tls is not None:
        tenant.smtp_use_tls = tenant_update.smtp_use_tls
    if tenant_update.smtp_user is not None:
        tenant.smtp_user = (
            tenant_update.smtp_user.strip()
            if isinstance(tenant_update.smtp_user, str) and tenant_update.smtp_user.strip()
            else None
        )
    if tenant_update.smtp_password is not None and isinstance(tenant_update.smtp_password, str):
        # Only update if non-empty (empty = keep existing)
        if tenant_update.smtp_password.strip():
            tenant.smtp_password = tenant_update.smtp_password.strip()
    if tenant_update.whatsapp_content_sid is not None:
        tenant.whatsapp_content_sid = (
            tenant_update.whatsapp_content_sid.strip()[:64]
            if isinstance(tenant_update.whatsapp_content_sid, str)
            and tenant_update.whatsapp_content_sid.strip()
            else None
        )
    if tenant_update.whatsapp_twilio_account_sid is not None:
        tenant.whatsapp_twilio_account_sid = (
            tenant_update.whatsapp_twilio_account_sid.strip()[:64]
            if isinstance(tenant_update.whatsapp_twilio_account_sid, str)
            and tenant_update.whatsapp_twilio_account_sid.strip()
            else None
        )
    if tenant_update.whatsapp_twilio_from is not None:
        tenant.whatsapp_twilio_from = (
            tenant_update.whatsapp_twilio_from.strip()[:32]
            if isinstance(tenant_update.whatsapp_twilio_from, str)
            and tenant_update.whatsapp_twilio_from.strip()
            else None
        )
    if tenant_update.whatsapp_twilio_auth_token is not None and isinstance(
        tenant_update.whatsapp_twilio_auth_token, str
    ):
        if tenant_update.whatsapp_twilio_auth_token.strip():
            tenant.whatsapp_twilio_auth_token_encrypted = encrypt_whatsapp_auth_token(
                tenant_update.whatsapp_twilio_auth_token.strip()
            )
    if tenant_update.email_from is not None:
        tenant.email_from = (
            tenant_update.email_from.strip()
            if isinstance(tenant_update.email_from, str) and tenant_update.email_from.strip()
            else None
        )
    if tenant_update.email_from_name is not None:
        tenant.email_from_name = (
            tenant_update.email_from_name.strip()
            if isinstance(tenant_update.email_from_name, str)
            and tenant_update.email_from_name.strip()
            else None
        )

    if tenant_update.reservation_confirmation_email_subject is not None:
        raw = tenant_update.reservation_confirmation_email_subject
        if isinstance(raw, str):
            s = raw.replace("\x00", "").strip()
            tenant.reservation_confirmation_email_subject = s[:MAX_SUBJECT_LEN] if s else None
        else:
            tenant.reservation_confirmation_email_subject = None
    if tenant_update.reservation_confirmation_email_body is not None:
        raw = tenant_update.reservation_confirmation_email_body
        if isinstance(raw, str):
            s = raw.replace("\x00", "").strip()
            tenant.reservation_confirmation_email_body = s[:MAX_BODY_LEN] if s else None
        else:
            tenant.reservation_confirmation_email_body = None

    if tenant_update.public_background_color is not None:
        val = (
            tenant_update.public_background_color.strip()
            if isinstance(tenant_update.public_background_color, str)
            else None
        )
        if val:
            if not val.startswith("#"):
                val = "#" + val
            if len(val) <= 20 and all(c in "0123456789abcdefABCDEF#" for c in val):
                tenant.public_background_color = val
            else:
                tenant.public_background_color = None
        else:
            tenant.public_background_color = None

    if tenant_update.public_primary_color is not None:
        val = (
            tenant_update.public_primary_color.strip()
            if isinstance(tenant_update.public_primary_color, str)
            else None
        )
        if val:
            if not val.startswith("#"):
                val = "#" + val
            if len(val) <= 20 and all(c in "0123456789abcdefABCDEF#" for c in val):
                tenant.public_primary_color = val
            else:
                tenant.public_primary_color = None
        else:
            tenant.public_primary_color = None

    if tenant_update.public_google_review_url is not None:
        tenant.public_google_review_url = _normalize_public_http_url(
            tenant_update.public_google_review_url
        )
    if tenant_update.public_google_maps_url is not None:
        tenant.public_google_maps_url = _normalize_public_http_url(
            tenant_update.public_google_maps_url
        )
    if tenant_update.public_openstreetmap_url is not None:
        tenant.public_openstreetmap_url = _normalize_public_http_url(
            tenant_update.public_openstreetmap_url
        )
    if tenant_update.public_terms_of_service_url is not None:
        tenant.public_terms_of_service_url = _normalize_public_http_url(
            tenant_update.public_terms_of_service_url
        )
    if tenant_update.public_privacy_policy_url is not None:
        tenant.public_privacy_policy_url = _normalize_public_http_url(
            tenant_update.public_privacy_policy_url
        )

    # Reservation options (pre-payment, policies, reminders)
    if tenant_update.reservation_prepayment_cents is not None:
        v = tenant_update.reservation_prepayment_cents
        tenant.reservation_prepayment_cents = v if v >= 0 else None
    if tenant_update.reservation_prepayment_text is not None:
        tenant.reservation_prepayment_text = (
            tenant_update.reservation_prepayment_text.strip()
            if isinstance(tenant_update.reservation_prepayment_text, str)
            and tenant_update.reservation_prepayment_text.strip()
            else None
        )
    if tenant_update.reservation_cancellation_policy is not None:
        tenant.reservation_cancellation_policy = (
            tenant_update.reservation_cancellation_policy.strip()
            if isinstance(tenant_update.reservation_cancellation_policy, str)
            and tenant_update.reservation_cancellation_policy.strip()
            else None
        )
    if tenant_update.reservation_arrival_tolerance_minutes is not None:
        v = tenant_update.reservation_arrival_tolerance_minutes
        tenant.reservation_arrival_tolerance_minutes = v if v >= 0 else None
    if tenant_update.reservation_average_table_turn_minutes is not None:
        v = tenant_update.reservation_average_table_turn_minutes
        if v <= 0:
            tenant.reservation_average_table_turn_minutes = None
        elif v > 24 * 60:
            raise HTTPException(
                status_code=400,
                detail="reservation_average_table_turn_minutes must be between 1 and 1440",
            )
        else:
            tenant.reservation_average_table_turn_minutes = v
    if tenant_update.reservation_slot_minutes is not None:
        v = tenant_update.reservation_slot_minutes
        if v <= 0:
            tenant.reservation_slot_minutes = None
        elif v < 5 or v > 120:
            raise HTTPException(
                status_code=400,
                detail="reservation_slot_minutes must be between 5 and 120, or 0 to use default (15)",
            )
        else:
            tenant.reservation_slot_minutes = int(v)
    if tenant_update.reservation_max_guests_per_slot is not None:
        v = tenant_update.reservation_max_guests_per_slot
        if v is None or v <= 0:
            tenant.reservation_max_guests_per_slot = None
        elif v > 500:
            raise HTTPException(
                status_code=400,
                detail="reservation_max_guests_per_slot must be between 1 and 500, or 0 to clear",
            )
        else:
            tenant.reservation_max_guests_per_slot = int(v)
    if tenant_update.reservation_walk_in_tables_reserved is not None:
        w = tenant_update.reservation_walk_in_tables_reserved
        tenant.reservation_walk_in_tables_reserved = max(0, int(w))
    if tenant_update.reservation_dress_code is not None:
        tenant.reservation_dress_code = (
            tenant_update.reservation_dress_code.strip()
            if isinstance(tenant_update.reservation_dress_code, str)
            and tenant_update.reservation_dress_code.strip()
            else None
        )
    if tenant_update.reservation_reminder_24h_enabled is not None:
        tenant.reservation_reminder_24h_enabled = tenant_update.reservation_reminder_24h_enabled
    if tenant_update.reservation_reminder_2h_enabled is not None:
        tenant.reservation_reminder_2h_enabled = tenant_update.reservation_reminder_2h_enabled
    if tenant_update.reservation_agent_enabled is not None:
        tenant.reservation_agent_enabled = bool(tenant_update.reservation_agent_enabled)
    if tenant_update.reservation_agent_chat_enabled is not None:
        tenant.reservation_agent_chat_enabled = bool(
            tenant_update.reservation_agent_chat_enabled
        )
    if tenant_update.reservation_agent_voice_enabled is not None:
        tenant.reservation_agent_voice_enabled = bool(
            tenant_update.reservation_agent_voice_enabled
        )
    if tenant_update.post_visit_thank_you_email_enabled is not None:
        tenant.post_visit_thank_you_email_enabled = bool(
            tenant_update.post_visit_thank_you_email_enabled
        )
    if tenant_update.daily_owner_digest_enabled is not None:
        tenant.daily_owner_digest_enabled = bool(tenant_update.daily_owner_digest_enabled)
    if tenant_update.daily_owner_digest_send_time is not None:
        from .owner_digest import normalize_send_time

        tenant.daily_owner_digest_send_time = normalize_send_time(
            tenant_update.daily_owner_digest_send_time
        )
    if tenant_update.daily_owner_digest_include_unpaid is not None:
        tenant.daily_owner_digest_include_unpaid = bool(
            tenant_update.daily_owner_digest_include_unpaid
        )
    if tenant_update.daily_owner_digest_include_low_stock is not None:
        tenant.daily_owner_digest_include_low_stock = bool(
            tenant_update.daily_owner_digest_include_low_stock
        )
    if tenant_update.daily_owner_digest_extra_emails is not None:
        raw_extra = tenant_update.daily_owner_digest_extra_emails
        if isinstance(raw_extra, str):
            stripped = raw_extra.replace("\x00", "").strip()
            tenant.daily_owner_digest_extra_emails = stripped[:2000] if stripped else None
        else:
            tenant.daily_owner_digest_extra_emails = None
    if tenant_update.guest_birthday_capture_enabled is not None:
        tenant.guest_birthday_capture_enabled = bool(
            tenant_update.guest_birthday_capture_enabled
        )
    if tenant_update.guest_birthday_marketing_enabled is not None:
        tenant.guest_birthday_marketing_enabled = bool(
            tenant_update.guest_birthday_marketing_enabled
        )
    if tenant_update.guest_birthday_consent_text is not None:
        raw_consent = tenant_update.guest_birthday_consent_text
        if isinstance(raw_consent, str):
            stripped = raw_consent.strip()
            tenant.guest_birthday_consent_text = stripped or None
        else:
            tenant.guest_birthday_consent_text = None

    if tenant_update.sms_marketing_enabled is not None:
        tenant.sms_marketing_enabled = bool(tenant_update.sms_marketing_enabled)
    if tenant_update.sms_win_back_enabled is not None:
        tenant.sms_win_back_enabled = bool(tenant_update.sms_win_back_enabled)
        if tenant.sms_win_back_enabled:
            tenant.sms_marketing_enabled = True
    if tenant_update.sms_win_back_days is not None:
        tenant.sms_win_back_days = sms_marketing_svc.clamp_win_back_days(
            tenant_update.sms_win_back_days
        )
    if tenant_update.sms_consent_text is not None:
        raw_sms_consent = tenant_update.sms_consent_text
        if isinstance(raw_sms_consent, str):
            stripped_sms = raw_sms_consent.replace("\x00", "").strip()
            tenant.sms_consent_text = stripped_sms[:2000] if stripped_sms else None
        else:
            tenant.sms_consent_text = None
    if tenant_update.sms_twilio_from is not None:
        raw_from = tenant_update.sms_twilio_from
        if isinstance(raw_from, str) and raw_from.strip():
            tenant.sms_twilio_from = raw_from.strip()[:32]
        else:
            tenant.sms_twilio_from = None

    if tenant_update.careers_enabled is not None:
        tenant.careers_enabled = bool(tenant_update.careers_enabled)
    if tenant_update.careers_why_text is not None:
        raw_why = tenant_update.careers_why_text
        if isinstance(raw_why, str):
            s = raw_why.replace("\x00", "").strip()
            tenant.careers_why_text = s[:8000] if s else None
        else:
            tenant.careers_why_text = None
    if tenant_update.careers_retention_days is not None:
        try:
            days = int(tenant_update.careers_retention_days)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="careers_retention_days must be an integer")
        if days < 30 or days > 730:
            raise HTTPException(
                status_code=400,
                detail="careers_retention_days must be between 30 and 730",
            )
        tenant.careers_retention_days = days

    # Satisfecho Delivery fee + coverage
    if tenant_update.delivery_fee_cents is not None:
        fee = int(tenant_update.delivery_fee_cents)
        if fee < 0:
            raise HTTPException(status_code=400, detail="delivery_fee_cents must be non-negative")
        tenant.delivery_fee_cents = fee
    if tenant_update.delivery_auto_assign_enabled is not None:
        tenant.delivery_auto_assign_enabled = bool(
            tenant_update.delivery_auto_assign_enabled
        )
    if tenant_update.delivery_radius_meters is not None:
        r = int(tenant_update.delivery_radius_meters)
        if r < 0:
            raise HTTPException(
                status_code=400, detail="delivery_radius_meters must be non-negative"
            )
        # 0 clears radius restriction
        tenant.delivery_radius_meters = r if r > 0 else None
    if tenant_update.delivery_postal_codes is not None:
        from app.delivery_order_service import (
            parse_delivery_postal_codes,
            serialize_delivery_postal_codes,
        )

        raw = tenant_update.delivery_postal_codes
        if isinstance(raw, str) and raw.strip() == "":
            tenant.delivery_postal_codes = None
        else:
            # Accept JSON array string or newline/comma-separated list for convenience
            codes: list[str] = []
            if isinstance(raw, str):
                stripped = raw.strip()
                if stripped.startswith("["):
                    codes = parse_delivery_postal_codes(stripped)
                else:
                    parts = re.split(r"[\n,;]+", stripped)
                    codes = [p for p in parts if p.strip()]
            tenant.delivery_postal_codes = serialize_delivery_postal_codes(codes)

    if tenant_update.tip_preset_percents is not None:
        tenant.tip_preset_percents = _tip_presets_from_request(
            tenant_update.tip_preset_percents
        )
    if tenant_update.tip_tax_rate_percent is not None:
        tenant.tip_tax_rate_percent = max(
            0, min(100, int(tenant_update.tip_tax_rate_percent))
        )
    if tenant_update.tip_entry_mode is not None:
        m = (tenant_update.tip_entry_mode or "preset").strip().lower()
        if m not in ("preset", "overpayment"):
            raise HTTPException(
                status_code=400,
                detail="tip_entry_mode must be preset or overpayment",
            )
        tenant.tip_entry_mode = m

    if tenant_update.price_display_mode is not None:
        from .price_display import (
            PRICE_DISPLAY_EXCLUSIVE,
            PRICE_DISPLAY_INCLUSIVE,
            normalize_price_display_mode,
        )

        raw_mode = (tenant_update.price_display_mode or "").strip().lower()
        if raw_mode not in (PRICE_DISPLAY_INCLUSIVE, PRICE_DISPLAY_EXCLUSIVE):
            raise HTTPException(
                status_code=400,
                detail="price_display_mode must be inclusive or exclusive",
            )
        tenant.price_display_mode = normalize_price_display_mode(raw_mode)

    if tenant_update.staff_home_mode is not None:
        from .staff_home import (
            VALID_STAFF_HOME_MODES,
            normalize_staff_home_mode,
        )

        raw_home = (tenant_update.staff_home_mode or "").strip().lower()
        if raw_home not in VALID_STAFF_HOME_MODES:
            raise HTTPException(
                status_code=400,
                detail="staff_home_mode must be dashboard, tables_canvas, or waiter_floor",
            )
        tenant.staff_home_mode = normalize_staff_home_mode(raw_home)

    if tenant_update.public_layout_template is not None:
        from .public_layout import (
            VALID_PUBLIC_LAYOUT_TEMPLATES,
            normalize_public_layout_template,
        )

        raw_layout = (tenant_update.public_layout_template or "").strip().lower()
        if raw_layout not in VALID_PUBLIC_LAYOUT_TEMPLATES:
            raise HTTPException(
                status_code=400,
                detail="public_layout_template must be menu_first or storefront",
            )
        tenant.public_layout_template = normalize_public_layout_template(raw_layout)

    if tenant_update.storefront_nav_about is not None:
        tenant.storefront_nav_about = bool(tenant_update.storefront_nav_about)
    if tenant_update.storefront_nav_book is not None:
        tenant.storefront_nav_book = bool(tenant_update.storefront_nav_book)
    if tenant_update.storefront_nav_waitlist is not None:
        tenant.storefront_nav_waitlist = bool(tenant_update.storefront_nav_waitlist)

    if tenant_update.waiter_floor_recent_orders_limit is not None:
        from .waiter_floor_settings import clamp_waiter_floor_recent_orders_limit

        tenant.waiter_floor_recent_orders_limit = clamp_waiter_floor_recent_orders_limit(
            tenant_update.waiter_floor_recent_orders_limit
        )

    if tenant_update.billing_customer_import_match is not None:
        from .billing_customers_csv_import import (
            VALID_MATCH_MODES,
            normalize_match_mode,
        )

        raw_match = (tenant_update.billing_customer_import_match or "").strip().lower()
        if raw_match not in VALID_MATCH_MODES:
            raise HTTPException(
                status_code=400,
                detail="billing_customer_import_match must be email_then_tax_id or tax_id_then_email",
            )
        tenant.billing_customer_import_match = normalize_match_mode(raw_match)

    # Kitchen/Bar display timer thresholds (minutes)
    if tenant_update.kitchen_display_timer_yellow_minutes is not None:
        tenant.kitchen_display_timer_yellow_minutes = max(0, tenant_update.kitchen_display_timer_yellow_minutes)
    if tenant_update.kitchen_display_timer_orange_minutes is not None:
        tenant.kitchen_display_timer_orange_minutes = max(0, tenant_update.kitchen_display_timer_orange_minutes)
    if tenant_update.kitchen_display_timer_red_minutes is not None:
        tenant.kitchen_display_timer_red_minutes = max(0, tenant_update.kitchen_display_timer_red_minutes)

    if tenant_update.ui_modules is not None:
        if not isinstance(tenant_update.ui_modules, dict):
            raise HTTPException(status_code=400, detail="ui_modules must be an object")
        tenant.ui_modules = merge_tenant_ui_modules_patch(
            tenant.ui_modules, tenant_update.ui_modules
        )

    # Venue GPS (clock QR location verify, public order location checks, etc.)
    if tenant_update.latitude is not None:
        lat = float(tenant_update.latitude)
        if not math.isfinite(lat) or lat < -90.0 or lat > 90.0:
            raise HTTPException(
                status_code=400,
                detail="latitude must be a finite number between -90 and 90",
            )
        tenant.latitude = lat
    if tenant_update.longitude is not None:
        lon = float(tenant_update.longitude)
        if not math.isfinite(lon) or lon < -180.0 or lon > 180.0:
            raise HTTPException(
                status_code=400,
                detail="longitude must be a finite number between -180 and 180",
            )
        tenant.longitude = lon
    if tenant_update.location_radius_meters is not None:
        r = tenant_update.location_radius_meters
        if r < 0:
            raise HTTPException(
                status_code=400,
                detail="location_radius_meters must be non-negative",
            )
        tenant.location_radius_meters = int(r)
    if tenant_update.location_check_enabled is not None:
        tenant.location_check_enabled = tenant_update.location_check_enabled

    if tenant_update.clock_qr_location_verify is not None:
        tenant.clock_qr_location_verify = tenant_update.clock_qr_location_verify

    from .tenant_public_slug import ensure_tenant_public_slug

    ensure_tenant_public_slug(session, tenant)

    cash_after = tenant_activity_svc.snapshot_cash_settings(tenant)
    cash_changed = tenant_activity_svc.diff_cash_settings(cash_before, cash_after)
    if cash_changed and current_user.tenant_id is not None:
        keys = ", ".join(sorted(cash_changed.keys()))
        tenant_activity_svc.record_activity(
            session,
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action=tenant_activity_svc.ACTION_CASH_SETTINGS_CHANGE,
            summary=f"Cash/security settings changed: {keys}",
            payload={"changes": cash_changed},
        )

    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    # Get logo file size if exists
    logo_size = None
    if tenant.logo_filename:
        logo_path = (
            UPLOADS_DIR / str(current_user.tenant_id) / "logo" / tenant.logo_filename
        )
        logo_size = get_file_size(logo_path)

    # Convert tenant to dict and add file size (ensure id for client logo URL)
    # Exclude relationship to avoid serialization issues (users list)
    tenant_dict = tenant.model_dump(exclude={"users"})
    tenant_dict["id"] = tenant.id
    tenant_dict["logo_size_bytes"] = logo_size
    tenant_dict["logo_size_formatted"] = format_file_size(logo_size)

    _mask_tenant_secret_fields(tenant_dict)

    apply_tenant_currency_api_dict(tenant_dict)
    tenant_dict["ui_modules"] = resolve_tenant_ui_modules(tenant.ui_modules)
    from .staff_home import tenant_staff_home_mode
    from .waiter_floor_settings import tenant_waiter_floor_recent_orders_limit

    tenant_dict["staff_home_mode"] = tenant_staff_home_mode(tenant)
    tenant_dict["waiter_floor_recent_orders_limit"] = tenant_waiter_floor_recent_orders_limit(
        tenant
    )
    from .public_layout import apply_public_layout_api_dict

    apply_public_layout_api_dict(tenant_dict, tenant)

    tenant_dict.pop("clock_qr_token_hash", None)
    tenant_dict.pop("clock_qr_token_encrypted", None)
    tenant_dict["clock_qr_active"] = bool(tenant.clock_qr_token_hash)
    tenant_dict["clock_qr_downloadable"] = bool(
        tenant.clock_qr_token_hash and (tenant.clock_qr_token_encrypted or "").strip()
    )

    _attach_platform_readiness_to_tenant_dict(tenant_dict, tenant)

    from .tenant_custom_domain import (
        WELL_KNOWN_PATH,
        custom_domain_status,
        custom_domain_txt_name,
    )

    domain = (tenant.custom_domain or "").strip()
    challenge = (getattr(tenant, "custom_domain_challenge", None) or "").strip() or None
    tenant_dict["custom_domain_status"] = custom_domain_status(tenant)
    tenant_dict["custom_domain_challenge"] = challenge
    tenant_dict["custom_domain_txt_name"] = (
        custom_domain_txt_name(domain) if domain else None
    )
    tenant_dict["custom_domain_http_path"] = WELL_KNOWN_PATH if domain else None
    verified_at = getattr(tenant, "custom_domain_verified_at", None)
    tenant_dict["custom_domain_verified_at"] = (
        verified_at.isoformat() if verified_at is not None else None
    )

    return tenant_dict


@app.post("/tenant/settings/custom-domain/verify")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def verify_tenant_custom_domain(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """
    Check DNS TXT or HTTP well-known ownership proof for the pending custom_domain (#574).

    On success sets custom_domain_verified_at so resolve-host can route Host traffic.
    """
    from .tenant_custom_domain import (
        WELL_KNOWN_PATH,
        custom_domain_status,
        custom_domain_txt_name,
        verify_custom_domain_ownership,
    )

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not (tenant.custom_domain or "").strip():
        raise HTTPException(status_code=400, detail="No custom_domain set to verify")

    ok, method = verify_custom_domain_ownership(tenant)
    if not ok:
        raise HTTPException(
            status_code=400,
            detail=(
                "Ownership not verified. Add the DNS TXT record or serve the HTTP "
                "challenge file, then try again."
            ),
        )
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    domain = (tenant.custom_domain or "").strip()
    return {
        "ok": True,
        "method": method,
        "custom_domain": domain,
        "custom_domain_status": custom_domain_status(tenant),
        "custom_domain_verified_at": (
            tenant.custom_domain_verified_at.isoformat()
            if tenant.custom_domain_verified_at
            else None
        ),
        "custom_domain_txt_name": custom_domain_txt_name(domain) if domain else None,
        "custom_domain_http_path": WELL_KNOWN_PATH if domain else None,
    }


class TenantSmtpTestEmailBody(_BaseModel):
    """Optional override recipient for Settings → Email test send."""

    to_email: str | None = None


class TenantReservationConfirmationTestEmailBody(_BaseModel):
    """Optional recipient and unsaved subject/body draft for confirmation preview send."""

    to_email: str | None = None
    subject: str | None = None
    body: str | None = None


@app.post("/tenant/settings/test-email")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
async def tenant_settings_test_email(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
    body: TenantSmtpTestEmailBody = Body(default_factory=TenantSmtpTestEmailBody),
) -> dict:
    """Send one short SMTP test message to the current user (or optional to_email)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not email_svc.smtp_credentials_configured(tenant):
        raise HTTPException(
            status_code=400,
            detail="SMTP is not configured. Set credentials under Settings → Email, or configure server SMTP.",
        )
    to_raw = (body.to_email or current_user.email or "").strip()
    to_email = normalize_email_address(to_raw) if to_raw else None
    if not to_email:
        raise HTTPException(status_code=400, detail="Valid to_email required")
    from html import escape as _html_escape

    business = (tenant.name or "Satisfecho").strip() or "Satisfecho"
    subject = f"{business}: SMTP test"
    text = (
        f"This is a test email from {business} Settings → Email.\n"
        "If you received this, SMTP is working.\n"
    )
    html = (
        f"<p>This is a test email from <strong>{_html_escape(business)}</strong> "
        "Settings → Email.</p><p>If you received this, SMTP is working.</p>"
    )
    session.expunge(tenant)
    release_db_session(session)
    ok = await email_svc.send_email(
        to_email,
        subject,
        html,
        text_content=text,
        tenant=tenant,
    )
    if not ok:
        raise HTTPException(
            status_code=502,
            detail="Failed to send test email. Check SMTP host, port, TLS, and credentials.",
        )
    return {"ok": True, "to_email": to_email}


@app.post("/tenant/settings/test-reservation-confirmation-email")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
async def tenant_settings_test_reservation_confirmation_email(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
    body: TenantReservationConfirmationTestEmailBody = Body(
        default_factory=TenantReservationConfirmationTestEmailBody
    ),
) -> dict:
    """
    Send a sample reservation confirmation to check layout and {{placeholder}} replacement.

    Uses sample guest data. Optional subject/body apply the unsaved form draft (not persisted).
    """
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not email_svc.smtp_credentials_configured(tenant):
        raise HTTPException(
            status_code=400,
            detail="SMTP is not configured. Set credentials under Settings → Email, or configure server SMTP.",
        )
    to_raw = (body.to_email or current_user.email or "").strip()
    to_email = normalize_email_address(to_raw) if to_raw else None
    if not to_email:
        raise HTTPException(status_code=400, detail="Valid to_email required")
    draft_subject = body.subject
    draft_body = body.body
    session.expunge(tenant)
    release_db_session(session)
    ok = await email_svc.send_reservation_confirmation_preview(
        to_email,
        tenant,
        draft_subject=draft_subject,
        draft_body=draft_body,
        smtp_tenant=tenant,
    )
    if not ok:
        raise HTTPException(
            status_code=502,
            detail="Failed to send confirmation preview. Check SMTP host, port, TLS, and credentials.",
        )
    return {"ok": True, "to_email": to_email}


@app.post("/tenant/settings/clock-qr/regenerate")
def regenerate_tenant_clock_qr(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Generate a new venue clock QR token (plain token returned once)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    token = generate_clock_qr_token()
    tenant.clock_qr_token_hash = hash_clock_qr_token(token)
    tenant.clock_qr_token_encrypted = encrypt_clock_qr_token_for_storage(token)
    session.add(tenant)
    session.commit()
    return {"token": token, "clock_qr_active": True, "clock_qr_downloadable": True}


@app.get("/tenant/settings/clock-qr/token")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def get_tenant_clock_qr_token(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Return the venue clock QR plain token for printing (decrypted server-side; requires settings update)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not tenant.clock_qr_token_hash:
        raise HTTPException(status_code=404, detail="clock_qr_not_active")
    plain = decrypt_clock_qr_token_from_storage(tenant.clock_qr_token_encrypted)
    if not plain or not clock_qr_tokens_equal(tenant.clock_qr_token_hash, plain):
        raise HTTPException(
            status_code=409,
            detail="clock_qr_regenerate_required",
        )
    return {"token": plain, "clock_qr_active": True, "clock_qr_downloadable": True}


@app.delete("/tenant/settings/clock-qr")
def disable_tenant_clock_qr(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Disable venue QR requirement for clock actions."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tenant.clock_qr_token_hash = None
    tenant.clock_qr_token_encrypted = None
    session.add(tenant)
    session.commit()
    return {"status": "ok", "clock_qr_active": False, "clock_qr_downloadable": False}


def _validate_weekly_opening_hours_json(raw: str | None, *, required: bool) -> str | None:
    if raw is None or not str(raw).strip():
        if required:
            raise HTTPException(status_code=400, detail="opening_hours JSON is required")
        return None
    s = str(raw).strip()
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="opening_hours must be valid JSON") from None
    if not isinstance(obj, dict):
        raise HTTPException(status_code=400, detail="opening_hours must be a JSON object")
    return s


@app.get("/tenant/opening-hours/schedule")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_opening_hours_schedule(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """List baseline schedules and date overrides for the tenant (planned opening hours)."""
    tid = current_user.tenant_id
    baselines = session.exec(
        select(models.OpeningHoursBaselineSchedule)
        .where(models.OpeningHoursBaselineSchedule.tenant_id == tid)
        .order_by(models.OpeningHoursBaselineSchedule.effective_from.asc())
    ).all()
    overrides = session.exec(
        select(models.OpeningHoursDateOverride)
        .where(models.OpeningHoursDateOverride.tenant_id == tid)
        .order_by(models.OpeningHoursDateOverride.date_from.asc(), models.OpeningHoursDateOverride.id.asc())
    ).all()
    return {
        "baselines": [
            {
                "id": b.id,
                "effective_from": b.effective_from.isoformat(),
                "opening_hours": b.opening_hours,
                "note": b.note,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in baselines
            if b.id is not None
        ],
        "overrides": [
            {
                "id": o.id,
                "date_from": o.date_from.isoformat(),
                "date_to": o.date_to.isoformat(),
                "closed": o.closed,
                "opening_hours": o.opening_hours,
                "note": o.note,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in overrides
            if o.id is not None
        ],
    }


@app.post("/tenant/opening-hours/baselines")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_opening_hours_baseline(
    request: Request,
    response: Response,
    body: models.OpeningHoursBaselineCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Schedule a weekly opening-hours pattern from effective_from onward."""
    oh = _validate_weekly_opening_hours_json(body.opening_hours, required=True)
    row = models.OpeningHoursBaselineSchedule(
        tenant_id=current_user.tenant_id,
        effective_from=body.effective_from,
        opening_hours=oh or "",
        note=(body.note or "").strip() or None,
    )
    session.add(row)
    try:
        session.commit()
        session.refresh(row)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="A baseline for this effective_from date already exists.",
        ) from None
    return {"id": row.id}


@app.delete("/tenant/opening-hours/baselines/{baseline_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_opening_hours_baseline(
    baseline_id: int,
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Remove a planned baseline schedule row."""
    row = session.exec(
        select(models.OpeningHoursBaselineSchedule).where(
            models.OpeningHoursBaselineSchedule.id == baseline_id,
            models.OpeningHoursBaselineSchedule.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Baseline not found")
    session.delete(row)
    session.commit()
    return {"status": "ok"}


@app.post("/tenant/opening-hours/overrides")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_opening_hours_override(
    request: Request,
    response: Response,
    body: models.OpeningHoursOverrideCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Date-range override (closed or alternate weekly-style hours)."""
    if body.date_to < body.date_from:
        raise HTTPException(status_code=400, detail="date_to must be on or after date_from")
    oh: str | None = None
    if body.closed:
        if body.opening_hours is not None and str(body.opening_hours).strip():
            raise HTTPException(status_code=400, detail="closed overrides must not include opening_hours")
    else:
        oh = _validate_weekly_opening_hours_json(body.opening_hours, required=True)
    row = models.OpeningHoursDateOverride(
        tenant_id=current_user.tenant_id,
        date_from=body.date_from,
        date_to=body.date_to,
        closed=bool(body.closed),
        opening_hours=None if body.closed else oh,
        note=(body.note or "").strip() or None,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"id": row.id}


@app.delete("/tenant/opening-hours/overrides/{override_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_opening_hours_override(
    override_id: int,
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Remove a date-range override."""
    row = session.exec(
        select(models.OpeningHoursDateOverride).where(
            models.OpeningHoursDateOverride.id == override_id,
            models.OpeningHoursDateOverride.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Override not found")
    session.delete(row)
    session.commit()
    return {"status": "ok"}


@app.get("/tenant/opening-hours/effective-preview")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def preview_opening_hours_effective(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
    on_date: str = Query(..., description="Calendar date YYYY-MM-DD"),
) -> dict:
    """Weekly JSON effective for tenant settings preview on a calendar date."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    try:
        d = _parse_reservation_date(on_date.strip())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    preview = effective_weekly_json_preview(session, tenant, d)
    return {"date": d.isoformat(), "opening_hours": preview}


# Kitchen/Bar display timer settings (read/update by anyone with order access)
@app.get("/tenant/kitchen-display-settings")
def get_kitchen_display_settings(
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get kitchen/bar display timer thresholds and SLA expected-prep config (#450)."""
    from .kitchen_sla import settings_dict_from_tenant

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return settings_dict_from_tenant(tenant)


@app.put("/tenant/kitchen-display-settings")
def update_kitchen_display_settings(
    body: dict,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Update kitchen/bar display timer thresholds and SLA expected-prep config (#450)."""
    from .kitchen_sla import apply_settings_body, settings_dict_from_tenant

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    apply_settings_body(tenant, body if isinstance(body, dict) else {})
    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    return settings_dict_from_tenant(tenant)


# Kitchen / bar prep stations (KDS filtering, product mapping)
@app.get("/tenant/kitchen-stations")
def list_kitchen_stations(
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    rows = session.exec(
        select(models.KitchenStation)
        .where(models.KitchenStation.tenant_id == current_user.tenant_id)
        .order_by(models.KitchenStation.sort_order, models.KitchenStation.id)
    ).all()
    return [
        {
            "id": r.id,
            "tenant_id": r.tenant_id,
            "name": r.name,
            "sort_order": r.sort_order,
            "display_route": r.display_route,
        }
        for r in rows
    ]


@app.get("/tenant/kitchen-station-defaults")
def get_kitchen_station_defaults(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
) -> dict:
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return {
        "default_kitchen_station_id": tenant.default_kitchen_station_id,
        "default_bar_station_id": tenant.default_bar_station_id,
    }


@app.put("/tenant/kitchen-station-defaults")
def update_kitchen_station_defaults(
    body: models.KitchenStationDefaultsUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    data = body.model_dump(exclude_unset=True)
    if "default_kitchen_station_id" in data:
        val = data["default_kitchen_station_id"]
        if val:
            try:
                validate_kitchen_station_belongs(session, int(val), current_user.tenant_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid default kitchen station")
        tenant.default_kitchen_station_id = val
    if "default_bar_station_id" in data:
        val = data["default_bar_station_id"]
        if val:
            try:
                validate_kitchen_station_belongs(session, int(val), current_user.tenant_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid default bar station")
        tenant.default_bar_station_id = val
    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    return {
        "default_kitchen_station_id": tenant.default_kitchen_station_id,
        "default_bar_station_id": tenant.default_bar_station_id,
    }


@app.post("/tenant/kitchen-stations")
def create_kitchen_station(
    body: models.KitchenStationCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    try:
        route = normalize_display_route(body.display_route)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    row = models.KitchenStation(
        tenant_id=current_user.tenant_id,
        name=body.name.strip() or "Station",
        sort_order=int(body.sort_order),
        display_route=route,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "name": row.name,
        "sort_order": row.sort_order,
        "display_route": row.display_route,
    }


@app.put("/tenant/kitchen-stations/{station_id}")
def update_kitchen_station(
    station_id: int,
    body: models.KitchenStationUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    row = session.exec(
        select(models.KitchenStation).where(
            models.KitchenStation.id == station_id,
            models.KitchenStation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Station not found")
    if body.name is not None:
        row.name = body.name.strip() or row.name
    if body.sort_order is not None:
        row.sort_order = int(body.sort_order)
    if body.display_route is not None:
        try:
            row.display_route = normalize_display_route(body.display_route)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    session.add(row)
    session.commit()
    session.refresh(row)
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "name": row.name,
        "sort_order": row.sort_order,
        "display_route": row.display_route,
    }


@app.delete("/tenant/kitchen-stations/{station_id}")
def delete_kitchen_station(
    station_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    row = session.exec(
        select(models.KitchenStation).where(
            models.KitchenStation.id == station_id,
            models.KitchenStation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Station not found")
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if tenant:
        if tenant.default_kitchen_station_id == station_id:
            tenant.default_kitchen_station_id = None
            session.add(tenant)
        if tenant.default_bar_station_id == station_id:
            tenant.default_bar_station_id = None
            session.add(tenant)
    for p in session.exec(
        select(models.Product).where(
            models.Product.tenant_id == current_user.tenant_id,
            models.Product.kitchen_station_id == station_id,
        )
    ).all():
        p.kitchen_station_id = None
        session.add(p)
    session.delete(row)
    session.commit()
    return {"status": "deleted", "id": station_id}


# ============ TAXES (IVA) ============


@app.get("/taxes")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_taxes(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
    current_only: bool = Query(True, description="If true, only return taxes valid today"),
) -> list[dict]:
    """List taxes for the current tenant. Optionally filter to those valid today."""
    # Auto-seed default Spanish IVA taxes when a tenant has none yet.
    # This prevents Settings dropdowns from rendering as an empty list.
    has_any = session.exec(
        select(models.Tax.id).where(models.Tax.tenant_id == current_user.tenant_id).limit(1)
    ).first()
    if not has_any:
        from app.seeds.seed_spanish_taxes import seed_spanish_taxes

        seed_spanish_taxes(tenant_id=current_user.tenant_id, set_default=True)

    query = select(models.Tax).where(models.Tax.tenant_id == current_user.tenant_id)
    if current_only:
        today = date.today()
        query = query.where(models.Tax.valid_from <= today).where(
            (models.Tax.valid_to.is_(None)) | (models.Tax.valid_to >= today)
        )
    taxes = session.exec(query.order_by(models.Tax.valid_from.desc())).all()
    return [
        {
            "id": t.id,
            "tenant_id": t.tenant_id,
            "name": t.name,
            "rate_percent": t.rate_percent,
            "valid_from": t.valid_from.isoformat() if t.valid_from else None,
            "valid_to": t.valid_to.isoformat() if t.valid_to else None,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in taxes
    ]


@app.post("/taxes")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_tax(
    request: Request,
    response: Response,
    data: models.TaxCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Create a tax rate for the tenant."""
    if data.valid_to is not None and data.valid_from > data.valid_to:
        raise HTTPException(status_code=400, detail="valid_from must be before valid_to")
    tax = models.Tax(
        tenant_id=current_user.tenant_id,
        name=data.name,
        rate_percent=data.rate_percent,
        valid_from=data.valid_from,
        valid_to=data.valid_to,
    )
    session.add(tax)
    session.commit()
    session.refresh(tax)
    return {
        "id": tax.id,
        "tenant_id": tax.tenant_id,
        "name": tax.name,
        "rate_percent": tax.rate_percent,
        "valid_from": tax.valid_from.isoformat(),
        "valid_to": tax.valid_to.isoformat() if tax.valid_to else None,
        "created_at": tax.created_at.isoformat() if tax.created_at else None,
    }


@app.put("/taxes/{tax_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def update_tax(
    request: Request,
    response: Response,
    tax_id: int,
    data: models.TaxUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update a tax (e.g. set valid_to when rate changes)."""
    tax = session.exec(
        select(models.Tax).where(
            models.Tax.id == tax_id,
            models.Tax.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not tax:
        raise HTTPException(status_code=404, detail="Tax not found")
    if data.name is not None:
        tax.name = data.name
    if data.rate_percent is not None:
        tax.rate_percent = data.rate_percent
    if data.valid_from is not None:
        tax.valid_from = data.valid_from
    if data.valid_to is not None:
        tax.valid_to = data.valid_to
    if tax.valid_to is not None and tax.valid_from > tax.valid_to:
        raise HTTPException(status_code=400, detail="valid_from must be before valid_to")
    session.add(tax)
    session.commit()
    session.refresh(tax)
    return {
        "id": tax.id,
        "tenant_id": tax.tenant_id,
        "name": tax.name,
        "rate_percent": tax.rate_percent,
        "valid_from": tax.valid_from.isoformat(),
        "valid_to": tax.valid_to.isoformat() if tax.valid_to else None,
        "created_at": tax.created_at.isoformat() if tax.created_at else None,
    }


@app.delete("/taxes/{tax_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_tax(
    request: Request,
    response: Response,
    tax_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a tax. Fails if it is the tenant default or used by products."""
    tax = session.exec(
        select(models.Tax).where(
            models.Tax.id == tax_id,
            models.Tax.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not tax:
        raise HTTPException(status_code=404, detail="Tax not found")
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if tenant and getattr(tenant, "default_tax_id", None) == tax_id:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete the default tax. Set another tax as default first.",
        )
    session.delete(tax)
    session.commit()
    return {"status": "deleted", "id": tax_id}


def _infer_content_type_from_filename(filename: str | None) -> str | None:
    """Infer image content type from file extension when client does not send Content-Type."""
    if not filename:
        return None
    ext = Path(filename).suffix.lower()
    mapping = {
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".avif": "image/avif",
    }
    return mapping.get(ext)


def _resolve_raster_image_content_type(file: UploadFile, contents: bytes) -> str | None:
    """Resolve Content-Type when the client omits it or sends application/octet-stream (GitHub #40)."""
    ct = file.content_type
    if ct in ALLOWED_IMAGE_TYPES:
        return ct
    inferred = _infer_content_type_from_filename(file.filename)
    if inferred in ALLOWED_IMAGE_TYPES:
        return inferred
    try:
        image = Image.open(BytesIO(contents))
        fmt = (image.format or "").upper()
        pil_to_mime = {
            "JPEG": "image/jpeg",
            "PNG": "image/png",
            "WEBP": "image/webp",
            "AVIF": "image/avif",
        }
        return pil_to_mime.get(fmt)
    except Exception:
        return None


def _delete_product_image_on_disk(image_filename: str | None, tenant_id: int) -> None:
    """Remove prior image file; handles tenant-owned files and catalog paths under providers/ (GitHub #40)."""
    if not image_filename:
        return
    fn = image_filename.replace("\\", "/").strip("/")
    uploads_root = UPLOADS_DIR.resolve()
    try:
        if fn.startswith("providers/"):
            path = (UPLOADS_DIR / fn).resolve()
        else:
            safe_name = Path(fn).name
            path = (UPLOADS_DIR / str(tenant_id) / "products" / safe_name).resolve()
        if path.is_relative_to(uploads_root) and path.is_file():
            path.unlink()
    except (OSError, ValueError):
        pass


@app.post("/tenant/logo")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_upload_per_hour', 10)}/hour",
    key_func=_rate_limit_key_user,
)
async def upload_tenant_logo(
    request: Request,
    response: Response,
    file: Annotated[UploadFile, File()],
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Upload a logo for the tenant/business."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Validate content type (logo allows SVG in addition to raster images)
    # Some clients do not send Content-Type for multipart file; infer from filename
    allowed_logo_types = ALLOWED_IMAGE_TYPES | {"image/svg+xml"}
    content_type = file.content_type or _infer_content_type_from_filename(file.filename)
    if content_type not in allowed_logo_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(sorted(allowed_logo_types))}",
        )

    # Read file and check size
    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {MAX_IMAGE_SIZE // (1024 * 1024)}MB",
        )

    is_svg = content_type == "image/svg+xml"
    if is_svg:
        # Sanitize SVG (no PIL re-encode); reject script-bearing / unsafe markup (#419)
        try:
            contents = sanitize_svg(contents)
        except SvgSanitizeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        contents = optimize_image(contents, content_type)

    # Create tenant logo directory
    tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "logo"
    tenant_dir.mkdir(parents=True, exist_ok=True)

    # Delete old logo if exists
    if tenant.logo_filename:
        old_path = tenant_dir / tenant.logo_filename
        if old_path.exists():
            old_path.unlink()

    # Generate unique filename
    ext = Path(file.filename or ("logo.svg" if is_svg else "logo.jpg")).suffix.lower()
    if is_svg:
        if ext != ".svg":
            ext = ".svg"
    elif ext not in [".jpg", ".jpeg", ".png", ".webp", ".avif"]:
        ext = ".jpg"
    new_filename = f"{uuid4()}{ext}"

    # Save file
    file_path = tenant_dir / new_filename
    file_path.write_bytes(contents)

    # Update tenant
    tenant.logo_filename = new_filename
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    # Get file size for response (ensure id for client logo URL)
    # Exclude relationship to avoid serialization issues (users list)
    logo_size = get_file_size(file_path)
    tenant_dict = tenant.model_dump(exclude={"users"})
    tenant_dict["id"] = tenant.id
    tenant_dict["logo_size_bytes"] = logo_size
    tenant_dict["logo_size_formatted"] = format_file_size(logo_size)

    # Don't expose full secret key - only show last 4 characters for verification
    _mask_tenant_secret_fields(tenant_dict)

    return tenant_dict


@app.delete("/tenant/logo")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_tenant_logo(
    request: Request,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Remove the tenant logo image."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    if tenant.logo_filename:
        tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "logo"
        path = tenant_dir / tenant.logo_filename
        if path.exists():
            path.unlink()
        tenant.logo_filename = None
        session.add(tenant)
        session.commit()
        session.refresh(tenant)

    tenant_dict = tenant.model_dump(mode="json", exclude={"users"})
    tenant_dict["id"] = tenant.id
    tenant_dict["logo_size_bytes"] = None
    tenant_dict["logo_size_formatted"] = format_file_size(None)

    _mask_tenant_secret_fields(tenant_dict)
    return JSONResponse(content=tenant_dict)


@app.post("/tenant/header-background")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_upload_per_hour', 10)}/hour",
    key_func=_rate_limit_key_user,
)
async def upload_tenant_header_background(
    request: Request,
    file: Annotated[UploadFile, File()],
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Upload a header background image for public-facing pages (book, menu, reservation view)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    content_type = file.content_type or _infer_content_type_from_filename(file.filename)
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(sorted(ALLOWED_IMAGE_TYPES))}",
        )

    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {MAX_IMAGE_SIZE // (1024 * 1024)}MB",
        )

    contents = optimize_image(contents, content_type)

    tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "header"
    tenant_dir.mkdir(parents=True, exist_ok=True)

    if tenant.header_background_filename:
        old_path = tenant_dir / tenant.header_background_filename
        if old_path.exists():
            old_path.unlink()

    ext = Path(file.filename or "header.jpg").suffix.lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".avif"]:
        ext = ".jpg"
    new_filename = f"{uuid4()}{ext}"

    file_path = tenant_dir / new_filename
    file_path.write_bytes(contents)

    tenant.header_background_filename = new_filename
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    tenant_dict = tenant.model_dump(mode="json", exclude={"users"})
    tenant_dict["id"] = tenant.id
    _mask_tenant_secret_fields(tenant_dict)
    return JSONResponse(content=tenant_dict)


@app.delete("/tenant/header-background")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_tenant_header_background(
    request: Request,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Remove the tenant header background image."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    if tenant.header_background_filename:
        tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "header"
        path = tenant_dir / tenant.header_background_filename
        if path.exists():
            path.unlink()
        tenant.header_background_filename = None
        session.add(tenant)
        session.commit()
        session.refresh(tenant)

    tenant_dict = tenant.model_dump(mode="json", exclude={"users"})
    tenant_dict["id"] = tenant.id
    _mask_tenant_secret_fields(tenant_dict)
    return JSONResponse(content=tenant_dict)


# ============ PRODUCTS ============


@app.get("/products")
def list_products(
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_READ))],
    session: Session = Depends(get_session),
) -> list[models.Product]:
    """List all products for the tenant.
    
    Returns all Product entries. Also:
    1. Creates Product entries for TenantProducts that don't have a linked Product entry
    2. Updates existing Product entries that are missing images but have a linked TenantProduct with provider_product
    """
    # Get all Product entries (own tenant + group-shared when enabled)
    product_tenant_ids = rg.accessible_product_tenant_ids(session, current_user.tenant_id)
    products = session.exec(
        select(models.Product).where(models.Product.tenant_id.in_(product_tenant_ids))
    ).all()
    
    # Get TenantProducts that don't have a linked Product entry
    tenant_products_without_product = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.tenant_id == current_user.tenant_id,
            models.TenantProduct.product_id.is_(None)
        )
    ).all()
    
    # Create Product entries for TenantProducts that don't have one
    for tp in tenant_products_without_product:
        # Get catalog item for category/subcategory
        catalog_item = session.exec(
            select(models.ProductCatalog).where(models.ProductCatalog.id == tp.catalog_id)
        ).first()
        
        # Get image from TenantProduct or provider product
        image_filename = tp.image_filename
        if not image_filename and tp.provider_product_id:
            # Try to get image from provider product
            provider_product = session.exec(
                select(models.ProviderProduct).where(models.ProviderProduct.id == tp.provider_product_id)
            ).first()
            if provider_product and provider_product.image_filename:
                provider = session.exec(
                    select(models.Provider).where(models.Provider.id == provider_product.provider_id)
                ).first()
                if provider:
                    image_filename = provider_product_stored_image_path(
                        provider.token, provider_product.image_filename
                    )

        sell_price = tp.price_cents
        if sell_price is None:
            sell_price = _price_cents_from_tenant_product_row(session, tp)
        if sell_price is None:
            continue

        # Create Product entry
        product = models.Product(
            tenant_id=tp.tenant_id,
            name=tp.name,
            price_cents=sell_price,
            description=catalog_item.description if catalog_item else None,
            image_filename=image_filename,
            ingredients=tp.ingredients,
            category=catalog_item.category if catalog_item else None,
            subcategory=catalog_item.subcategory if catalog_item else None,
        )
        session.add(product)
        session.flush()  # Flush to get the ID
        session.refresh(product)
        
        # Link TenantProduct to the new Product
        tp.product_id = product.id
        session.add(tp)
        
        products.append(product)
    
    # Update existing Product entries that are missing images or descriptions
    updated_count = 0
    for product in products:
        # Find linked TenantProduct
        tenant_product = session.exec(
            select(models.TenantProduct).where(
                models.TenantProduct.product_id == product.id,
                models.TenantProduct.tenant_id == current_user.tenant_id
            )
        ).first()

        if tenant_product:
            # Backfill description from catalog if missing
            if not product.description and tenant_product.catalog_id:
                catalog_item = session.exec(
                    select(models.ProductCatalog).where(models.ProductCatalog.id == tenant_product.catalog_id)
                ).first()
                if catalog_item and catalog_item.description:
                    product.description = catalog_item.description
                    session.add(product)
                    updated_count += 1

            # Repair image only when missing/orphan; never overwrite valid custom uploads
            repaired = repair_product_image_filename(session, product, tenant_product)
            if repaired != product.image_filename:
                product.image_filename = repaired
                session.add(product)
                updated_count += 1
    
    # Commit all changes
    if tenant_products_without_product or updated_count > 0:
        session.commit()
        # Refresh products to get updated image_filename
        for product in products:
            session.refresh(product)
    
    return products


@app.post("/products")
def create_product(
    product: models.Product,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> models.Product:
    product.tenant_id = current_user.tenant_id
    if product.category is not None:
        from .category_codes import normalize_product_category

        product.category = normalize_product_category(product.category)
    if getattr(product, "kitchen_station_id", None):
        try:
            validate_kitchen_station_belongs(
                session, product.kitchen_station_id, current_user.tenant_id
            )
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid kitchen station")
    if getattr(product, "stock_qty", 0) is not None and int(product.stock_qty) < 0:
        raise HTTPException(status_code=400, detail="stock_qty must be >= 0")
    if getattr(product, "stock_alert_level", 0) is not None and int(product.stock_alert_level) < 0:
        raise HTTPException(status_code=400, detail="stock_alert_level must be >= 0")
    if getattr(product, "expected_prep_minutes", None) is not None:
        try:
            epm = int(product.expected_prep_minutes)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="expected_prep_minutes must be an integer")
        if epm < 0:
            raise HTTPException(status_code=400, detail="expected_prep_minutes must be >= 0")
        product.expected_prep_minutes = epm
    product.stock_alert_enabled = bool(getattr(product, "stock_alert_enabled", False))
    product.stock_qty = int(getattr(product, "stock_qty", 0) or 0)
    product.stock_alert_level = int(getattr(product, "stock_alert_level", 0) or 0)
    product.skip_kitchen = bool(getattr(product, "skip_kitchen", False))
    product.course = normalize_course(getattr(product, "course", None))
    session.add(product)
    session.commit()
    session.refresh(product)
    from . import platform_activation as platform_activation_svc

    platform_activation_svc.claim_activation_event_best_effort(
        current_user.tenant_id, platform_activation_svc.EVENT_FIRST_MENU_ITEM
    )
    return product


@app.put("/products/{product_id}")
def update_product(
    product_id: int,
    product_update: models.ProductUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> models.Product:
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    if product_update.name is not None:
        product.name = product_update.name
    if product_update.price_cents is not None:
        product.price_cents = product_update.price_cents
    if product_update.cost_cents is not None:
        product.cost_cents = product_update.cost_cents
    if product_update.ingredients is not None:
        product.ingredients = product_update.ingredients
    if product_update.category is not None:
        from .category_codes import normalize_product_category

        product.category = normalize_product_category(product_update.category)
    if product_update.subcategory is not None:
        product.subcategory = product_update.subcategory
    if product_update.tax_id is not None:
        if product_update.tax_id:
            tax = session.get(models.Tax, product_update.tax_id)
            if not tax or tax.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=400, detail="Invalid tax")
        product.tax_id = product_update.tax_id or None
    if product_update.available_from is not None:
        product.available_from = product_update.available_from
    if product_update.available_until is not None:
        product.available_until = product_update.available_until

    pu = product_update.model_dump(exclude_unset=True)
    if "kitchen_station_id" in pu:
        val = pu["kitchen_station_id"]
        if val is None:
            product.kitchen_station_id = None
        else:
            try:
                validate_kitchen_station_belongs(session, int(val), current_user.tenant_id)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid kitchen station")
            product.kitchen_station_id = int(val)
    if "stock_alert_enabled" in pu:
        product.stock_alert_enabled = bool(pu["stock_alert_enabled"])
    if "stock_qty" in pu:
        qty = int(pu["stock_qty"] if pu["stock_qty"] is not None else 0)
        if qty < 0:
            raise HTTPException(status_code=400, detail="stock_qty must be >= 0")
        product.stock_qty = qty
    if "stock_alert_level" in pu:
        level = int(pu["stock_alert_level"] if pu["stock_alert_level"] is not None else 0)
        if level < 0:
            raise HTTPException(status_code=400, detail="stock_alert_level must be >= 0")
        product.stock_alert_level = level
    if "skip_kitchen" in pu:
        product.skip_kitchen = bool(pu["skip_kitchen"])
    if "course" in pu and pu["course"] is not None:
        product.course = normalize_course(pu["course"])
    if "expected_prep_minutes" in pu:
        val = pu["expected_prep_minutes"]
        if val is None or val == "":
            product.expected_prep_minutes = None
        else:
            try:
                epm = int(val)
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="expected_prep_minutes must be an integer")
            if epm < 0:
                raise HTTPException(status_code=400, detail="expected_prep_minutes must be >= 0")
            product.expected_prep_minutes = epm

    session.add(product)
    # Sync availability dates to linked TenantProduct(s) so customer menu stays consistent
    if product_update.available_from is not None or product_update.available_until is not None:
        linked = session.exec(
            select(models.TenantProduct).where(
                models.TenantProduct.product_id == product.id,
                models.TenantProduct.tenant_id == current_user.tenant_id,
            )
        ).all()
        for tp in linked:
            if product_update.available_from is not None:
                tp.available_from = product_update.available_from
            if product_update.available_until is not None:
                tp.available_until = product_update.available_until
            session.add(tp)
    session.commit()
    session.refresh(product)
    return product


def _clear_product_references_before_delete(
    session: Session,
    tenant_id: int,
    product_ids: list[int],
) -> None:
    """Unlink or remove rows that reference product before delete (DB FKs may lack ON DELETE)."""
    if not product_ids:
        return
    for tp in session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.tenant_id == tenant_id,
            models.TenantProduct.product_id.in_(product_ids),
        )
    ).all():
        session.delete(tp)
    for recipe in session.exec(
        select(inventory_models.ProductRecipe).where(
            inventory_models.ProductRecipe.tenant_id == tenant_id,
            inventory_models.ProductRecipe.product_id.in_(product_ids),
        )
    ).all():
        session.delete(recipe)
    for question in session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.tenant_id == tenant_id,
            models.ProductQuestion.product_id.in_(product_ids),
        )
    ).all():
        session.delete(question)


@app.delete("/products/all")
def delete_all_products(
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete every product for the current tenant."""
    products = session.exec(
        select(models.Product).where(models.Product.tenant_id == current_user.tenant_id)
    ).all()
    product_ids = [p.id for p in products if p.id is not None]
    count = len(products)
    _clear_product_references_before_delete(session, current_user.tenant_id, product_ids)
    for product in products:
        session.delete(product)
    session.commit()
    return {"status": "deleted", "count": count}


@app.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    _clear_product_references_before_delete(session, current_user.tenant_id, [product_id])
    session.delete(product)
    session.commit()
    return {"status": "deleted", "id": product_id}


@app.post("/products/{product_id}/image")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_upload_per_hour', 10)}/hour",
    key_func=_rate_limit_key_user,
)
async def upload_product_image(
    request: Request,
    product_id: int,
    file: Annotated[UploadFile, File()],
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Upload an image for a product. Validates file type and size."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Read file and check size (before content-type sniff; GitHub #40)
    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {MAX_IMAGE_SIZE // (1024 * 1024)}MB",
        )

    content_type = _resolve_raster_image_content_type(file, contents)
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(sorted(ALLOWED_IMAGE_TYPES))}",
        )

    # Optimize image locally
    contents = optimize_image(contents, content_type)

    # Create tenant upload directory
    tenant_dir = UPLOADS_DIR / str(current_user.tenant_id) / "products"
    tenant_dir.mkdir(parents=True, exist_ok=True)

    # Delete old image if exists (tenant path or catalog providers/... path)
    _delete_product_image_on_disk(product.image_filename, current_user.tenant_id)

    # Generate unique filename
    ext = Path(file.filename or "image.jpg").suffix.lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".avif"]:
        ext = ".jpg"
    new_filename = f"{uuid4()}{ext}"

    # Save file
    file_path = tenant_dir / new_filename
    file_path.write_bytes(contents)

    # Update product
    product.image_filename = new_filename
    session.add(product)
    session.commit()
    session.refresh(product)

    # Get file size for response
    image_size = get_file_size(file_path)
    product_dict = product.model_dump(mode="json")
    product_dict["image_size_bytes"] = image_size
    product_dict["image_size_formatted"] = format_file_size(image_size)

    # JSONResponse so slowapi can inject rate-limit headers (requires a Response instance)
    return JSONResponse(content=product_dict, status_code=status.HTTP_200_OK)


@app.get("/products/{product_id}/questions")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_product_questions(
    request: Request,
    response: Response,
    product_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List customization questions for a product (staff)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    questions = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        ).order_by(models.ProductQuestion.sort_order, models.ProductQuestion.id)
    ).all()
    return [
        {
            "id": q.id,
            "type": q.type.value if hasattr(q.type, "value") else str(q.type),
            "label": q.label,
            "options": q.options,
            "sort_order": q.sort_order,
            "required": q.required,
            "multi": (
                choice_options_is_multi(q.options)
                if q.type == models.ProductQuestionType.choice
                else False
            ),
        }
        for q in questions
    ]


def _normalize_choice_option_entry(entry: Any) -> str | dict:
    """
    Normalize one choice option: plain string (delta 0) or
    {"label": str, "price_delta_cents": int} when priced (#451).
    """
    label, delta = parse_choice_option_entry(entry)
    if not label:
        raise HTTPException(
            status_code=422,
            detail="choice option label cannot be empty",
        )
    if abs(delta) > MAX_ABS_PRICE_DELTA_CENTS:
        raise HTTPException(
            status_code=422,
            detail=f"price_delta_cents must be between -{MAX_ABS_PRICE_DELTA_CENTS} and {MAX_ABS_PRICE_DELTA_CENTS}",
        )
    if delta == 0:
        return label
    return {"label": label, "price_delta_cents": delta}


def _validate_product_question_options(
    qtype: models.ProductQuestionType, options: dict | list | None
) -> dict | list | None:
    """Normalize and validate options for choice / scale / text."""
    if qtype == models.ProductQuestionType.text:
        return None
    if qtype == models.ProductQuestionType.choice:
        if options is None:
            raise HTTPException(
                status_code=422,
                detail="choice questions require options as a non-empty list of strings or {choices, multi}",
            )
        if isinstance(options, list):
            opts = [_normalize_choice_option_entry(x) for x in options]
            opts = [o for o in opts if o]
            if not opts:
                raise HTTPException(
                    status_code=422,
                    detail="choice questions require at least one option",
                )
            return opts
        if isinstance(options, dict):
            multi = bool(options.get("multi"))
            raw_choices = options.get("choices")
            if not isinstance(raw_choices, list):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "choice options must be a list of strings/{label, price_delta_cents} "
                        "or {choices: [...], multi?: boolean}"
                    ),
                )
            opts = [_normalize_choice_option_entry(x) for x in raw_choices]
            opts = [o for o in opts if o]
            if not opts:
                raise HTTPException(
                    status_code=422,
                    detail="choice questions require at least one option in choices",
                )
            return {"choices": opts, "multi": multi}
        raise HTTPException(
            status_code=422,
            detail=(
                "choice options must be a JSON array of strings/{label, price_delta_cents} "
                "or {choices: [...], multi?: boolean}"
            ),
        )
    if qtype == models.ProductQuestionType.scale:
        if options is None or not isinstance(options, dict):
            raise HTTPException(
                status_code=422,
                detail='scale questions require options as {"min": int, "max": int}',
            )
        try:
            mn = int(options["min"])
            mx = int(options["max"])
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(
                status_code=422,
                detail='scale options must be {"min": int, "max": int}',
            ) from e
        if mn >= mx:
            raise HTTPException(
                status_code=422, detail="scale min must be less than max"
            )
        return {"min": mn, "max": mx}
    return options


@app.post("/products/{product_id}/questions")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_product_question(
    request: Request,
    response: Response,
    product_id: int,
    body: models.ProductQuestionCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Add a customization question to a product (staff)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    lab = body.label.strip() if isinstance(body.label, str) else body.label
    if not lab:
        raise HTTPException(status_code=422, detail="label cannot be empty")
    opts = _validate_product_question_options(body.type, body.options)
    question = models.ProductQuestion(
        tenant_id=current_user.tenant_id,
        product_id=product_id,
        type=body.type,
        label=lab,
        options=opts,
        sort_order=body.sort_order,
        required=body.required,
    )
    session.add(question)
    session.commit()
    session.refresh(question)
    return {
        "id": question.id,
        "type": question.type.value if hasattr(question.type, "value") else str(question.type),
        "label": question.label,
        "options": question.options,
        "sort_order": question.sort_order,
        "required": question.required,
        "multi": (
            choice_options_is_multi(question.options)
            if question.type == models.ProductQuestionType.choice
            else False
        ),
    }


@app.patch("/products/{product_id}/questions/{question_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def update_product_question(
    request: Request,
    response: Response,
    product_id: int,
    question_id: int,
    body: models.ProductQuestionUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update a customization question (staff)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    question = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.id == question_id,
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    old_type = question.type
    new_type = body.type if body.type is not None else question.type

    if body.label is not None:
        lab = body.label.strip()
        if not lab:
            raise HTTPException(status_code=422, detail="label cannot be empty")
        question.label = lab

    if body.sort_order is not None:
        question.sort_order = body.sort_order

    if body.required is not None:
        question.required = body.required

    if body.options is not None:
        question.options = _validate_product_question_options(new_type, body.options)
    elif body.type is not None and body.type != old_type:
        question.options = _validate_product_question_options(new_type, None)

    if body.type is not None:
        question.type = body.type

    session.add(question)
    session.commit()
    session.refresh(question)
    return {
        "id": question.id,
        "type": question.type.value if hasattr(question.type, "value") else str(question.type),
        "label": question.label,
        "options": question.options,
        "sort_order": question.sort_order,
        "required": question.required,
        "multi": (
            choice_options_is_multi(question.options)
            if question.type == models.ProductQuestionType.choice
            else False
        ),
    }


@app.delete("/products/{product_id}/questions/{question_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_product_question(
    request: Request,
    response: Response,
    product_id: int,
    question_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a customization question (staff)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    question = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.id == question_id,
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    session.delete(question)
    session.commit()
    return {"status": "deleted", "id": question_id}


@app.put("/products/{product_id}/questions/reorder")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def reorder_product_questions(
    request: Request,
    response: Response,
    product_id: int,
    body: models.ProductQuestionReorder,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """Set sort_order from the given question id order (0, 1, 2, …)."""
    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    existing = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        )
    ).all()
    existing_ids = {q.id for q in existing if q.id is not None}
    if set(body.question_ids) != existing_ids:
        raise HTTPException(
            status_code=422,
            detail="question_ids must include every question for this product exactly once",
        )

    id_to_question = {q.id: q for q in existing if q.id is not None}
    for i, qid in enumerate(body.question_ids):
        id_to_question[qid].sort_order = i
        session.add(id_to_question[qid])
    session.commit()

    questions = session.exec(
        select(models.ProductQuestion).where(
            models.ProductQuestion.product_id == product_id,
            models.ProductQuestion.tenant_id == current_user.tenant_id,
        ).order_by(models.ProductQuestion.sort_order, models.ProductQuestion.id)
    ).all()
    return [
        {
            "id": q.id,
            "type": q.type.value if hasattr(q.type, "value") else str(q.type),
            "label": q.label,
            "options": q.options,
            "sort_order": q.sort_order,
            "required": q.required,
        }
        for q in questions
    ]


# ============ PROVIDERS ============


@app.get("/providers")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_providers(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
    active_only: bool = True,
) -> list[models.Provider]:
    """List product providers: global (tenant_id is null) and this tenant's personal providers."""
    query = select(models.Provider).where(
        (models.Provider.tenant_id.is_(None)) | (models.Provider.tenant_id == current_user.tenant_id)
    )
    if active_only:
        query = query.where(models.Provider.is_active == True)
    return session.exec(query.order_by(models.Provider.name)).all()


@app.get("/providers/{provider_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def get_provider(
    request: Request,
    response: Response,
    provider_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
) -> models.Provider:
    """Get a specific provider (global or owned by current tenant)."""
    provider = session.exec(
        select(models.Provider).where(models.Provider.id == provider_id)
    ).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider.tenant_id is not None and provider.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider


@app.post("/providers")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_provider(
    request: Request,
    response: Response,
    body: models.ProviderCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_WRITE))],
    session: Session = Depends(get_session),
) -> models.Provider:
    """Create a personal provider for the current tenant (owner/admin). Name is unique per tenant."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    existing = session.exec(
        select(models.Provider).where(
            models.Provider.tenant_id == current_user.tenant_id,
            models.Provider.name == body.name,
        )
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="A provider with this name already exists")
    provider = models.Provider(
        tenant_id=current_user.tenant_id,
        name=body.name,
        url=body.url,
        full_company_name=body.full_company_name,
        address=body.address,
        tax_number=body.tax_number,
        phone=body.phone,
        email=body.email,
    )
    session.add(provider)
    session.commit()
    session.refresh(provider)
    return provider


@app.patch("/providers/{provider_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def update_personal_provider(
    request: Request,
    response: Response,
    provider_id: int,
    body: models.PersonalProviderUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_WRITE))],
    session: Session = Depends(get_session),
) -> models.Provider:
    """Update a tenant-owned (personal) provider. Global/catalog providers cannot be edited here."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    provider = session.exec(
        select(models.Provider).where(models.Provider.id == provider_id)
    ).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Catalog providers cannot be edited from restaurant settings",
        )
    if provider.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Provider not found")

    data = body.model_dump(exclude_unset=True)
    if "name" in data:
        new_name = (data["name"] or "").strip()
        if not new_name:
            raise HTTPException(status_code=422, detail="Name cannot be empty")
        if new_name != provider.name:
            existing = session.exec(
                select(models.Provider).where(
                    models.Provider.tenant_id == current_user.tenant_id,
                    models.Provider.name == new_name,
                    models.Provider.id != provider.id,
                )
            ).first()
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail="A provider with this name already exists",
                )
        provider.name = new_name
    str_fields = (
        "url",
        "full_company_name",
        "address",
        "tax_number",
        "phone",
        "email",
    )
    for key in str_fields:
        if key not in data:
            continue
        val = data[key]
        if val is None:
            setattr(provider, key, None)
        else:
            s = str(val).strip()
            setattr(provider, key, s or None)
    if "is_active" in data and data["is_active"] is not None:
        provider.is_active = bool(data["is_active"])

    session.add(provider)
    session.commit()
    session.refresh(provider)
    return provider


# ============ PRODUCT CATALOG ============


@app.get("/catalog")
async def list_catalog(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
    category: str | None = None,
    subcategory: str | None = None,
    search: str | None = None,
):
    """List products from catalog with price comparison across providers."""
    query = select(models.ProductCatalog)

    if category:
        query = query.where(models.ProductCatalog.category == category)
    if subcategory:
        query = query.where(models.ProductCatalog.subcategory == subcategory)
    if search:
        search_term = f"%{search.lower()}%"
        query = query.where(
            (models.ProductCatalog.name.ilike(search_term))
            | (models.ProductCatalog.description.ilike(search_term))
        )

    catalog_items = session.exec(query.order_by(models.ProductCatalog.name)).all()

    result = []
    for item in catalog_items:
        # Get all provider products for this catalog item
        provider_products = session.exec(
            select(models.ProviderProduct).where(
                models.ProviderProduct.catalog_id == item.id,
                models.ProviderProduct.availability == True,
            )
        ).all()

        # Get provider info
        providers_data = []
        for pp in provider_products:
            provider = session.exec(
                select(models.Provider).where(models.Provider.id == pp.provider_id)
            ).first()
            if provider:
                # Local images only; omit URL when file is missing (avoids catalog 404s)
                image_url = provider_product_image_url(provider.token, pp.image_filename)

                providers_data.append(
                    {
                        "provider_id": provider.id,
                        "provider_name": provider.name,
                        "provider_product_id": pp.id,
                        "price_cents": pp.price_cents,
                        "image_url": image_url,
                        "country": pp.country,
                        "region": pp.region,
                        "grape_variety": pp.grape_variety,
                        "volume_ml": pp.volume_ml,
                        "unit": pp.unit,
                        "detailed_description": pp.detailed_description,
                        "wine_style": pp.wine_style,
                        "vintage": pp.vintage,
                        "winery": pp.winery,
                        "aromas": pp.aromas,
                        "elaboration": pp.elaboration,
                    }
                )

        # Sort providers by price (lowest first)
        providers_data.sort(
            key=lambda x: x["price_cents"] if x["price_cents"] else float("inf")
        )

        # Get main image from first provider (if available)
        main_image_url = None
        if providers_data and providers_data[0].get("image_url"):
            main_image_url = providers_data[0]["image_url"]

        # Get origin (country/region) and detailed info from first provider - this is product-level info
        origin_country = None
        origin_region = None
        detailed_description = None
        wine_style = None
        vintage = None
        winery = None
        grape_variety = None
        aromas = None
        elaboration = None

        if providers_data:
            # Use first provider's data (most common case)
            origin_country = providers_data[0].get("country")
            origin_region = providers_data[0].get("region")
            detailed_description = providers_data[0].get("detailed_description")
            wine_style = providers_data[0].get("wine_style")
            vintage = providers_data[0].get("vintage")
            winery = providers_data[0].get("winery")
            grape_variety = providers_data[0].get("grape_variety")
            aromas = providers_data[0].get("aromas")
            elaboration = providers_data[0].get("elaboration")

        result.append(
            {
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "detailed_description": detailed_description,
                "category": item.category,
                "subcategory": item.subcategory,
                "barcode": item.barcode,
                "brand": item.brand,
                "image_url": main_image_url,
                "country": origin_country,
                "region": origin_region,
                "wine_style": wine_style,
                "vintage": vintage,
                "winery": winery,
                "grape_variety": grape_variety,
                "aromas": aromas,
                "elaboration": elaboration,
                "providers": providers_data,
                "min_price_cents": min(
                    [p["price_cents"] for p in providers_data if p["price_cents"]],
                    default=None,
                ),
                "max_price_cents": max(
                    [p["price_cents"] for p in providers_data if p["price_cents"]],
                    default=None,
                ),
            }
        )

    return JSONResponse(content=result)


@app.get("/catalog/categories")
async def get_catalog_categories(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get categories and subcategories: catalog + tenant custom + product-derived."""
    from .tenant_subcategories import tenant_categories_for_ui

    return JSONResponse(
        content=tenant_categories_for_ui(session, current_user.tenant_id)
    )


@app.get("/catalog/{catalog_id}")
async def get_catalog_item(
    request: Request,
    response: Response,
    catalog_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get a specific catalog item with price comparison."""
    catalog_item = session.exec(
        select(models.ProductCatalog).where(models.ProductCatalog.id == catalog_id)
    ).first()

    if not catalog_item:
        raise HTTPException(status_code=404, detail="Catalog item not found")

    # Get all provider products
    provider_products = session.exec(
        select(models.ProviderProduct).where(
            models.ProviderProduct.catalog_id == catalog_id,
            models.ProviderProduct.availability == True,
        )
    ).all()

    providers_data = []
    for pp in provider_products:
        provider = session.exec(
            select(models.Provider).where(models.Provider.id == pp.provider_id)
        ).first()
        if provider:
            # Local images only; omit URL when file is missing (avoids catalog 404s)
            image_url = provider_product_image_url(provider.token, pp.image_filename)

            providers_data.append(
                {
                    "provider_id": provider.id,
                    "provider_name": provider.name,
                    "price_cents": pp.price_cents,
                    "image_url": image_url,
                    "country": pp.country,
                    "region": pp.region,
                    "grape_variety": pp.grape_variety,
                    "volume_ml": pp.volume_ml,
                    "unit": pp.unit,
                }
            )

    providers_data.sort(
        key=lambda x: x["price_cents"] if x["price_cents"] else float("inf")
    )

    # Get main image from first provider (if available)
    main_image_url = None
    if providers_data and providers_data[0].get("image_url"):
        main_image_url = providers_data[0]["image_url"]

    # Get origin (country/region) and detailed info from first provider - this is product-level info
    origin_country = None
    origin_region = None
    detailed_description = None
    wine_style = None
    vintage = None
    winery = None
    grape_variety = None
    aromas = None
    elaboration = None

    if providers_data:
        origin_country = providers_data[0].get("country")
        origin_region = providers_data[0].get("region")
        detailed_description = providers_data[0].get("detailed_description")
        wine_style = providers_data[0].get("wine_style")
        vintage = providers_data[0].get("vintage")
        winery = providers_data[0].get("winery")
        grape_variety = providers_data[0].get("grape_variety")
        aromas = providers_data[0].get("aromas")
        elaboration = providers_data[0].get("elaboration")

    payload = {
        "id": catalog_item.id,
        "name": catalog_item.name,
        "description": catalog_item.description,
        "detailed_description": detailed_description,
        "category": catalog_item.category,
        "subcategory": catalog_item.subcategory,
        "barcode": catalog_item.barcode,
        "brand": catalog_item.brand,
        "image_url": main_image_url,
        "country": origin_country,
        "region": origin_region,
        "wine_style": wine_style,
        "vintage": vintage,
        "winery": winery,
        "grape_variety": grape_variety,
        "aromas": aromas,
        "elaboration": elaboration,
        "providers": providers_data,
        "min_price_cents": min(
            [p["price_cents"] for p in providers_data if p["price_cents"]], default=None
        ),
        "max_price_cents": max(
            [p["price_cents"] for p in providers_data if p["price_cents"]], default=None
        ),
    }
    return JSONResponse(content=payload)


# ============ PROVIDER PRODUCTS ============


@app.get("/providers/{provider_id}/products")
def list_provider_products(
    provider_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_READ))],
    session: Session = Depends(get_session),
) -> list[models.ProviderProduct]:
    """List all products from a specific provider (global or owned by current tenant)."""
    provider = session.exec(
        select(models.Provider).where(models.Provider.id == provider_id)
    ).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider.tenant_id is not None and provider.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Provider not found")

    return session.exec(
        select(models.ProviderProduct)
        .where(models.ProviderProduct.provider_id == provider_id)
        .order_by(models.ProviderProduct.name)
    ).all()


@app.post("/providers/{provider_id}/products")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_provider_product_for_tenant(
    request: Request,
    provider_id: int,
    body: models.ProviderProductCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.CATALOG_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Create a product on a tenant-owned (personal) provider. Only allowed when provider.tenant_id == current tenant."""
    provider = session.exec(
        select(models.Provider).where(models.Provider.id == provider_id)
    ).first()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider.tenant_id is None or provider.tenant_id != current_user.tenant_id:
        raise HTTPException(
            status_code=403,
            detail="You can only add products to providers you created",
        )
    try:
        catalog_id = body.catalog_id
        if catalog_id is not None:
            catalog_item = session.get(models.ProductCatalog, catalog_id)
            if not catalog_item:
                raise HTTPException(status_code=404, detail="Catalog item not found")
            name = body.name or catalog_item.name
        else:
            normalized = _catalog_normalized_name(body.name)
            existing = session.exec(
                select(models.ProductCatalog).where(
                    models.ProductCatalog.normalized_name == normalized
                )
            ).first()
            if existing:
                catalog_item = existing
                name = body.name or catalog_item.name
            else:
                catalog_item = models.ProductCatalog(
                    name=body.name,
                    normalized_name=normalized,
                    category=body.category,
                    subcategory=body.subcategory,
                    description=body.description,
                    brand=body.brand,
                    barcode=body.barcode,
                )
                session.add(catalog_item)
                session.commit()
                session.refresh(catalog_item)
                name = body.name
            catalog_id = catalog_item.id
        external_id = body.external_id or f"pp-{provider.id}-{uuid4().hex[:12]}"
        pp = models.ProviderProduct(
            catalog_id=catalog_id,
            provider_id=provider.id,
            external_id=external_id,
            name=name,
            price_cents=body.price_cents,
            availability=body.availability,
            country=body.country,
            region=body.region,
            grape_variety=body.grape_variety,
            volume_ml=body.volume_ml,
            unit=body.unit,
            detailed_description=body.detailed_description,
            wine_style=body.wine_style,
            vintage=body.vintage,
            winery=body.winery,
            aromas=body.aromas,
            elaboration=body.elaboration,
        )
        session.add(pp)
        session.commit()
        session.refresh(pp)
        return pp.model_dump(mode="json")
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        session.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create product: {e!s}",
        ) from e


# ============ PROVIDER PORTAL (provider-scoped auth) ============


def _catalog_normalized_name(name: str) -> str:
    """Normalize product name for catalog matching."""
    return " ".join(name.lower().strip().split())


@app.get("/provider/me")
def provider_me(
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Return current provider info (for provider portal)."""
    _user, provider = current
    return {
        "id": provider.id,
        "name": provider.name,
        "token": provider.token,
        "url": provider.url,
        "is_active": provider.is_active,
        "full_company_name": provider.full_company_name,
        "address": provider.address,
        "tax_number": provider.tax_number,
        "phone": provider.phone,
        "email": provider.email,
        "bank_iban": provider.bank_iban,
        "bank_bic": provider.bank_bic,
        "bank_name": provider.bank_name,
        "bank_account_holder": provider.bank_account_holder,
    }


@app.put("/provider/me")
def provider_update_me(
    body: models.ProviderUpdate,
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Update current provider company/contact details."""
    _user, provider = current
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(provider, k, v)
    session.add(provider)
    session.commit()
    session.refresh(provider)
    return {
        "id": provider.id,
        "name": provider.name,
        "token": provider.token,
        "url": provider.url,
        "is_active": provider.is_active,
        "full_company_name": provider.full_company_name,
        "address": provider.address,
        "tax_number": provider.tax_number,
        "phone": provider.phone,
        "email": provider.email,
        "bank_iban": provider.bank_iban,
        "bank_bic": provider.bank_bic,
        "bank_name": provider.bank_name,
        "bank_account_holder": provider.bank_account_holder,
    }


# ============ COURIER PORTAL (courier-scoped auth) ============


@app.get("/courier/me")
def courier_me(
    current_user: Annotated[models.User, Depends(security.get_current_courier_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Return current courier profile and tenant context."""
    tenant = session.get(models.Tenant, current_user.tenant_id) if current_user.tenant_id else None
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role.value,
        "tenant_id": current_user.tenant_id,
        "tenant_name": tenant.name if tenant else None,
    }


def _courier_active_order_items(items: list[models.OrderItem]) -> list[models.OrderItem]:
    return [
        item
        for item in items
        if not item.removed_by_customer
        and item.removed_by_user_id is None
        and item.status != models.OrderItemStatus.cancelled
    ]


def _courier_item_summary(items: list[models.OrderItem]) -> str:
    active = _courier_active_order_items(items)
    return ", ".join(f"{item.quantity}× {item.product_name}" for item in active)


def _courier_effective_order_status(
    order: models.Order, all_items: list[models.OrderItem]
) -> models.OrderStatus:
    # Preserve terminal and courier-in-transit statuses; otherwise derive from items.
    if order.status in (
        models.OrderStatus.paid,
        models.OrderStatus.cancelled,
        models.OrderStatus.out_for_delivery,
    ):
        return order.status
    return compute_order_status_from_items(all_items)


_COURIER_OPEN_STATUSES = frozenset(
    {
        models.OrderStatus.pending,
        models.OrderStatus.preparing,
        models.OrderStatus.ready,
        models.OrderStatus.out_for_delivery,
        models.OrderStatus.partially_delivered,
    }
)


def _courier_allowed_actions(
    order: models.Order,
    *,
    courier_user_id: int,
    status: models.OrderStatus,
) -> list[str]:
    """Which courier mutations the current courier may run on this order."""
    if status not in _COURIER_OPEN_STATUSES:
        return []
    assigned = getattr(order, "courier_user_id", None)
    if assigned is None:
        return [models.CourierOrderActionType.accept.value]
    if assigned != courier_user_id:
        return []
    actions: list[str] = []
    # Decline assignment only before leaving the restaurant.
    if status != models.OrderStatus.out_for_delivery:
        actions.append(models.CourierOrderActionType.reject.value)
    if status == models.OrderStatus.ready:
        actions.append(models.CourierOrderActionType.picked_up.value)
    if status in (models.OrderStatus.ready, models.OrderStatus.out_for_delivery):
        actions.append(models.CourierOrderActionType.delivered.value)
    return actions


def _courier_load_delivery_order(
    session: Session, tenant_id: int, order_id: int
) -> models.Order | None:
    return session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == tenant_id,
            models.Order.deleted_at.is_(None),
            or_(
                models.Order.delivery_integration_id.is_not(None),
                models.Order.order_channel == models.OrderChannel.satisfecho_delivery,
            ),
        )
    ).first()


def _courier_pickup_context(
    session: Session, tenant_id: int
) -> tuple[str | None, str | None, float | None, float | None]:
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        return None, None, None, None
    lat = float(tenant.latitude) if tenant.latitude is not None else None
    lon = float(tenant.longitude) if tenant.longitude is not None else None
    return tenant.name, tenant.address, lat, lon


def _courier_order_base_query(tenant_id: int):
    """Marketplace (integration) or first-party Satisfecho Delivery orders."""
    return (
        select(models.Order)
        .where(
            models.Order.tenant_id == tenant_id,
            models.Order.deleted_at.is_(None),
            or_(
                models.Order.delivery_integration_id.is_not(None),
                models.Order.order_channel == models.OrderChannel.satisfecho_delivery,
            ),
        )
        .order_by(models.Order.created_at.desc())
    )


def _order_channel_value(order: models.Order) -> str:
    ch = getattr(order, "order_channel", None)
    if ch is None:
        if getattr(order, "delivery_integration_id", None):
            return models.OrderChannel.marketplace.value
        return models.OrderChannel.table.value
    return ch.value if hasattr(ch, "value") else str(ch)


def _serialize_courier_order_summary(
    session: Session,
    order: models.Order,
    *,
    pickup_name: str | None,
    pickup_address: str | None,
    pickup_latitude: float | None = None,
    pickup_longitude: float | None = None,
    courier_user_id: int | None = None,
) -> dict:
    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    active_items = _courier_active_order_items(all_items)
    if not active_items:
        return {}
    status = _courier_effective_order_status(order, all_items)
    total_cents = order_pay_svc.order_due_cents(session, order, include_tip=True)
    d_lat = getattr(order, "delivery_latitude", None)
    d_lon = getattr(order, "delivery_longitude", None)
    row = {
        "id": order.id,
        "status": status.value,
        "customer_name": order.customer_name,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "item_summary": _courier_item_summary(all_items),
        "pickup_name": pickup_name,
        "pickup_address": pickup_address,
        "pickup_latitude": pickup_latitude,
        "pickup_longitude": pickup_longitude,
        "delivery_address": getattr(order, "delivery_address", None),
        "delivery_latitude": float(d_lat) if d_lat is not None else None,
        "delivery_longitude": float(d_lon) if d_lon is not None else None,
        "customer_phone": getattr(order, "customer_phone", None),
        "courier_user_id": getattr(order, "courier_user_id", None),
        "order_channel": _order_channel_value(order),
        "total_cents": total_cents,
    }
    if courier_user_id is not None:
        row["allowed_actions"] = _courier_allowed_actions(
            order, courier_user_id=courier_user_id, status=status
        )
    return row


def _serialize_courier_order_detail(
    session: Session,
    order: models.Order,
    *,
    pickup_name: str | None,
    pickup_address: str | None,
    pickup_latitude: float | None = None,
    pickup_longitude: float | None = None,
    courier_user_id: int | None = None,
) -> dict:
    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    active_items = _courier_active_order_items(all_items)
    if not active_items:
        return {}
    status = _courier_effective_order_status(order, all_items)
    total_cents = order_pay_svc.order_due_cents(session, order, include_tip=True)
    items_json = [
        {
            "product_name": item.product_name,
            "quantity": item.quantity,
            "notes": item.notes,
            "customization_summary": getattr(item, "customization_summary", None),
        }
        for item in active_items
    ]
    d_lat = getattr(order, "delivery_latitude", None)
    d_lon = getattr(order, "delivery_longitude", None)
    detail = {
        "id": order.id,
        "status": status.value,
        "customer_name": order.customer_name,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "item_summary": _courier_item_summary(all_items),
        "pickup_name": pickup_name,
        "pickup_address": pickup_address,
        "pickup_latitude": pickup_latitude,
        "pickup_longitude": pickup_longitude,
        "delivery_notes": order.notes,
        "delivery_address": getattr(order, "delivery_address", None),
        "delivery_latitude": float(d_lat) if d_lat is not None else None,
        "delivery_longitude": float(d_lon) if d_lon is not None else None,
        "customer_phone": getattr(order, "customer_phone", None),
        "order_channel": _order_channel_value(order),
        "courier_user_id": getattr(order, "courier_user_id", None),
        "external_order_ref": order.external_order_ref,
        "total_cents": total_cents,
        "items": items_json,
    }
    if courier_user_id is not None:
        detail["allowed_actions"] = _courier_allowed_actions(
            order, courier_user_id=courier_user_id, status=status
        )
    return detail


@app.get("/courier/orders")
def courier_list_orders(
    current_user: Annotated[models.User, Depends(security.get_current_courier_user)],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List delivery orders for the courier's tenant.

    Includes assignment fields (`courier_user_id`, address, phone, totals) so the
    courier UI can split Available / Mine / Completed. Tenant-scoped only.
    """
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    pickup_name, pickup_address, pickup_lat, pickup_lon = _courier_pickup_context(
        session, tenant_id
    )
    orders = session.exec(_courier_order_base_query(tenant_id)).all()
    result: list[dict] = []
    for order in orders:
        row = _serialize_courier_order_summary(
            session,
            order,
            pickup_name=pickup_name,
            pickup_address=pickup_address,
            pickup_latitude=pickup_lat,
            pickup_longitude=pickup_lon,
            courier_user_id=current_user.id,
        )
        if row:
            result.append(row)
    return result


@app.get("/courier/orders/{order_id}")
def courier_get_order(
    order_id: int,
    current_user: Annotated[models.User, Depends(security.get_current_courier_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Return one delivery order for the courier's tenant."""
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    order = _courier_load_delivery_order(session, tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    pickup_name, pickup_address, pickup_lat, pickup_lon = _courier_pickup_context(
        session, tenant_id
    )
    detail = _serialize_courier_order_detail(
        session,
        order,
        pickup_name=pickup_name,
        pickup_address=pickup_address,
        pickup_latitude=pickup_lat,
        pickup_longitude=pickup_lon,
        courier_user_id=current_user.id,
    )
    if not detail:
        raise HTTPException(status_code=404, detail="Order not found")
    return detail


@app.post("/courier/orders/{order_id}/actions")
def courier_order_action(
    order_id: int,
    body: models.CourierOrderAction,
    current_user: Annotated[models.User, Depends(security.get_current_courier_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Courier fulfillment actions: accept, reject, picked_up, delivered.

    Updates Order / OrderItem consistently with kitchen semantics:
    - accept: claim unassigned open delivery (`courier_user_id`)
    - reject: clear own assignment before pickup
    - picked_up: ready → out_for_delivery (items stay ready)
    - delivered: mark active items delivered → order completed
    """
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    assert current_user.id is not None
    order = _courier_load_delivery_order(session, tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    active_items = _courier_active_order_items(all_items)
    if not active_items:
        raise HTTPException(status_code=404, detail="Order not found")

    status = _courier_effective_order_status(order, all_items)
    allowed = _courier_allowed_actions(
        order, courier_user_id=current_user.id, status=status
    )
    action = body.action.value if hasattr(body.action, "value") else str(body.action)
    if action not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Action '{action}' not allowed for this order (status={status.value})",
        )

    now = datetime.now(timezone.utc)
    if action == models.CourierOrderActionType.accept.value:
        order.courier_user_id = current_user.id
    elif action == models.CourierOrderActionType.reject.value:
        order.courier_user_id = None
    elif action == models.CourierOrderActionType.picked_up.value:
        order.status = models.OrderStatus.out_for_delivery
    elif action == models.CourierOrderActionType.delivered.value:
        for item in active_items:
            if item.status != models.OrderItemStatus.delivered:
                item.status = models.OrderItemStatus.delivered
                item.status_updated_at = now
                item.delivered_by_user_id = current_user.id
                session.add(item)
        order.status = compute_order_status_from_items(list(all_items))

    session.add(order)
    session.commit()
    session.refresh(order)

    publish_order_update(
        tenant_id,
        {
            "type": "courier_action",
            "order_id": order.id,
            "action": action,
            "status": order.status.value,
            "courier_user_id": order.courier_user_id,
            "table_name": "Satisfecho Delivery"
            if _order_channel_value(order) == models.OrderChannel.satisfecho_delivery.value
            else "Delivery",
        },
        table_id=order.table_id,
    )

    pickup_name, pickup_address, pickup_lat, pickup_lon = _courier_pickup_context(
        session, tenant_id
    )
    detail = _serialize_courier_order_detail(
        session,
        order,
        pickup_name=pickup_name,
        pickup_address=pickup_address,
        pickup_latitude=pickup_lat,
        pickup_longitude=pickup_lon,
        courier_user_id=current_user.id,
    )
    if not detail:
        raise HTTPException(status_code=404, detail="Order not found")
    return detail


@app.get("/provider/catalog")
def provider_list_catalog(
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
    search: str | None = None,
) -> list[dict]:
    """List catalog items (id, name, category) for linking provider products."""
    _user, _provider = current
    query = select(models.ProductCatalog).order_by(models.ProductCatalog.name)
    if search:
        term = f"%{search.lower()}%"
        query = query.where(models.ProductCatalog.name.ilike(term))
    items = session.exec(query.limit(200)).all()
    return [{"id": c.id, "name": c.name, "category": c.category, "subcategory": c.subcategory} for c in items]


@app.get("/provider/products")
def provider_list_products(
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List all products for the current provider."""
    _user, provider = current
    products = session.exec(
        select(models.ProviderProduct)
        .where(models.ProviderProduct.provider_id == provider.id)
        .order_by(models.ProviderProduct.name)
    ).all()
    result = []
    for pp in products:
        catalog_item = session.get(models.ProductCatalog, pp.catalog_id)
        image_url = provider_product_image_url(provider.token, pp.image_filename)
        result.append(
            {
                "id": pp.id,
                "catalog_id": pp.catalog_id,
                "catalog_name": catalog_item.name if catalog_item else None,
                "name": pp.name,
                "price_cents": pp.price_cents,
                "availability": pp.availability,
                "image_url": image_url,
                "external_id": pp.external_id,
                "country": pp.country,
                "region": pp.region,
                "volume_ml": pp.volume_ml,
                "unit": pp.unit,
                "detailed_description": pp.detailed_description,
                "grape_variety": pp.grape_variety,
                "wine_style": pp.wine_style,
                "vintage": pp.vintage,
                "winery": pp.winery,
                "aromas": pp.aromas,
                "elaboration": pp.elaboration,
            }
        )
    return result


@app.post("/provider/products")
def provider_create_product(
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    body: models.ProviderProductCreate,
    session: Session = Depends(get_session),
) -> dict:
    """Create a provider product; create new catalog item if catalog_id not provided."""
    _user, provider = current
    try:
        catalog_id = body.catalog_id
        if catalog_id is not None:
            catalog_item = session.get(models.ProductCatalog, catalog_id)
            if not catalog_item:
                raise HTTPException(status_code=404, detail="Catalog item not found")
            name = body.name or catalog_item.name
        else:
            # Create new catalog item
            normalized = _catalog_normalized_name(body.name)
            existing = session.exec(
                select(models.ProductCatalog).where(
                    models.ProductCatalog.normalized_name == normalized
                )
            ).first()
            if existing:
                catalog_item = existing
                name = body.name or catalog_item.name
            else:
                catalog_item = models.ProductCatalog(
                    name=body.name,
                    normalized_name=normalized,
                    category=body.category,
                    subcategory=body.subcategory,
                    description=body.description,
                    brand=body.brand,
                    barcode=body.barcode,
                )
                session.add(catalog_item)
                session.commit()
                session.refresh(catalog_item)
                name = body.name
            catalog_id = catalog_item.id
        external_id = body.external_id or f"pp-{provider.id}-{uuid4().hex[:12]}"
        pp = models.ProviderProduct(
            catalog_id=catalog_id,
            provider_id=provider.id,
            external_id=external_id,
            name=name,
            price_cents=body.price_cents,
            availability=body.availability,
            country=body.country,
            region=body.region,
            grape_variety=body.grape_variety,
            volume_ml=body.volume_ml,
            unit=body.unit,
            detailed_description=body.detailed_description,
            wine_style=body.wine_style,
            vintage=body.vintage,
            winery=body.winery,
            aromas=body.aromas,
            elaboration=body.elaboration,
        )
        session.add(pp)
        session.commit()
        session.refresh(pp)
        return pp.model_dump(mode="json")
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        session.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create product: {e!s}",
        ) from e


@app.put("/provider/products/{product_id}")
def provider_update_product(
    product_id: int,
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    body: models.ProviderProductUpdate,
    session: Session = Depends(get_session),
) -> models.ProviderProduct:
    """Update a provider product (own products only)."""
    _user, provider = current
    pp = session.exec(
        select(models.ProviderProduct).where(
            models.ProviderProduct.id == product_id,
            models.ProviderProduct.provider_id == provider.id,
        )
    ).first()
    if not pp:
        raise HTTPException(status_code=404, detail="Product not found")
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(pp, k, v)
    session.add(pp)
    session.commit()
    session.refresh(pp)
    return pp


@app.delete("/provider/products/{product_id}")
def provider_delete_product(
    product_id: int,
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a provider product (own products only)."""
    _user, provider = current
    pp = session.exec(
        select(models.ProviderProduct).where(
            models.ProviderProduct.id == product_id,
            models.ProviderProduct.provider_id == provider.id,
        )
    ).first()
    if not pp:
        raise HTTPException(status_code=404, detail="Product not found")
    session.delete(pp)
    session.commit()
    return {"status": "deleted", "id": product_id}


@app.post("/provider/products/{product_id}/image")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_upload_per_hour', 10)}/hour",
    key_func=_rate_limit_key_user,
)
async def provider_upload_product_image(
    request: Request,
    product_id: int,
    current: Annotated[
        tuple[models.User, models.Provider],
        Depends(security.get_current_provider_user),
    ],
    file: Annotated[UploadFile, File()],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Upload image for a provider product."""
    _user, provider = current
    pp = session.exec(
        select(models.ProviderProduct).where(
            models.ProviderProduct.id == product_id,
            models.ProviderProduct.provider_id == provider.id,
        )
    ).first()
    if not pp:
        raise HTTPException(status_code=404, detail="Product not found")
    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {MAX_IMAGE_SIZE // (1024 * 1024)}MB",
        )
    content_type = _resolve_raster_image_content_type(file, contents)
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(sorted(ALLOWED_IMAGE_TYPES))}",
        )
    contents = optimize_image(contents, content_type)
    provider_dir = UPLOADS_DIR / "providers" / provider.token / "products"
    provider_dir.mkdir(parents=True, exist_ok=True)
    if pp.image_filename:
        old_path = provider_dir / pp.image_filename
        if old_path.exists():
            old_path.unlink()
    ext = Path(file.filename or "image.jpg").suffix.lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".avif"]:
        ext = ".jpg"
    new_filename = f"{uuid4()}{ext}"
    (provider_dir / new_filename).write_bytes(contents)
    pp.image_filename = new_filename
    session.add(pp)
    session.commit()
    session.refresh(pp)
    image_url = f"/uploads/providers/{provider.token}/products/{pp.image_filename}"
    return JSONResponse(
        content={
            "id": pp.id,
            "image_filename": pp.image_filename,
            "image_url": image_url,
        },
        status_code=status.HTTP_200_OK,
    )


# ============ TENANT PRODUCTS ============


@app.get("/tenant-products")
def list_tenant_products(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_READ))],
    session: Session = Depends(get_session),
    active_only: bool = True,
) -> list[dict]:
    """List products selected by the tenant (restaurant). Includes group-shared catalog when enabled."""
    product_tenant_ids = rg.accessible_product_tenant_ids(session, current_user.tenant_id)
    query = select(models.TenantProduct).where(
        models.TenantProduct.tenant_id.in_(product_tenant_ids)
    )

    if active_only:
        query = query.where(models.TenantProduct.is_active == True)

    tenant_products = session.exec(query.order_by(models.TenantProduct.name)).all()

    result = []
    for tp in tenant_products:
        # Get catalog item info
        catalog_item = session.exec(
            select(models.ProductCatalog).where(
                models.ProductCatalog.id == tp.catalog_id
            )
        ).first()

        # Get provider product info if linked
        provider_info = None
        if tp.provider_product_id:
            provider_product = session.exec(
                select(models.ProviderProduct).where(
                    models.ProviderProduct.id == tp.provider_product_id
                )
            ).first()
            if provider_product:
                provider = session.exec(
                    select(models.Provider).where(
                        models.Provider.id == provider_product.provider_id
                    )
                ).first()
                if provider:
                    provider_info = {
                        "provider_id": provider.id,
                        "provider_name": provider.name,
                        "provider_price_cents": provider_product.price_cents,
                    }

        result.append(
            {
                "id": tp.id,
                "name": tp.name,
                "price_cents": tp.price_cents,
                "image_filename": tp.image_filename,
                "ingredients": tp.ingredients,
                "is_active": tp.is_active,
                "catalog_id": tp.catalog_id,
                "catalog_name": catalog_item.name if catalog_item else None,
                "provider_info": provider_info,
                "product_id": tp.product_id,  # For backward compatibility
                "available_from": tp.available_from.isoformat() if tp.available_from else None,
                "available_until": tp.available_until.isoformat() if tp.available_until else None,
                "tenant_id": tp.tenant_id,
                "is_shared": tp.tenant_id != current_user.tenant_id,
            }
        )

    return JSONResponse(content=result)


@app.post("/tenant-products")
def create_tenant_product(
    product_data: models.TenantProductCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> models.TenantProduct:
    """Add a product from catalog to tenant's menu.

    This creates BOTH:
    1. A Product entry (shows on /products page)
    2. A TenantProduct entry (links to catalog for metadata)
    """
    # Get catalog item
    catalog_item = session.exec(
        select(models.ProductCatalog).where(
            models.ProductCatalog.id == product_data.catalog_id
        )
    ).first()
    if not catalog_item:
        raise HTTPException(status_code=404, detail="Catalog item not found")

    # Get provider product for additional info if specified
    provider_product = None
    if product_data.provider_product_id:
        provider_product = session.exec(
            select(models.ProviderProduct).where(
                models.ProviderProduct.id == product_data.provider_product_id,
                models.ProviderProduct.catalog_id == product_data.catalog_id,
            )
        ).first()
        if not provider_product:
            raise HTTPException(
                status_code=404,
                detail="Provider product not found or doesn't match catalog",
            )

    # Use catalog name if name not provided
    product_name = product_data.name or catalog_item.name

    # Determine price
    price_cents = product_data.price_cents
    if price_cents is None and provider_product:
        price_cents = provider_product.price_cents
    if price_cents is None:
        raise HTTPException(status_code=400, detail="Price is required")
    # Cost: optional; default from provider price when adding from catalog
    cost_cents = product_data.cost_cents
    if cost_cents is None and provider_product and provider_product.price_cents is not None:
        cost_cents = provider_product.price_cents

    # Determine category and subcategory from catalog
    category = catalog_item.category
    subcategory = catalog_item.subcategory

    # Get image from provider product if available (only when file exists on disk)
    image_filename = None
    if provider_product and provider_product.image_filename:
        provider = session.exec(
            select(models.Provider).where(
                models.Provider.id == provider_product.provider_id
            )
        ).first()
        if provider:
            image_filename = provider_product_stored_image_path(
                provider.token, provider_product.image_filename
            )

    # 1. Create the actual Product (shows on /products page)
    product = models.Product(
        tenant_id=current_user.tenant_id,
        name=product_name,
        price_cents=price_cents,
        cost_cents=cost_cents,
        description=catalog_item.description,
        image_filename=image_filename,
        category=category,
        subcategory=subcategory,
        available_from=product_data.available_from,
        available_until=product_data.available_until,
    )
    session.add(product)
    session.commit()
    session.refresh(product)

    # 2. Create TenantProduct (links to catalog for metadata tracking)
    tenant_product = models.TenantProduct(
        tenant_id=current_user.tenant_id,
        catalog_id=product_data.catalog_id,
        provider_product_id=product_data.provider_product_id,
        product_id=product.id,  # Link to the actual Product
        name=product_name,
        price_cents=price_cents,
        cost_cents=cost_cents,
        available_from=product_data.available_from,
        available_until=product_data.available_until,
    )

    session.add(tenant_product)
    session.commit()
    session.refresh(tenant_product)

    # 3. Create or find inventory Supplier from Provider (if provider selected)
    inventory_supplier_id = None
    if provider_product:
        provider = session.exec(
            select(models.Provider).where(
                models.Provider.id == provider_product.provider_id
            )
        ).first()
        if provider:
            # Check if Supplier already exists for this provider+tenant
            existing_supplier = session.exec(
                select(inventory_models.Supplier).where(
                    inventory_models.Supplier.tenant_id == current_user.tenant_id,
                    inventory_models.Supplier.code == f"PROV-{provider.id}",
                    inventory_models.Supplier.is_deleted == False,
                )
            ).first()

            if existing_supplier:
                inventory_supplier_id = existing_supplier.id
            else:
                # Create new Supplier from Provider
                new_supplier = inventory_models.Supplier(
                    tenant_id=current_user.tenant_id,
                    name=provider.name,
                    code=f"PROV-{provider.id}",
                    notes=f"Auto-created from catalog provider: {provider.name}",
                )
                session.add(new_supplier)
                session.commit()
                session.refresh(new_supplier)
                inventory_supplier_id = new_supplier.id

    # 4. Create InventoryItem for this product (if inventory tracking enabled)
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()

    if tenant:
        # Generate SKU from catalog info
        sku_base = catalog_item.name[:20].upper().replace(" ", "-").replace(".", "")
        sku = f"CAT-{catalog_item.id}-{sku_base}"

        # Check if InventoryItem already exists (by SKU)
        existing_item = session.exec(
            select(inventory_models.InventoryItem).where(
                inventory_models.InventoryItem.tenant_id == current_user.tenant_id,
                inventory_models.InventoryItem.sku == sku,
                inventory_models.InventoryItem.is_deleted == False,
            )
        ).first()

        if not existing_item:
            # Map catalog category to inventory category
            inv_category = "other"
            if category:
                cat_lower = category.lower()
                if (
                    "wine" in cat_lower
                    or "beverage" in cat_lower
                    or "drink" in cat_lower
                ):
                    inv_category = "beverages"
                elif (
                    "food" in cat_lower or "main" in cat_lower or "starter" in cat_lower
                ):
                    inv_category = "ingredients"

            # Create InventoryItem
            inventory_item = inventory_models.InventoryItem(
                tenant_id=current_user.tenant_id,
                sku=sku,
                name=product_name,
                description=catalog_item.description,
                unit="piece",  # Default to piece for catalog items
                category=inv_category,
                reorder_level=5,  # Default reorder level
                reorder_quantity=10,  # Default reorder quantity
                default_supplier_id=inventory_supplier_id,
                current_quantity=0,  # Start with 0 stock
                average_cost_cents=provider_product.price_cents
                if provider_product and provider_product.price_cents
                else 0,
            )
            session.add(inventory_item)
            session.commit()

    return tenant_product


@app.put("/tenant-products/{tenant_product_id}")
def update_tenant_product(
    tenant_product_id: int,
    product_update: models.TenantProductUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> models.TenantProduct:
    """Update a tenant product."""
    tenant_product = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.id == tenant_product_id,
            models.TenantProduct.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not tenant_product:
        raise HTTPException(status_code=404, detail="Tenant product not found")

    partial = product_update.model_dump(exclude_unset=True)
    if product_update.name is not None:
        tenant_product.name = product_update.name
    # DB column is NOT NULL; explicit JSON null must not clear the selling price.
    if "price_cents" in partial and partial["price_cents"] is not None:
        tenant_product.price_cents = partial["price_cents"]
    if product_update.cost_cents is not None:
        tenant_product.cost_cents = product_update.cost_cents
    if product_update.is_active is not None:
        tenant_product.is_active = product_update.is_active
    if product_update.tax_id is not None:
        if product_update.tax_id:
            tax = session.get(models.Tax, product_update.tax_id)
            if not tax or tax.tenant_id != current_user.tenant_id:
                raise HTTPException(status_code=400, detail="Invalid tax")
        tenant_product.tax_id = product_update.tax_id or None
    if product_update.available_from is not None:
        tenant_product.available_from = product_update.available_from
    if product_update.available_until is not None:
        tenant_product.available_until = product_update.available_until

    session.add(tenant_product)
    session.commit()
    session.refresh(tenant_product)
    return tenant_product


@app.delete("/tenant-products/{tenant_product_id}")
def delete_tenant_product(
    tenant_product_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.PRODUCT_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a tenant product."""
    tenant_product = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.id == tenant_product_id,
            models.TenantProduct.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not tenant_product:
        raise HTTPException(status_code=404, detail="Tenant product not found")

    session.delete(tenant_product)
    session.commit()
    return {"status": "deleted", "id": tenant_product_id}


# ============ FLOORS ============


@app.get("/floors")
def list_floors(
    current_user: Annotated[models.User, Depends(require_permission(Permission.FLOOR_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List all floors for this tenant, including default waiter info."""
    floors = session.exec(
        select(models.Floor)
        .where(models.Floor.tenant_id == current_user.tenant_id)
        .order_by(models.Floor.sort_order, models.Floor.name)
    ).all()

    # Collect waiter IDs to resolve names in one query
    waiter_ids = {f.default_waiter_id for f in floors if f.default_waiter_id}
    waiter_map: dict[int, str] = {}
    if waiter_ids:
        waiters = session.exec(
            select(models.User).where(models.User.id.in_(waiter_ids))
        ).all()
        waiter_map = {w.id: (w.full_name or w.email) for w in waiters}

    result = []
    for f in floors:
        d = f.model_dump()
        d["default_waiter_name"] = waiter_map.get(f.default_waiter_id) if f.default_waiter_id else None
        result.append(d)
    return result


@app.post("/floors")
def create_floor(
    floor_data: models.FloorCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.FLOOR_WRITE))],
    session: Session = Depends(get_session),
) -> models.Floor:
    """Create a new floor/zone."""
    # Auto-assign sort_order if not provided
    sort_order = floor_data.sort_order
    if sort_order is None:
        max_order = session.exec(
            select(models.Floor.sort_order)
            .where(models.Floor.tenant_id == current_user.tenant_id)
            .order_by(models.Floor.sort_order.desc())
        ).first()
        sort_order = (max_order or 0) + 1

    sz = (
        _parse_floor_seating_zone_for_write(floor_data.seating_zone)
        if floor_data.seating_zone is not None
        else "any"
    )
    surcharge_pct = 0
    if floor_data.surcharge_percent is not None:
        try:
            surcharge_pct = int(floor_data.surcharge_percent)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="surcharge_percent must be an integer 0-100")
        if surcharge_pct < 0 or surcharge_pct > 100:
            raise HTTPException(status_code=400, detail="surcharge_percent must be 0-100")
    decorations = (
        _normalize_floor_decorations_for_write(floor_data.decorations)
        if floor_data.decorations is not None
        else []
    )
    floor = models.Floor(
        name=floor_data.name,
        sort_order=sort_order,
        tenant_id=current_user.tenant_id,
        is_active=floor_data.is_active if floor_data.is_active is not None else True,
        seating_zone=sz,
        surcharge_percent=surcharge_pct,
        decorations=decorations,
    )
    session.add(floor)
    session.commit()
    session.refresh(floor)
    return floor


@app.put("/floors/{floor_id}")
def update_floor(
    floor_id: int,
    floor_update: models.FloorUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.FLOOR_WRITE))],
    session: Session = Depends(get_session),
) -> models.Floor:
    """Update a floor."""
    floor = session.exec(
        select(models.Floor).where(
            models.Floor.id == floor_id,
            models.Floor.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")

    if floor_update.name is not None:
        floor.name = floor_update.name
    if floor_update.sort_order is not None:
        floor.sort_order = floor_update.sort_order
    if floor_update.default_waiter_id is not None:
        if floor_update.default_waiter_id == 0:
            floor.default_waiter_id = None
        else:
            waiter = session.exec(
                select(models.User).where(
                    models.User.id == floor_update.default_waiter_id,
                    models.User.tenant_id == current_user.tenant_id,
                    models.User.role == models.UserRole.waiter,
                )
            ).first()
            if not waiter:
                raise HTTPException(status_code=400, detail="Waiter not found")
            floor.default_waiter_id = waiter.id
    if floor_update.is_active is not None:
        floor.is_active = floor_update.is_active
    if floor_update.seating_zone is not None:
        floor.seating_zone = _parse_floor_seating_zone_for_write(floor_update.seating_zone)
    if floor_update.surcharge_percent is not None:
        try:
            surcharge_pct = int(floor_update.surcharge_percent)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="surcharge_percent must be an integer 0-100")
        if surcharge_pct < 0 or surcharge_pct > 100:
            raise HTTPException(status_code=400, detail="surcharge_percent must be 0-100")
        floor.surcharge_percent = surcharge_pct
    if floor_update.decorations is not None:
        floor.decorations = _normalize_floor_decorations_for_write(floor_update.decorations)

    session.add(floor)
    session.commit()
    session.refresh(floor)
    return floor


@app.delete("/floors/{floor_id}")
def delete_floor(
    floor_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.FLOOR_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a floor. Tables on this floor will have floor_id set to null."""
    floor = session.exec(
        select(models.Floor).where(
            models.Floor.id == floor_id,
            models.Floor.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")

    # Explicit unlink: some DBs still have table_floor_id_fkey without ON DELETE SET NULL
    # (ADD COLUMN IF NOT EXISTS skipped the cascade when the column already existed).
    tables_on_floor = session.exec(
        select(models.Table).where(
            models.Table.floor_id == floor_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).all()
    for table in tables_on_floor:
        table.floor_id = None
        session.add(table)

    session.delete(floor)
    session.commit()
    return {"status": "deleted", "id": floor_id}


@app.put("/floors/{floor_id}/assign-waiter")
def assign_waiter_to_floor(
    floor_id: int,
    body: dict,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Assign a default waiter to a floor. Send waiter_id=null to unassign."""
    floor = session.exec(
        select(models.Floor).where(
            models.Floor.id == floor_id,
            models.Floor.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")

    waiter_id = body.get("waiter_id")
    if waiter_id is not None:
        waiter = session.exec(
            select(models.User).where(
                models.User.id == waiter_id,
                models.User.tenant_id == current_user.tenant_id,
                models.User.role == models.UserRole.waiter,
            )
        ).first()
        if not waiter:
            raise HTTPException(status_code=400, detail="Waiter not found or not a waiter role")
        floor.default_waiter_id = waiter.id
    else:
        floor.default_waiter_id = None

    session.add(floor)
    session.commit()
    session.refresh(floor)

    # Resolve waiter name for response
    waiter_name = None
    if floor.default_waiter_id:
        w = session.get(models.User, floor.default_waiter_id)
        waiter_name = w.full_name or w.email if w else None

    return {
        "floor_id": floor.id,
        "default_waiter_id": floor.default_waiter_id,
        "default_waiter_name": waiter_name,
    }


# ============ WORKING PLAN (SCHEDULE) ============

def _shift_to_dict(shift: models.Shift, user_name: str, user_role: str) -> dict:
    """Build shift response with user name and role."""
    return {
        "id": shift.id,
        "tenant_id": shift.tenant_id,
        "user_id": shift.user_id,
        "user_name": user_name,
        "user_role": user_role,
        "date": shift.shift_date.isoformat() if shift.shift_date else None,
        "start_time": shift.start_time.strftime("%H:%M") if shift.start_time else None,
        "end_time": shift.end_time.strftime("%H:%M") if shift.end_time else None,
        "label": shift.label,
        "created_at": shift.created_at.isoformat() if shift.created_at else None,
        "updated_at": shift.updated_at.isoformat() if shift.updated_at else None,
    }


def _mark_working_plan_updated(session: Session, tenant_id: int) -> None:
    """Set tenant.working_plan_updated_at so owner sees the '*' in nav."""
    tenant = session.get(models.Tenant, tenant_id)
    if tenant:
        tenant.working_plan_updated_at = datetime.now(timezone.utc)
        session.add(tenant)


def _mark_working_plan_seen_by_owner(session: Session, tenant_id: int) -> None:
    """Set tenant.working_plan_owner_seen_at when owner views the working plan."""
    tenant = session.get(models.Tenant, tenant_id)
    if tenant:
        tenant.working_plan_owner_seen_at = datetime.now(timezone.utc)
        session.add(tenant)


@app.get("/schedule/notification")
def schedule_notification(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Return whether the owner has unseen working plan updates (for '*' in nav). Only owners get has_updates."""
    if current_user.tenant_id is None or current_user.role != models.UserRole.owner:
        return {"has_updates": False}
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant or not tenant.working_plan_updated_at:
        return {"has_updates": False}
    if not tenant.working_plan_owner_seen_at:
        return {"has_updates": True}
    return {"has_updates": tenant.working_plan_updated_at > tenant.working_plan_owner_seen_at}


@app.get("/schedule")
def list_schedule(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD"),
    to_date: str = Query(..., description="End date YYYY-MM-DD"),
) -> list[dict]:
    """List shifts for the tenant in the given date range (inclusive)."""
    from datetime import datetime as dt_parse
    try:
        fd = dt_parse.strptime(from_date, "%Y-%m-%d").date()
        td = dt_parse.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    shifts = session.exec(
        select(models.Shift)
        .where(models.Shift.tenant_id == current_user.tenant_id)
        .where(models.Shift.shift_date >= fd)
        .where(models.Shift.shift_date <= td)
    ).all()
    user_ids = {s.user_id for s in shifts}
    user_map: dict[int, tuple[str, str]] = {}
    if user_ids:
        users = session.exec(
            select(models.User).where(models.User.id.in_(user_ids))
        ).all()
        for u in users:
            user_map[u.id] = (u.full_name or u.email or "", u.role.value if u.role else "")
    if current_user.role == models.UserRole.owner and current_user.tenant_id:
        _mark_working_plan_seen_by_owner(session, current_user.tenant_id)
        session.commit()
    return [_shift_to_dict(s, user_map.get(s.user_id, ("", ""))[0], user_map.get(s.user_id, ("", ""))[1]) for s in shifts]


_SCHEDULE_PLAN_USER_ROLES = frozenset(
    {
        models.UserRole.owner,
        models.UserRole.admin,
        models.UserRole.kitchen,
        models.UserRole.bartender,
        models.UserRole.waiter,
        models.UserRole.receptionist,
    }
)


def _require_schedule_shift_access(actor: models.User, shift_user_id: int) -> None:
    """Non-owner/admin callers may only write shifts assigned to themselves."""
    if can_manage_all_schedules(actor):
        return
    if shift_user_id != actor.id:
        raise HTTPException(status_code=403, detail="Permission denied")


@app.get("/schedule/export")
def export_schedule_month(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    user_id: int = Query(..., description="Scheduled worker (must belong to tenant)"),
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    lang: str | None = Query(None, description="UI language for column headers (e.g. en, de, es)"),
) -> StreamingResponse:
    """Export one worker's shifts for a calendar month as Excel. Dates/times match the schedule API (tenant calendar day + local times)."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    target = session.exec(
        select(models.User).where(
            models.User.id == user_id,
            models.User.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not target:
        raise HTTPException(status_code=400, detail="User not found")
    if target.role not in _SCHEDULE_PLAN_USER_ROLES:
        raise HTTPException(status_code=400, detail="User cannot be scheduled on the working plan")
    fd = date(year, month, 1)
    ld = date(year, month, monthrange(year, month)[1])
    shifts = session.exec(
        select(models.Shift)
        .where(models.Shift.tenant_id == current_user.tenant_id)
        .where(models.Shift.user_id == user_id)
        .where(models.Shift.shift_date >= fd)
        .where(models.Shift.shift_date <= ld)
        .order_by(models.Shift.shift_date.asc(), models.Shift.start_time.asc())
    ).all()
    L = schedule_export_labels(lang)
    try:
        from openpyxl import Workbook
    except ImportError:
        raise HTTPException(status_code=500, detail="Excel export requires openpyxl")
    wb = Workbook()
    ws = wb.active
    title_base = f"{L['sheet']} {year}-{month:02d}"
    ws.title = title_base[:31]
    worker_name = target.full_name or target.email or str(user_id)
    user_role = target.role.value if target.role else ""
    ws.append(
        [
            L["date"],
            L["start_time"],
            L["end_time"],
            L["label"],
            L["employee"],
            L["role"],
        ]
    )
    for s in shifts:
        ws.append(
            [
                s.shift_date.isoformat(),
                s.start_time.strftime("%H:%M") if s.start_time else "",
                s.end_time.strftime("%H:%M") if s.end_time else "",
                (s.label or ""),
                worker_name,
                user_role,
            ]
        )
    start_dt = datetime.combine(fd, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(ld, time.max, tzinfo=timezone.utc)
    tip_orders = session.exec(
        select(models.Order)
        .where(models.Order.tenant_id == current_user.tenant_id)
        .where(models.Order.tip_attributed_user_id == user_id)
        .where(models.Order.status == models.OrderStatus.paid)
        .where(models.Order.deleted_at.is_(None))
        .where(models.Order.paid_at >= start_dt)
        .where(models.Order.paid_at <= end_dt)
    ).all()
    tip_total = sum(int(o.tip_amount_cents or 0) for o in tip_orders)
    ws.append([])
    ws.append(
        [
            L["tips_month"],
            "",
            "",
            "",
            "",
            str(tip_total),
        ]
    )
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    fn = f"working-plan-{user_id}-{year}-{month:02d}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'},
    )


@app.get("/schedule/plan-users", response_model=list[models.UserResponse])
def list_schedule_plan_users(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
) -> list[models.UserResponse]:
    """Staff who may be assigned shifts (same role set as Excel export). Uses SCHEDULE_READ only so kitchen/bar/waiters can load the worker list without user:read."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    rows = session.exec(
        select(models.User).where(models.User.tenant_id == current_user.tenant_id)
    ).all()
    out: list[models.UserResponse] = []
    for u in rows:
        if u.role in _SCHEDULE_PLAN_USER_ROLES:
            out.append(
                models.UserResponse(
                    id=u.id,
                    email=u.email,
                    full_name=u.full_name,
                    role=u.role,
                    tenant_id=u.tenant_id,
                    provider_id=getattr(u, "provider_id", None),
                )
            )
    out.sort(key=lambda r: ((r.full_name or r.email or "").lower(), r.id))
    return out


def _shift_duration_minutes(start_t: time, end_t: time) -> int:
    sm = start_t.hour * 60 + start_t.minute
    em = end_t.hour * 60 + end_t.minute
    return max(0, em - sm)


def _format_hours_minutes_for_export(total_minutes: int) -> str:
    if total_minutes == 0:
        return "0"
    h, m = divmod(total_minutes, 60)
    if m:
        return f"{h}h {m}m"
    return f"{h}h"


def _format_hours_minutes_signed_for_export(total_minutes: int) -> str:
    if total_minutes == 0:
        return "0"
    sign = "+" if total_minutes > 0 else "−"
    return sign + _format_hours_minutes_for_export(abs(total_minutes))


def _schedule_planned_vs_actual_row_dicts(
    session: Session,
    tenant_id: int,
    fd: date,
    td: date,
    user_id_filter: int | None = None,
) -> list[dict]:
    """Planned shift minutes vs clocked net minutes per user per day (UTC day for actual)."""
    shifts = session.exec(
        select(models.Shift)
        .where(models.Shift.tenant_id == tenant_id)
        .where(models.Shift.shift_date >= fd)
        .where(models.Shift.shift_date <= td)
    ).all()
    start_utc = datetime.combine(fd, time.min, tzinfo=timezone.utc)
    end_exclusive = datetime.combine(td + timedelta(days=1), time.min, tzinfo=timezone.utc)
    q = (
        select(models.WorkSession)
        .where(models.WorkSession.tenant_id == tenant_id)
        .where(models.WorkSession.started_at >= start_utc)
        .where(models.WorkSession.started_at < end_exclusive)
    )
    rows_ws = session.exec(q).all()

    planned: dict[tuple[int, date], int] = {}
    actual: dict[tuple[int, date], int] = {}
    user_ids: set[int] = set()

    for s in shifts:
        key = (s.user_id, s.shift_date)
        planned[key] = planned.get(key, 0) + _shift_duration_minutes(s.start_time, s.end_time)
        user_ids.add(s.user_id)

    for ws in rows_ws:
        if ws.ended_at is None:
            continue
        nm = work_session_net_duration_minutes(ws, session)
        if nm is None:
            continue
        d = ws.started_at.date()
        key = (ws.user_id, d)
        actual[key] = actual.get(key, 0) + nm
        user_ids.add(ws.user_id)

    all_keys = set(planned.keys()) | set(actual.keys())
    names: dict[int, str] = {}
    if user_ids:
        users = session.exec(select(models.User).where(models.User.id.in_(user_ids))).all()
        for u in users:
            names[u.id] = u.full_name or u.email or ""

    out_rows: list[dict] = []
    for user_id, day in sorted(all_keys, key=lambda x: (x[1], x[0])):
        p = planned.get((user_id, day), 0)
        a = actual.get((user_id, day), 0)
        out_rows.append(
            {
                "user_id": user_id,
                "user_name": names.get(user_id, ""),
                "date": day.isoformat(),
                "planned_minutes": p,
                "actual_minutes": a,
                "variance_minutes": a - p,
            }
        )
    if user_id_filter is not None:
        out_rows = [r for r in out_rows if r["user_id"] == user_id_filter]
    return out_rows


def _week_start_monday(d: date) -> date:
    """Monday as first day of week (Python Monday=0)."""
    return d - timedelta(days=d.weekday())


@app.post("/schedule/copy-week")
def copy_schedule_week(
    body: models.ShiftWeekCopy,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Copy all planned shifts from one Mon–Sun week to another (e.g. repeat rota). Both week starts must be Mondays."""
    from datetime import datetime as dt_parse

    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    try:
        src = dt_parse.strptime(body.source_week_start, "%Y-%m-%d").date()
        tgt = dt_parse.strptime(body.target_week_start, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if src.weekday() != 0 or tgt.weekday() != 0:
        raise HTTPException(status_code=400, detail="source_week_start and target_week_start must be Mondays")
    if src == tgt:
        raise HTTPException(status_code=400, detail="Source and target week must differ")
    delta_days = (tgt - src).days
    src_end = src + timedelta(days=6)
    stmt = (
        select(models.Shift)
        .where(models.Shift.tenant_id == current_user.tenant_id)
        .where(models.Shift.shift_date >= src)
        .where(models.Shift.shift_date <= src_end)
    )
    if not can_manage_all_schedules(current_user):
        stmt = stmt.where(models.Shift.user_id == current_user.id)
    shifts = session.exec(stmt).all()
    created_count = 0
    skipped_existing_count = 0
    for s in shifts:
        new_date = s.shift_date + timedelta(days=delta_days)
        if body.skip_days_with_existing_shift:
            existing = session.exec(
                select(models.Shift)
                .where(models.Shift.tenant_id == current_user.tenant_id)
                .where(models.Shift.user_id == s.user_id)
                .where(models.Shift.shift_date == new_date)
                .limit(1)
            ).first()
            if existing is not None:
                skipped_existing_count += 1
                continue
        new_shift = models.Shift(
            tenant_id=current_user.tenant_id,
            user_id=s.user_id,
            shift_date=new_date,
            start_time=s.start_time,
            end_time=s.end_time,
            label=s.label,
        )
        session.add(new_shift)
        created_count += 1
    if created_count:
        _mark_working_plan_updated(session, current_user.tenant_id)
    session.commit()
    return {"created_count": created_count, "skipped_existing_count": skipped_existing_count}


@app.get("/schedule/planned-vs-actual")
def schedule_planned_vs_actual(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD"),
    to_date: str = Query(..., description="End date YYYY-MM-DD (inclusive)"),
    user_id: int | None = Query(None, description="If set, only this tenant user’s rows (same tenant)"),
) -> dict:
    """Compare planned shift minutes (working plan) to clocked net minutes (UTC day by started_at)."""
    try:
        fd = datetime.strptime(from_date, "%Y-%m-%d").date()
        td = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    if user_id is not None:
        target = session.exec(
            select(models.User).where(
                models.User.id == user_id,
                models.User.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not target:
            raise HTTPException(status_code=400, detail="User not found")
    if current_user.role == models.UserRole.owner and current_user.tenant_id:
        _mark_working_plan_seen_by_owner(session, current_user.tenant_id)
        session.commit()

    out_rows = _schedule_planned_vs_actual_row_dicts(session, current_user.tenant_id, fd, td, user_id)
    return {"rows": out_rows}


@app.get("/schedule/planned-vs-actual/export")
def export_schedule_planned_vs_actual(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD"),
    to_date: str = Query(..., description="End date YYYY-MM-DD (inclusive)"),
    user_id: int | None = Query(None, description="If set, only this tenant user’s rows (same tenant)"),
    lang: str | None = Query(None, description="UI language for column headers (e.g. en, de, es)"),
) -> StreamingResponse:
    """Export planned vs clocked table for the date range as Excel (.xlsx); columns match the working-plan UI."""
    try:
        fd = datetime.strptime(from_date, "%Y-%m-%d").date()
        td = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    if current_user.role == models.UserRole.owner and current_user.tenant_id:
        _mark_working_plan_seen_by_owner(session, current_user.tenant_id)
        session.commit()

    target: models.User | None = None
    if user_id is not None:
        target = session.exec(
            select(models.User).where(
                models.User.id == user_id,
                models.User.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not target:
            raise HTTPException(status_code=400, detail="User not found")

    raw_rows = _schedule_planned_vs_actual_row_dicts(session, current_user.tenant_id, fd, td, user_id)
    rows = [r for r in raw_rows if r["planned_minutes"] > 0 or r["actual_minutes"] > 0]

    L = planned_vs_export_labels(lang)
    totals_scope = L["scope_all"]
    if user_id is not None and target is not None:
        totals_scope = target.full_name or target.email or str(user_id)
    try:
        from openpyxl import Workbook
    except ImportError:
        raise HTTPException(status_code=500, detail="Excel export requires openpyxl")

    wb = Workbook()
    ws = wb.active
    title = f"{L['sheet']} {from_date}_{to_date}"
    ws.title = title[:31]
    ws.append([L["date"], L["staff"], L["planned"], L["clocked"], L["variance"]])
    total_p = 0
    total_a = 0
    for r in rows:
        total_p += int(r["planned_minutes"])
        total_a += int(r["actual_minutes"])
        ws.append(
            [
                r["date"],
                r["user_name"],
                _format_hours_minutes_for_export(int(r["planned_minutes"])),
                _format_hours_minutes_for_export(int(r["actual_minutes"])),
                _format_hours_minutes_signed_for_export(int(r["variance_minutes"])),
            ]
        )
    ws.append([])
    ws.append(
        [
            L["totals"],
            totals_scope,
            _format_hours_minutes_for_export(total_p),
            _format_hours_minutes_for_export(total_a),
            _format_hours_minutes_signed_for_export(total_a - total_p),
        ]
    )

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    fn = f"planned-vs-clocked-{from_date}-to-{to_date}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'},
    )


@app.get("/schedule/compliance-summary")
def schedule_compliance_summary(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD"),
    to_date: str = Query(..., description="End date YYYY-MM-DD (inclusive)"),
    max_weekly_minutes: int = Query(
        2400,
        ge=60,
        le=10080,
        description="Flag weekly planned total above this (default 40h)",
    ),
    min_rest_minutes: int = Query(
        660,
        ge=0,
        le=1440,
        description="Minimum gap between end of one shift and start of next (default 11h)",
    ),
    yearly_warn_minutes: int = Query(
        108000,
        ge=60,
        description="Warn when yearly planned minutes exceed this (default 1800h)",
    ),
) -> dict:
    """Heuristic compliance checks on planned shifts: weekly load, rest between shifts, yearly threshold."""
    try:
        fd = datetime.strptime(from_date, "%Y-%m-%d").date()
        td = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    if current_user.role == models.UserRole.owner and current_user.tenant_id:
        _mark_working_plan_seen_by_owner(session, current_user.tenant_id)
        session.commit()

    shifts = session.exec(
        select(models.Shift)
        .where(models.Shift.tenant_id == current_user.tenant_id)
        .where(models.Shift.shift_date >= fd)
        .where(models.Shift.shift_date <= td)
    ).all()
    warnings: list[dict] = []

    # Weekly planned totals per user per ISO week (Monday start)
    weekly: dict[tuple[int, date], int] = {}
    for s in shifts:
        wk = _week_start_monday(s.shift_date)
        key = (s.user_id, wk)
        weekly[key] = weekly.get(key, 0) + _shift_duration_minutes(s.start_time, s.end_time)

    user_ids = {s.user_id for s in shifts}
    names: dict[int, str] = {}
    if user_ids:
        users = session.exec(select(models.User).where(models.User.id.in_(user_ids))).all()
        for u in users:
            names[u.id] = u.full_name or u.email or ""

    for (uid, wk), minutes in weekly.items():
        if minutes > max_weekly_minutes:
            warnings.append(
                {
                    "code": "weekly_planned_over_limit",
                    "user_id": uid,
                    "user_name": names.get(uid, ""),
                    "week_start": wk.isoformat(),
                    "planned_minutes": minutes,
                    "limit_minutes": max_weekly_minutes,
                }
            )

    # Rest between consecutive shifts (per user, chronological)
    by_user: dict[int, list[models.Shift]] = {}
    for s in shifts:
        by_user.setdefault(s.user_id, []).append(s)
    for uid, lst in by_user.items():
        lst.sort(key=lambda x: (x.shift_date, x.start_time))
        for i in range(len(lst) - 1):
            a, b = lst[i], lst[i + 1]
            end_a = datetime.combine(a.shift_date, a.end_time)
            start_b = datetime.combine(b.shift_date, b.start_time)
            gap_min = (start_b - end_a).total_seconds() / 60.0
            if gap_min >= 0 and gap_min < min_rest_minutes:
                warnings.append(
                    {
                        "code": "rest_between_shifts",
                        "user_id": uid,
                        "user_name": names.get(uid, ""),
                        "after_shift_id": a.id,
                        "before_shift_id": b.id,
                        "gap_minutes": int(gap_min),
                        "required_min_rest_minutes": min_rest_minutes,
                    }
                )

    # Calendar-year planned totals (full year per calendar year overlapping the query range)
    years = list(range(fd.year, td.year + 1))
    yearly: dict[tuple[int, int], int] = {}
    for y in years:
        y_shifts = session.exec(
            select(models.Shift)
            .where(models.Shift.tenant_id == current_user.tenant_id)
            .where(models.Shift.shift_date >= date(y, 1, 1))
            .where(models.Shift.shift_date <= date(y, 12, 31))
        ).all()
        for s in y_shifts:
            key = (s.user_id, y)
            yearly[key] = yearly.get(key, 0) + _shift_duration_minutes(s.start_time, s.end_time)
            user_ids.add(s.user_id)

    if user_ids:
        users = session.exec(select(models.User).where(models.User.id.in_(user_ids))).all()
        for u in users:
            names[u.id] = u.full_name or u.email or ""

    for (uid, year), minutes in yearly.items():
        if minutes >= yearly_warn_minutes:
            warnings.append(
                {
                    "code": "yearly_planned_hours_threshold",
                    "user_id": uid,
                    "user_name": names.get(uid, ""),
                    "year": year,
                    "planned_minutes": minutes,
                    "warn_at_minutes": yearly_warn_minutes,
                }
            )

    return {
        "warnings": warnings,
        "params": {
            "max_weekly_minutes": max_weekly_minutes,
            "min_rest_minutes": min_rest_minutes,
            "yearly_warn_minutes": yearly_warn_minutes,
        },
    }


@app.get("/schedule/{shift_id}")
def get_shift(
    shift_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get one shift by id."""
    shift = session.exec(
        select(models.Shift).where(
            models.Shift.id == shift_id,
            models.Shift.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    user = session.get(models.User, shift.user_id)
    user_name = (user.full_name or user.email or "") if user else ""
    user_role = user.role.value if user and user.role else ""
    return _shift_to_dict(shift, user_name, user_role)


@app.post("/schedule")
def create_shift(
    body: models.ShiftCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Create a shift. User must belong to tenant and have role owner, admin, kitchen, bartender, waiter, or receptionist."""
    from datetime import datetime as dt_parse
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    user = session.exec(
        select(models.User).where(
            models.User.id == body.user_id,
            models.User.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not user:
        raise HTTPException(status_code=400, detail="User not found")
    _require_schedule_shift_access(current_user, body.user_id)
    if user.role not in (models.UserRole.owner, models.UserRole.admin, models.UserRole.kitchen, models.UserRole.bartender, models.UserRole.waiter, models.UserRole.receptionist):
        raise HTTPException(status_code=400, detail="User must have role owner, admin, kitchen, bartender, waiter, or receptionist")
    try:
        shift_date = dt_parse.strptime(body.date, "%Y-%m-%d").date()
        start_time = dt_parse.strptime(body.start_time[:5], "%H:%M").time()
        end_time = dt_parse.strptime(body.end_time[:5], "%H:%M").time()
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid date or time format; use YYYY-MM-DD and HH:MM")
    if start_time >= end_time:
        raise HTTPException(status_code=400, detail="start_time must be before end_time")
    shift = models.Shift(
        tenant_id=current_user.tenant_id,
        user_id=body.user_id,
        shift_date=shift_date,
        start_time=start_time,
        end_time=end_time,
        label=body.label,
    )
    session.add(shift)
    _mark_working_plan_updated(session, current_user.tenant_id)
    session.commit()
    session.refresh(shift)
    user_name = user.full_name or user.email or ""
    return _shift_to_dict(shift, user_name, user.role.value)


def _date_to_js_weekday(d: date) -> int:
    """Match JavaScript Date.getDay(): Sunday=0 .. Saturday=6."""
    return (d.weekday() + 1) % 7


@app.post("/schedule/bulk")
def create_shifts_bulk(
    body: models.ShiftBulkCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Create the same shift on selected weekdays for every day in a calendar month.

    When skip_days_with_existing_shift is true, days where the user already has any shift are left unchanged
    so single-day edits and exceptions stay intact.
    """
    from datetime import datetime as dt_parse

    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    weekday_set = set(body.weekdays)
    if not weekday_set.issubset(range(7)):
        raise HTTPException(status_code=400, detail="weekdays must be integers 0–6 (Sunday=0 .. Saturday=6)")
    user = session.exec(
        select(models.User).where(
            models.User.id == body.user_id,
            models.User.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not user:
        raise HTTPException(status_code=400, detail="User not found")
    _require_schedule_shift_access(current_user, body.user_id)
    if user.role not in (
        models.UserRole.owner,
        models.UserRole.admin,
        models.UserRole.kitchen,
        models.UserRole.bartender,
        models.UserRole.waiter,
        models.UserRole.receptionist,
    ):
        raise HTTPException(
            status_code=400,
            detail="User must have role owner, admin, kitchen, bartender, waiter, or receptionist",
        )
    try:
        start_time = dt_parse.strptime(body.start_time[:5], "%H:%M").time()
        end_time = dt_parse.strptime(body.end_time[:5], "%H:%M").time()
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid start_time or end_time; use HH:MM")
    if start_time >= end_time:
        raise HTTPException(status_code=400, detail="start_time must be before end_time")

    first = date(body.year, body.month, 1)
    last_day = monthrange(body.year, body.month)[1]
    created_count = 0
    skipped_existing_count = 0

    for dom in range(1, last_day + 1):
        shift_date = date(body.year, body.month, dom)
        if _date_to_js_weekday(shift_date) not in weekday_set:
            continue
        if body.skip_days_with_existing_shift:
            existing = session.exec(
                select(models.Shift)
                .where(models.Shift.tenant_id == current_user.tenant_id)
                .where(models.Shift.user_id == body.user_id)
                .where(models.Shift.shift_date == shift_date)
                .limit(1)
            ).first()
            if existing is not None:
                skipped_existing_count += 1
                continue
        shift = models.Shift(
            tenant_id=current_user.tenant_id,
            user_id=body.user_id,
            shift_date=shift_date,
            start_time=start_time,
            end_time=end_time,
            label=body.label,
        )
        session.add(shift)
        created_count += 1

    if created_count:
        _mark_working_plan_updated(session, current_user.tenant_id)
    session.commit()
    return {
        "created_count": created_count,
        "skipped_existing_count": skipped_existing_count,
    }


@app.put("/schedule/{shift_id}")
def update_shift(
    shift_id: int,
    body: models.ShiftUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update a shift."""
    shift = session.exec(
        select(models.Shift).where(
            models.Shift.id == shift_id,
            models.Shift.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    _require_schedule_shift_access(current_user, shift.user_id)
    from datetime import datetime as dt_parse
    if body.user_id is not None:
        _require_schedule_shift_access(current_user, body.user_id)
        user = session.exec(
            select(models.User).where(
                models.User.id == body.user_id,
                models.User.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not user:
            raise HTTPException(status_code=400, detail="User not found")
        if user.role not in (models.UserRole.owner, models.UserRole.admin, models.UserRole.kitchen, models.UserRole.bartender, models.UserRole.waiter, models.UserRole.receptionist):
            raise HTTPException(status_code=400, detail="User must have role owner, admin, kitchen, bartender, waiter, or receptionist")
        shift.user_id = body.user_id
    if body.date is not None:
        try:
            shift.shift_date = dt_parse.strptime(body.date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if body.start_time is not None:
        try:
            shift.start_time = dt_parse.strptime(body.start_time[:5], "%H:%M").time()
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Invalid start_time; use HH:MM")
    if body.end_time is not None:
        try:
            shift.end_time = dt_parse.strptime(body.end_time[:5], "%H:%M").time()
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Invalid end_time; use HH:MM")
    if body.label is not None:
        shift.label = body.label
    if shift.start_time >= shift.end_time:
        raise HTTPException(status_code=400, detail="start_time must be before end_time")
    shift.updated_at = datetime.now(timezone.utc)
    session.add(shift)
    _mark_working_plan_updated(session, current_user.tenant_id)
    session.commit()
    session.refresh(shift)
    user = session.get(models.User, shift.user_id)
    user_name = (user.full_name or user.email or "") if user else ""
    user_role = user.role.value if user and user.role else ""
    return _shift_to_dict(shift, user_name, user_role)


@app.delete("/schedule/{shift_id}")
def delete_shift(
    shift_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a shift."""
    shift = session.exec(
        select(models.Shift).where(
            models.Shift.id == shift_id,
            models.Shift.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    _require_schedule_shift_access(current_user, shift.user_id)
    _mark_working_plan_updated(session, current_user.tenant_id)
    session.delete(shift)
    session.commit()
    return {"deleted": True, "id": shift_id}


# ============ TABLES ============


@app.get("/tables")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_tables(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == current_user.tenant_id)
    ).all()

    # Resolve assigned waiter names (table-level and floor-level fallback)
    waiter_ids = set()
    floor_ids = set()
    for t in tables:
        if t.assigned_waiter_id:
            waiter_ids.add(t.assigned_waiter_id)
        if t.floor_id:
            floor_ids.add(t.floor_id)

    # Get floors for fallback waiter
    floor_waiter_map: dict[int, int | None] = {}
    if floor_ids:
        floors = session.exec(
            select(models.Floor).where(models.Floor.id.in_(floor_ids))
        ).all()
        for f in floors:
            floor_waiter_map[f.id] = f.default_waiter_id
            if f.default_waiter_id:
                waiter_ids.add(f.default_waiter_id)

    waiter_map: dict[int, str] = {}
    if waiter_ids:
        waiters = session.exec(
            select(models.User).where(models.User.id.in_(waiter_ids))
        ).all()
        waiter_map = {w.id: (w.full_name or w.email) for w in waiters}

    result = []
    for t in tables:
        d = t.model_dump()
        effective_waiter_id = t.assigned_waiter_id or floor_waiter_map.get(t.floor_id)
        d["assigned_waiter_name"] = waiter_map.get(t.assigned_waiter_id) if t.assigned_waiter_id else None
        d["effective_waiter_id"] = effective_waiter_id
        d["effective_waiter_name"] = waiter_map.get(effective_waiter_id) if effective_waiter_id else None
        _append_table_group_fields(session, current_user.tenant_id, t, d)
        result.append(d)
    return result


@app.get("/tables/with-status")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def list_tables_with_status(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List tables with computed status: available, reserved, or occupied.

    Each row includes ``operational_status`` for table **surface fill** (service pipeline only):
    available, reserved, occupied (seated/session without an in-flight kitchen order),
    open_order (active order not yet kitchen-ready), or ready_to_serve (order ``ready`` or
    ``completed`` — kitchen/service done; payment may still be pending).
    Payment/collection is separate: ``payment_status`` is ``none``, ``pending`` (bill or
    payment requested on the active order), or ``paid`` (table still links to a paid order
    while staff clears the session — chip only; often absent once the table is released).
    Reserved tables may include ``upcoming_reservation`` when the booking is still in the future.
    """
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == current_user.tenant_id)
    ).all()
    today_utc = datetime.now(timezone.utc).date()
    now_utc = datetime.now(timezone.utc).time()

    waiter_ids = set()
    floor_ids = set()
    for t in tables:
        if t.assigned_waiter_id:
            waiter_ids.add(t.assigned_waiter_id)
        if t.floor_id:
            floor_ids.add(t.floor_id)

    floor_waiter_map: dict[int, int | None] = {}
    if floor_ids:
        floors = session.exec(
            select(models.Floor).where(models.Floor.id.in_(floor_ids))
        ).all()
        for f in floors:
            floor_waiter_map[f.id] = f.default_waiter_id
            if f.default_waiter_id:
                waiter_ids.add(f.default_waiter_id)

    waiter_map: dict[int, str] = {}
    if waiter_ids:
        waiters = session.exec(
            select(models.User).where(models.User.id.in_(waiter_ids))
        ).all()
        waiter_map = {w.id: (w.full_name or w.email) for w in waiters}

    _in_flight_order_statuses = (
        models.OrderStatus.pending,
        models.OrderStatus.preparing,
        models.OrderStatus.ready,
        models.OrderStatus.partially_delivered,
        models.OrderStatus.completed,
    )

    result = []
    for table in tables:
        # Prefer the table's shared session order (same as get_current_order); a bare
        # .first() can pick another row when multiple in-flight orders exist on the table.
        active_order = None
        if table.active_order_id:
            cand = session.get(models.Order, table.active_order_id)
            if (
                cand
                and cand.table_id == table.id
                and cand.deleted_at is None
                and cand.status in _in_flight_order_statuses
            ):
                active_order = cand
        if active_order is None:
            active_order = session.exec(
                select(models.Order)
                .where(
                    models.Order.table_id == table.id,
                    models.Order.deleted_at.is_(None),
                    models.Order.status.in_(_in_flight_order_statuses),
                )
                .order_by(models.Order.id.desc())
            ).first()
        seated_here = session.exec(
            select(models.Reservation).where(
                models.Reservation.table_id == table.id,
                models.Reservation.status == models.ReservationStatus.seated,
            )
        ).first()
        upcoming_reservation = None
        payment_status = "none"
        if table.is_active or active_order or seated_here:
            status = "occupied"
            if active_order:
                # Service-only fill: kitchen phase, not payment/bill state.
                if active_order.status in (
                    models.OrderStatus.ready,
                    models.OrderStatus.completed,
                ):
                    operational_status = "ready_to_serve"
                else:
                    operational_status = "open_order"
                if active_order.bill_requested_at is not None:
                    payment_status = "pending"
            else:
                operational_status = "occupied"
        else:
            reserved_here = session.exec(
                select(models.Reservation).where(
                    models.Reservation.table_id == table.id,
                    models.Reservation.status == models.ReservationStatus.booked,
                    models.Reservation.reservation_date >= today_utc,
                )
            ).first()
            status = "reserved" if reserved_here else "available"
            operational_status = "reserved" if reserved_here else "available"
            if reserved_here and (
                reserved_here.reservation_date > today_utc or reserved_here.reservation_time > now_utc
            ):
                upcoming_reservation = {
                    "reservation_id": reserved_here.id,
                    "reservation_time": reserved_here.reservation_time.strftime("%H:%M"),
                    "customer_name": reserved_here.customer_name or "",
                }
        effective_waiter_id = table.assigned_waiter_id or floor_waiter_map.get(table.floor_id)

        if payment_status == "none" and table.active_order_id:
            linked = session.get(models.Order, table.active_order_id)
            if linked and linked.tenant_id == current_user.tenant_id and linked.deleted_at is None:
                if linked.status == models.OrderStatus.paid and linked.paid_at is not None:
                    payment_status = "paid"
                elif linked.bill_requested_at is not None and linked.status not in (
                    models.OrderStatus.paid,
                    models.OrderStatus.cancelled,
                ):
                    payment_status = "pending"

        row = {
            "id": table.id,
            "name": table.name,
            "token": table.token,
            "tenant_id": table.tenant_id,
            "floor_id": table.floor_id,
            "x_position": table.x_position,
            "y_position": table.y_position,
            "rotation": table.rotation,
            "shape": table.shape,
            "width": table.width,
            "height": table.height,
            "seat_count": table.seat_count,
            "status": status,
            "operational_status": operational_status,
            "payment_status": payment_status,
            "is_active": table.is_active,
            "active_order_id": table.active_order_id,
            "activated_at": table.activated_at.isoformat() if table.activated_at else None,
            "assigned_waiter_id": table.assigned_waiter_id,
            "assigned_waiter_name": waiter_map.get(table.assigned_waiter_id) if table.assigned_waiter_id else None,
            "effective_waiter_id": effective_waiter_id,
            "effective_waiter_name": waiter_map.get(effective_waiter_id) if effective_waiter_id else None,
        }
        if upcoming_reservation is not None:
            row["upcoming_reservation"] = upcoming_reservation
        _append_table_group_fields(session, current_user.tenant_id, table, row)
        result.append(row)

    # Merge status across joined tables so the canvas shows one coherent party state.
    group_to_indices: dict[int, list[int]] = {}
    for i, table in enumerate(tables):
        if table.id is None or not table.table_group_id:
            continue
        group_to_indices.setdefault(table.table_group_id, []).append(i)

    for _gid, indices in group_to_indices.items():
        if len(indices) < 2:
            continue
        op_stats = [result[i]["operational_status"] for i in indices]
        st_stats = [result[i]["status"] for i in indices]
        pay_stats = [result[i].get("payment_status", "none") for i in indices]
        merged_op = _merge_operational_statuses(op_stats)
        merged_st = _merge_table_statuses(st_stats)
        merged_pay = _merge_payment_statuses(pay_stats)
        upcoming_list = [result[i].get("upcoming_reservation") for i in indices]
        merged_up = next((u for u in upcoming_list if u), None)
        any_active = any(result[i].get("is_active") for i in indices)
        active_oid = next(
            (result[i].get("active_order_id") for i in indices if result[i].get("active_order_id")),
            None,
        )
        for i in indices:
            result[i]["operational_status"] = merged_op
            result[i]["status"] = merged_st
            result[i]["payment_status"] = merged_pay
            result[i]["is_active"] = any_active
            if active_oid is not None:
                result[i]["active_order_id"] = active_oid
            if merged_up is not None:
                result[i]["upcoming_reservation"] = merged_up
            elif merged_st != "reserved":
                result[i].pop("upcoming_reservation", None)

    return result


@app.post("/tables")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_table(
    request: Request,
    table_data: models.TableCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    table = models.Table(
        name=table_data.name,
        tenant_id=current_user.tenant_id,
        floor_id=table_data.floor_id,
    )
    session.add(table)
    session.commit()
    session.refresh(table)
    from . import platform_activation as platform_activation_svc

    platform_activation_svc.claim_activation_event_best_effort(
        current_user.tenant_id, platform_activation_svc.EVENT_FIRST_TABLE
    )
    # Return JSONResponse so slowapi can inject rate-limit headers (it requires a Response instance)
    return JSONResponse(
        content=table.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
    )


@app.put("/tables/{table_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def update_table(
    request: Request,
    table_id: int,
    table_update: models.TableUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Update table properties including canvas layout."""
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    # Update all provided fields
    if table_update.name is not None:
        table.name = table_update.name
    if table_update.floor_id is not None and table.table_group_id:
        raise HTTPException(
            status_code=400,
            detail="Unjoin the table group before moving this table to another floor",
        )
    if table_update.floor_id is not None:
        table.floor_id = table_update.floor_id
    if table_update.x_position is not None:
        table.x_position = table_update.x_position
    if table_update.y_position is not None:
        table.y_position = table_update.y_position
    if table_update.rotation is not None:
        table.rotation = table_update.rotation
    if table_update.shape is not None:
        table.shape = table_update.shape
    if table_update.width is not None:
        table.width = table_update.width
    if table_update.height is not None:
        table.height = table_update.height
    if table_update.seat_count is not None:
        table.seat_count = table_update.seat_count

    session.add(table)
    session.commit()
    session.refresh(table)
    # Return JSONResponse so slowapi can inject rate-limit headers (it requires a Response instance)
    return JSONResponse(
        content=table.model_dump(mode="json"),
        status_code=status.HTTP_200_OK,
    )


def _table_has_open_kitchen_order(session: Session, table_id: int | None) -> bool:
    if table_id is None:
        return False
    return (
        session.exec(
            select(models.Order).where(
                models.Order.table_id == table_id,
                models.Order.deleted_at.is_(None),
                models.Order.status.in_(
                    [
                        models.OrderStatus.pending,
                        models.OrderStatus.preparing,
                        models.OrderStatus.ready,
                        models.OrderStatus.partially_delivered,
                    ]
                ),
            )
        ).first()
        is not None
    )


def _table_has_reservation_status(
    session: Session, table_id: int | None, status: models.ReservationStatus
) -> bool:
    if table_id is None:
        return False
    return (
        session.exec(
            select(models.Reservation).where(
                models.Reservation.table_id == table_id,
                models.Reservation.status == status,
            )
        ).first()
        is not None
    )


def _table_has_live_party(session: Session, table: models.Table) -> bool:
    """True when the table already hosts a party (session, open order, or seated reservation)."""
    if table.is_active:
        return True
    if _table_has_open_kitchen_order(session, table.id):
        return True
    if _table_has_reservation_status(session, table.id, models.ReservationStatus.seated):
        return True
    return False


@app.post("/table-groups")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def create_table_group(
    request: Request,
    body: models.TableGroupCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """
    Join N tables into one logical group (same floor).

    Creates a new group from ungrouped tables, or expands one existing group by adding
    free (ungrouped) tables. By default allows one live party across the resulting set.
    With allow_multiple_occupied=true (staff confirm), multiple live parties may share one
    seating group; open orders stay on each table (not transferred or merged). Blocks
    merging two existing groups, or any table with a booked reservation.
    """
    ids = sorted({int(x) for x in body.table_ids})
    if len(ids) < 2:
        raise HTTPException(status_code=400, detail="At least two tables are required")
    tables = session.exec(
        select(models.Table).where(
            models.Table.id.in_(ids),
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).all()
    if len(tables) != len(ids):
        raise HTTPException(status_code=404, detail="One or more tables not found")
    floor_ids = {t.floor_id for t in tables}
    if len(floor_ids) != 1:
        raise HTTPException(status_code=400, detail="Tables must be on the same floor to join")

    existing_group_ids = {t.table_group_id for t in tables if t.table_group_id}
    if len(existing_group_ids) > 1:
        raise HTTPException(
            status_code=400,
            detail="Cannot merge two table groups; unjoin one first",
        )

    to_add = [t for t in tables if not t.table_group_id]
    expand_gid = next(iter(existing_group_ids)) if existing_group_ids else None
    if expand_gid is not None:
        if not to_add:
            raise HTTPException(
                status_code=400,
                detail="Selected tables are already in the same group",
            )
        result_members = list(_tables_in_group(session, current_user.tenant_id, expand_gid)) + to_add
    else:
        to_add = list(tables)
        result_members = list(tables)

    busy_names: list[str] = []
    for t in result_members:
        if t.id is not None and _table_has_reservation_status(
            session, t.id, models.ReservationStatus.booked
        ):
            raise HTTPException(
                status_code=400,
                detail="Resolve booked reservations on all selected tables before joining",
            )
        if _table_has_live_party(session, t):
            busy_names.append((t.name or "").strip() or f"#{t.id}")

    if len(busy_names) > 1 and not body.allow_multiple_occupied:
        raise HTTPException(
            status_code=400,
            detail=(
                "Cannot join two occupied tables. Keep one live party and join free tables "
                f"onto it, or confirm Join anyway (orders stay per table; busy: "
                f"{', '.join(busy_names)})."
            ),
        )

    if expand_gid is not None:
        g_id = expand_gid
    else:
        g = models.TableGroup(tenant_id=current_user.tenant_id)
        session.add(g)
        session.commit()
        session.refresh(g)
        g_id = g.id

    for t in to_add:
        t.table_group_id = g_id
        session.add(t)
    member_ids = sorted(
        {
            m.id
            for m in _tables_in_group(session, current_user.tenant_id, g_id)
            if m.id is not None
        }
    )
    names = [
        ((m.name or "").strip() or f"#{m.id}")
        for m in _tables_in_group(session, current_user.tenant_id, g_id)
    ]
    join_kind = "expand" if expand_gid is not None else "create"
    if len(busy_names) > 1 and body.allow_multiple_occupied:
        join_kind = "join_anyway"
    tenant_activity_svc.record_activity(
        session,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action=tenant_activity_svc.ACTION_TABLE_JOIN,
        summary=f"Joined tables ({join_kind}): {', '.join(names)}",
        payload={
            "group_id": g_id,
            "table_ids": member_ids,
            "table_names": names,
            "join_kind": join_kind,
            "allow_multiple_occupied": bool(body.allow_multiple_occupied),
            "busy_tables": busy_names,
        },
    )
    session.commit()
    # JSONResponse so slowapi can inject rate-limit headers (requires a Response instance)
    return JSONResponse(
        content={
            "id": g_id,
            "table_ids": member_ids,
            "tenant_id": current_user.tenant_id,
        },
        status_code=status.HTTP_201_CREATED,
    )


@app.post("/tables/{table_id}/combine-open-orders")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def combine_table_open_orders(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_MARK_PAID))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """
    Merge unpaid open table orders for this table (and joined group members) into one order.

    Moves line items onto a target order, soft-deletes the others, and points active_order_id
    at the target. Does not transfer money: staff then mark the combined order paid once and
    print one pre-cuenta / Factura. Refuses orders with payment legs or fiscal invoices.
    """
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    member_ids = _group_member_table_ids(session, current_user.tenant_id, table)
    if not member_ids:
        member_ids = [table_id]

    open_orders = session.exec(
        select(models.Order).where(
            models.Order.tenant_id == current_user.tenant_id,
            models.Order.table_id.in_(member_ids),
            models.Order.deleted_at.is_(None),
            models.Order.paid_at.is_(None),
            models.Order.status != models.OrderStatus.cancelled,
            models.Order.order_channel == models.OrderChannel.table,
        )
    ).all()
    if len(open_orders) < 2:
        raise HTTPException(
            status_code=400,
            detail="Need at least two unpaid open orders on this table or joined group to combine",
        )

    for o in open_orders:
        assert_order_fiscally_mutable(session, current_user.tenant_id, o.id)
        if order_pay_svc.list_active_payments(session, o.id):
            raise HTTPException(
                status_code=400,
                detail=f"Order #{o.id} already has payments; finish or void them before combining",
            )

    def _combine_target_key(o: models.Order) -> tuple[int, int]:
        # Prefer live kitchen/service tickets over old "completed but unpaid" rows,
        # then the newest id. Avoid absorbing fresh tickets into a July zombie bill.
        completed_penalty = 1 if o.status == models.OrderStatus.completed else 0
        return (completed_penalty, -(o.id or 0))

    target: models.Order | None = None
    if table.active_order_id:
        target = next((o for o in open_orders if o.id == table.active_order_id), None)
    if target is None:
        target = sorted(open_orders, key=_combine_target_key)[0]
    sources = [o for o in open_orders if o.id != target.id]
    source_ids = [o.id for o in sources if o.id is not None]

    names: list[str] = []
    for o in [target, *sources]:
        n = (o.customer_name or "").strip()
        if n and n not in names:
            names.append(n)
    tip_extra = sum(int(o.tip_amount_cents or 0) for o in sources)
    note_bits = [f"Combined from orders {', '.join(f'#{i}' for i in source_ids)}"]
    if (target.notes or "").strip():
        note_bits.insert(0, target.notes.strip())

    for src in sources:
        items = session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == src.id)
        ).all()
        for it in items:
            it.order_id = target.id
            session.add(it)
        src.deleted_at = datetime.now(timezone.utc)
        src.deleted_by_user_id = current_user.id
        prev_table_id = src.table_id
        src.table_id = None
        session.add(src)
        order_audit_svc.record_order_change(
            session,
            tenant_id=current_user.tenant_id,
            order_id=src.id,
            actor_user_id=current_user.id,
            action=order_audit_svc.ACTION_SOFT_DELETE,
            summary=f"Soft-deleted after combine into order #{target.id}",
            payload={
                "combined_into_order_id": target.id,
                "previous_table_id": prev_table_id,
            },
        )

    order_audit_svc.record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=target.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_COMBINE_ORDERS,
        summary=f"Combined open table orders into #{target.id}",
        payload={"merged_from_order_ids": source_ids, "table_ids": member_ids},
    )

    if tip_extra:
        target.tip_amount_cents = int(target.tip_amount_cents or 0) + tip_extra
    if names:
        target.customer_name = " + ".join(names)[:200]
    target.notes = " | ".join(note_bits)[:2000]
    # Re-open a completed unpaid target when live tickets were merged into it.
    if target.status == models.OrderStatus.completed and any(
        o.status
        not in (models.OrderStatus.completed, models.OrderStatus.cancelled)
        for o in sources
    ):
        target.status = models.OrderStatus.ready
    session.add(target)

    for mid in member_ids:
        trow = session.get(models.Table, mid)
        if not trow or trow.tenant_id != current_user.tenant_id:
            continue
        if trow.active_order_id in source_ids or trow.active_order_id is None:
            trow.active_order_id = target.id
            session.add(trow)
    if table.active_order_id in source_ids or table.active_order_id is None:
        table.active_order_id = target.id
        session.add(table)

    session.commit()
    session.refresh(target)
    # JSONResponse so slowapi can inject rate-limit headers (plain dict → 500 after commit).
    return JSONResponse(
        content={
            "order_id": target.id,
            "merged_from_order_ids": source_ids,
            "table_ids": member_ids,
            "customer_name": target.customer_name,
        }
    )


@app.delete("/table-groups/{group_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_table_group(
    request: Request,
    group_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Dissolve a table group; physical tables and tokens are unchanged."""
    g = session.exec(
        select(models.TableGroup).where(
            models.TableGroup.id == group_id,
            models.TableGroup.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not g:
        raise HTTPException(status_code=404, detail="Table group not found")
    members = _tables_in_group(session, current_user.tenant_id, group_id)
    member_ids = [m.id for m in members if m.id is not None]
    names = [((m.name or "").strip() or f"#{m.id}") for m in members]
    for t in members:
        t.table_group_id = None
        session.add(t)
    session.delete(g)
    tenant_activity_svc.record_activity(
        session,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action=tenant_activity_svc.ACTION_TABLE_UNJOIN,
        summary=f"Unjoined tables: {', '.join(names)}",
        payload={
            "group_id": group_id,
            "table_ids": member_ids,
            "table_names": names,
        },
    )
    session.commit()
    return JSONResponse(
        content={"dissolved": True, "id": group_id, "table_ids": member_ids},
        status_code=status.HTTP_200_OK,
    )


@app.delete("/tables/{table_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def delete_table(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
    reassign_to_table_id: int | None = Query(None, description="Reassign orders and reservations to this table before deleting"),
) -> JSONResponse:
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail=api_error_payload("table_not_found", lang))

    has_orders = session.exec(
        select(models.Order).where(
            models.Order.tenant_id == current_user.tenant_id,
            models.Order.table_id == table_id,
            models.Order.deleted_at.is_(None),
        )
    ).first() is not None

    if has_orders and not reassign_to_table_id:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("table_has_orders", lang),
        )

    if reassign_to_table_id is not None:
        if reassign_to_table_id == table_id:
            raise HTTPException(
                status_code=400,
                detail=api_error_payload("reassign_target_must_differ", lang),
            )
        target = session.exec(
            select(models.Table).where(
                models.Table.id == reassign_to_table_id,
                models.Table.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not target:
            raise HTTPException(
                status_code=404,
                detail=api_error_payload("reassign_target_not_found", lang),
            )
        # Reassign active orders only (soft-deleted are unlinked or have no table)
        orders_linked = session.exec(
            select(models.Order).where(
                models.Order.tenant_id == current_user.tenant_id,
                models.Order.table_id == table_id,
                models.Order.deleted_at.is_(None),
            )
        ).all()
        for order in orders_linked:
            order.table_id = reassign_to_table_id
            session.add(order)
        # Reassign reservations (optional link)
        reservations_linked = session.exec(
            select(models.Reservation).where(
                models.Reservation.tenant_id == current_user.tenant_id,
                models.Reservation.table_id == table_id,
            )
        ).all()
        for res in reservations_linked:
            res.table_id = reassign_to_table_id
            res.updated_at = datetime.now(timezone.utc)
            session.add(res)
    else:
        # No orders: just unlink reservations (set to null) before delete
        reservations_linked = session.exec(
            select(models.Reservation).where(
                models.Reservation.tenant_id == current_user.tenant_id,
                models.Reservation.table_id == table_id,
            )
        ).all()
        for res in reservations_linked:
            res.table_id = None
            res.updated_at = datetime.now(timezone.utc)
            session.add(res)

    gid = table.table_group_id
    others_in_group: list[models.Table] = []
    if gid:
        others_in_group = list(
            session.exec(
                select(models.Table).where(
                    models.Table.tenant_id == current_user.tenant_id,
                    models.Table.table_group_id == gid,
                    models.Table.id != table_id,
                )
            ).all()
        )

    session.delete(table)

    if gid:
        grp = session.get(models.TableGroup, gid)
        if grp and grp.tenant_id == current_user.tenant_id:
            if len(others_in_group) == 0:
                session.delete(grp)
            elif len(others_in_group) == 1:
                lone = others_in_group[0]
                lone.table_group_id = None
                session.add(lone)
                session.delete(grp)

    session.commit()
    return JSONResponse(
        content={"status": "deleted", "id": table_id},
        status_code=status.HTTP_200_OK,
    )


# ============ RESERVATIONS ============


def _parse_reservation_date(s: str) -> date:
    """Parse YYYY-MM-DD to date. Accepts full ISO datetime strings (takes first 10 chars)."""
    s = s.strip()
    if len(s) < 10:
        raise ValueError(f"Invalid date format: {s!r}. Use YYYY-MM-DD.")
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date()
    except ValueError as e:
        raise ValueError(f"Invalid date format: {s[:10]!r}. Use YYYY-MM-DD.") from e


def _parse_reservation_time(s: str) -> time:
    """Parse HH:MM or HH:MM:SS to time. Accepts longer strings (takes first 8 chars for HH:MM:SS)."""
    s = s.strip()
    if len(s) < 5:
        raise ValueError(f"Invalid time format: {s!r}. Use HH:MM or HH:MM:SS.")
    try:
        if len(s) <= 5:
            return datetime.strptime(s[:5], "%H:%M").time()
        return datetime.strptime(s[:8], "%H:%M:%S").time()
    except ValueError as e:
        raise ValueError(f"Invalid time format: {s[:8]!r}. Use HH:MM or HH:MM:SS.") from e


def _filter_windows_by_service(
    windows: List[Tuple[time, time]], service: str | None
) -> List[Tuple[time, time]]:
    """Keep lunch (first segment) or dinner (last segment) when the day has a lunch/dinner split."""
    if not windows:
        return []
    s = (service or "").strip().lower()
    if s in ("", "all", "any"):
        return windows
    if s == "lunch":
        return [windows[0]] if len(windows) >= 1 else []
    if s == "dinner":
        return [windows[-1]] if len(windows) >= 2 else windows
    return windows


def _raise_if_reservation_time_invalid_for_opening_hours(
    session: Session,
    tenant: models.Tenant,
    res_date: date,
    res_time: time,
    service: str | None = None,
) -> None:
    windows = _opening_service_windows_for_date(session, tenant, res_date)
    if windows is None:
        return
    if len(windows) == 0:
        raise HTTPException(status_code=400, detail="Restaurant is closed on that day")
    windows = _filter_windows_by_service(windows, service)
    if len(windows) == 0:
        raise HTTPException(status_code=400, detail="Restaurant is closed for this service")
    for open_t, close_t in windows:
        if res_time < open_t:
            continue
        if _reservation_time_allowed_before_closing(res_time, close_t):
            return
    raise HTTPException(
        status_code=400,
        detail="Reservation time is outside opening hours or too close to closing.",
    )


def _effective_reservation_slot_minutes(tenant: models.Tenant) -> int:
    """Minutes between bookable start times on the public grid; null/invalid → 15 (legacy)."""
    v = tenant.reservation_slot_minutes
    if v is None or v <= 0:
        return 15
    return int(v)


def _grid_slot_times_for_windows(
    windows: List[Tuple[time, time]], slot_step_minutes: int
) -> List[time]:
    """Start times on a fixed minute grid within each window, strictly before close, respecting 1h-before-close rule."""
    step = max(1, min(120, int(slot_step_minutes)))
    seen: set[int] = set()
    out: List[time] = []
    for open_t, close_t in windows:
        om = open_t.hour * 60 + open_t.minute
        cm = close_t.hour * 60 + close_t.minute
        t = ((om + step - 1) // step) * step
        while t < cm:
            slot = time(t // 60, t % 60)
            if _reservation_time_allowed_before_closing(slot, close_t):
                key = slot.hour * 60 + slot.minute
                if key not in seen:
                    seen.add(key)
                    out.append(slot)
            t += step
    out.sort(key=lambda x: x.hour * 60 + x.minute)
    return out


def _closing_time_for_date(session: Session, tenant: models.Tenant, res_date: date) -> time | None:
    """Last segment closing time for the day, or None if not configured / closed / unparseable."""
    windows = _opening_service_windows_for_date(session, tenant, res_date)
    if not windows:
        return None
    return windows[-1][1]


def _reservation_time_allowed_before_closing(reservation_time: time, closing_time: time) -> bool:
    """True if reservation_time is at least 1 hour before closing_time."""
    close_mins = closing_time.hour * 60 + closing_time.minute
    last_mins = (close_mins - 60) % (24 * 60)
    res_mins = reservation_time.hour * 60 + reservation_time.minute
    return res_mins <= last_mins


def _reservation_to_dict(
    r: models.Reservation, session: Session | None = None, include_client_tech: bool = False
) -> dict:
    """Serialize reservation for JSON (date/time as ISO strings). Includes table_name when table_id set if session provided.
    include_client_tech: when True (staff), include client_ip, user_agent, fingerprint, screen; never expose to public."""
    out = {
        "id": r.id,
        "tenant_id": r.tenant_id,
        "customer_name": r.customer_name,
        "customer_phone": r.customer_phone,
        "customer_email": r.customer_email,
        "reservation_date": r.reservation_date.isoformat() if r.reservation_date else None,
        "reservation_time": r.reservation_time.strftime("%H:%M") if r.reservation_time else None,
        "party_size": r.party_size,
        "status": r.status.value,
        "table_id": r.table_id,
        "seated_at": r.seated_at.isoformat() if r.seated_at else None,
        "token": r.token,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        "client_notes": r.client_notes,
        "customer_notes": getattr(r, "customer_notes", None),
        "owner_notes": r.owner_notes,
        "delay_notice": getattr(r, "delay_notice", None),
        "service_type": getattr(r, "service_type", None),
        "seating_preference": getattr(r, "seating_preference", None),
        "allergies_has": bool(getattr(r, "allergies_has", False)),
        "allergies_detail": getattr(r, "allergies_detail", None),
        "preferred_floor_id": getattr(r, "preferred_floor_id", None),
        "locale": getattr(r, "locale", None),
        "guest_birthday_month": getattr(r, "guest_birthday_month", None),
        "guest_birthday_day": getattr(r, "guest_birthday_day", None),
        "guest_birthday_marketing_consent": bool(
            getattr(r, "guest_birthday_marketing_consent", False)
        ),
        "sms_marketing_consent": bool(getattr(r, "sms_marketing_consent", False)),
    }
    pfid = getattr(r, "preferred_floor_id", None)
    if pfid is not None and session:
        fl = session.get(models.Floor, pfid)
        out["preferred_floor_name"] = fl.name if fl else None
    else:
        out["preferred_floor_name"] = None
    if session and r.table_id is not None:
        table = session.get(models.Table, r.table_id)
        out["table_name"] = table.name if table else None
    else:
        out["table_name"] = None
    if include_client_tech:
        out["client_ip"] = r.client_ip
        out["client_user_agent"] = r.client_user_agent
        out["client_fingerprint"] = r.client_fingerprint
        out["client_screen_width"] = r.client_screen_width
        out["client_screen_height"] = r.client_screen_height
    return out


def _capacity_for_tenant(session: Session, tenant_id: int) -> tuple[int, int]:
    """Return (total_seats, total_tables) for the tenant."""
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == tenant_id)
    ).all()
    total_seats = sum(t.seat_count for t in tables)
    return (total_seats, len(tables))


def _tables_in_group(
    session: Session, tenant_id: int, group_id: int
) -> list[models.Table]:
    return list(
        session.exec(
            select(models.Table).where(
                models.Table.tenant_id == tenant_id,
                models.Table.table_group_id == group_id,
            )
        ).all()
    )


def _group_total_seats(session: Session, tenant_id: int, table: models.Table) -> int:
    if not table.table_group_id:
        return table.seat_count
    members = _tables_in_group(session, tenant_id, table.table_group_id)
    return sum(m.seat_count for m in members)


def _group_member_table_ids(session: Session, tenant_id: int, table: models.Table) -> list[int]:
    if not table.table_group_id:
        return [table.id] if table.id is not None else []
    return sorted(
        tid
        for tid in (
            m.id for m in _tables_in_group(session, tenant_id, table.table_group_id)
        )
        if tid is not None
    )


def _table_group_display_label(session: Session, tenant_id: int, table: models.Table) -> str | None:
    if not table.table_group_id:
        return None
    members = _tables_in_group(session, tenant_id, table.table_group_id)
    names = sorted((m.name or "") for m in members)
    return " + ".join(names) if names else None


def _append_table_group_fields(
    session: Session,
    tenant_id: int,
    table: models.Table,
    row: dict,
) -> None:
    """Mutates row with group_member_ids, group_seat_total, table_group_id."""
    row["table_group_id"] = table.table_group_id
    if not table.table_group_id or table.id is None:
        row["group_member_ids"] = None
        row["group_seat_total"] = None
        return
    members = _tables_in_group(session, tenant_id, table.table_group_id)
    ids = sorted(m.id for m in members if m.id is not None)
    row["group_member_ids"] = ids
    row["group_seat_total"] = sum(m.seat_count for m in members)


_OP_STATUS_RANK = {
    "available": 1,
    "reserved": 2,
    "occupied": 3,
    "open_order": 4,
    "ready_to_serve": 5,
}


def _merge_payment_statuses(statuses: list[str]) -> str:
    if any(s == "pending" for s in statuses):
        return "pending"
    if any(s == "paid" for s in statuses):
        return "paid"
    return "none"


def _merge_operational_statuses(statuses: list[str]) -> str:
    best = "available"
    best_r = 0
    for s in statuses:
        r = _OP_STATUS_RANK.get(s, 0)
        if r > best_r:
            best_r = r
            best = s
    return best


def _merge_table_statuses(statuses: list[str]) -> str:
    if any(s == "occupied" for s in statuses):
        return "occupied"
    if any(s == "reserved" for s in statuses):
        return "reserved"
    return "available"


def _ensure_aware_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _slot_datetime_utc(res_date: date, slot_time: time, tenant: models.Tenant) -> datetime:
    tz = ZoneInfo(tenant.timezone) if tenant.timezone else timezone.utc
    local = datetime.combine(res_date, slot_time, tzinfo=tz)
    return local.astimezone(timezone.utc)


def _table_busy_interval_turn(
    table: models.Table,
    seated: models.Reservation | None,
    order: models.Order | None,
    turn_minutes: int,
    now_utc: datetime,
) -> tuple[datetime, datetime] | None:
    """Single busy window [start, end) from earliest relevant signal."""
    starts: list[datetime] = []
    if seated is not None:
        s = seated.seated_at or seated.updated_at or seated.created_at
        starts.append(_ensure_aware_utc(s))
    if order is not None:
        starts.append(_ensure_aware_utc(order.created_at))
    if table.is_active and table.activated_at is not None:
        starts.append(_ensure_aware_utc(table.activated_at))
    if table.is_active and not starts:
        starts.append(now_utc)
    if not starts:
        return None
    st = min(starts)
    return (st, st + timedelta(minutes=turn_minutes))


def _bookable_floors_for_public(session: Session, tenant_id: int) -> list[models.Floor]:
    """Active floors that have at least one table on that floor (public zone list)."""
    floors = session.exec(
        select(models.Floor)
        .where(models.Floor.tenant_id == tenant_id, models.Floor.is_active.is_(True))
        .order_by(models.Floor.sort_order, models.Floor.name)
    ).all()
    out: list[models.Floor] = []
    for f in floors:
        if f.id is None:
            continue
        one = session.exec(
            select(models.Table)
            .where(models.Table.tenant_id == tenant_id, models.Table.floor_id == f.id)
            .limit(1)
        ).first()
        if one is not None:
            out.append(f)
    return out


def _table_blocks_reservation_slot(
    table: models.Table,
    seated: models.Reservation | None,
    order: models.Order | None,
    res_date: date,
    slot_time: time,
    tenant: models.Tenant,
    now_utc: datetime,
) -> bool:
    """True if this table cannot be counted for reservations at (res_date, slot_time)."""
    turn = tenant.reservation_average_table_turn_minutes
    tz = ZoneInfo(tenant.timezone) if tenant.timezone else timezone.utc
    today_local = now_utc.astimezone(tz).date()
    slot_utc = _slot_datetime_utc(res_date, slot_time, tenant)

    if turn is None or turn <= 0:
        if res_date != today_local:
            return False
        if seated is not None or order is not None or table.is_active:
            return True
        return False

    interval = _table_busy_interval_turn(table, seated, order, turn, now_utc)
    if interval is None:
        return False
    start, end = interval
    return start <= slot_utc < end


def _reservable_capacity_for_tenant(
    session: Session,
    tenant_id: int,
    res_date: date,
    tenant: models.Tenant,
    slot_time: time,
    *,
    _now_utc: datetime | None = None,
    floor_id: int | None = None,
) -> tuple[int, int]:
    """Seats and table count in the reservation pool for one slot.

    Excludes tables busy at that slot (turn-time windows when configured; else same-day block).
    Then drops the smallest ``reservation_walk_in_tables_reserved`` tables from the pool for walk-ins.

    When ``floor_id`` is set, only tables on that floor are counted (``Table.floor_id == floor_id``).
    Tables with ``floor_id`` null are never counted for a zone-specific pool — they only contribute
    to venue-wide capacity (``floor_id`` None).
    """
    now_utc = _now_utc or datetime.now(timezone.utc)
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == tenant_id)
    ).all()
    if floor_id is not None:
        tables = [t for t in tables if t.floor_id == floor_id]
    if not tables:
        return (0, 0)
    table_ids = [t.id for t in tables if t.id is not None]
    if not table_ids:
        return (0, 0)

    seated_rows = session.exec(
        select(models.Reservation).where(
            models.Reservation.tenant_id == tenant_id,
            models.Reservation.table_id.in_(table_ids),
            models.Reservation.status == models.ReservationStatus.seated,
        )
    ).all()
    seated_by_table: dict[int, models.Reservation] = {
        r.table_id: r for r in seated_rows if r.table_id is not None
    }

    orders_all = session.exec(
        select(models.Order).where(
            models.Order.table_id.in_(table_ids),
            models.Order.status.in_(
                [
                    models.OrderStatus.pending,
                    models.OrderStatus.preparing,
                    models.OrderStatus.ready,
                    models.OrderStatus.partially_delivered,
                ]
            ),
        )
    ).all()
    orders_by_table: dict[int, models.Order] = {}
    for o in orders_all:
        tid = o.table_id
        if tid not in orders_by_table or o.created_at < orders_by_table[tid].created_at:
            orders_by_table[tid] = o

    blocked: set[int] = set()
    for t in tables:
        if t.id is None:
            continue
        if _table_blocks_reservation_slot(
            t,
            seated_by_table.get(t.id),
            orders_by_table.get(t.id),
            res_date,
            slot_time,
            tenant,
            now_utc,
        ):
            blocked.add(t.id)

    seen_group: set[int] = set()
    for t in tables:
        if t.id is None or not t.table_group_id:
            continue
        if t.table_group_id in seen_group:
            continue
        seen_group.add(t.table_group_id)
        member_ids = [
            x.id for x in tables if x.table_group_id == t.table_group_id and x.id is not None
        ]
        if any(mid in blocked for mid in member_ids):
            blocked.update(member_ids)

    # Reservation pool units: standalone tables or one unit per table group (combined seats).
    units: list[tuple[int, int]] = []  # (seat_weight, sort_id)
    seen_group = set()
    for t in tables:
        if t.id is None:
            continue
        if t.table_group_id:
            if t.table_group_id in seen_group:
                continue
            seen_group.add(t.table_group_id)
            members = [x for x in tables if x.table_group_id == t.table_group_id]
            member_ids = [m.id for m in members if m.id is not None]
            if any(mid in blocked for mid in member_ids):
                continue
            w = sum(m.seat_count for m in members)
            rid = min(member_ids)
            units.append((w, rid))
        else:
            if t.id in blocked:
                continue
            units.append((t.seat_count, t.id))

    units.sort(key=lambda u: (u[0], u[1]))
    walk = max(0, tenant.reservation_walk_in_tables_reserved or 0)
    if walk >= len(units):
        return (0, 0)
    pool = units[walk:]
    total_seats = sum(u[0] for u in pool)
    n_tables = len(pool)
    cap = tenant.reservation_max_guests_per_slot
    if cap is not None and cap > 0:
        total_seats = min(total_seats, cap)
    return (total_seats, n_tables)


def _normalize_floor_seating_zone_value(raw: str | None) -> str:
    if raw is None or not str(raw).strip():
        return "any"
    s = str(raw).strip().lower()
    if s in ("indoor", "outdoor", "any"):
        return s
    return "any"


def _parse_floor_seating_zone_for_write(raw: str | None) -> str:
    """Validate API input for Floor.seating_zone (indoor | outdoor | any)."""
    if raw is None or not str(raw).strip():
        return "any"
    s = str(raw).strip().lower()
    if s in ("indoor", "outdoor", "any"):
        return s
    raise HTTPException(status_code=400, detail="Invalid seating_zone")


_FLOOR_DECORATION_KINDS = frozenset({"wall", "plant"})
_FLOOR_DECORATIONS_MAX = 80


def _normalize_floor_decorations_for_write(raw: list | None) -> list[dict]:
    """Validate and normalize Floor.decorations JSON (#524). Visual-only décor (not seats/orders)."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise HTTPException(status_code=400, detail="decorations must be a list")
    if len(raw) > _FLOOR_DECORATIONS_MAX:
        raise HTTPException(
            status_code=400,
            detail=f"decorations: at most {_FLOOR_DECORATIONS_MAX} items",
        )
    out: list[dict] = []
    seen_ids: set[str] = set()
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise HTTPException(status_code=400, detail=f"decorations[{i}] must be an object")
        kind = str(item.get("kind") or "").strip().lower()
        if kind not in _FLOOR_DECORATION_KINDS:
            raise HTTPException(
                status_code=400,
                detail=f"decorations[{i}].kind must be wall or plant",
            )
        did = str(item.get("id") or "").strip()
        if not did or len(did) > 64:
            raise HTTPException(status_code=400, detail=f"decorations[{i}].id is required (max 64)")
        if did in seen_ids:
            raise HTTPException(status_code=400, detail=f"decorations[{i}].id is duplicated")
        seen_ids.add(did)
        try:
            x = float(item.get("x", 0))
            y = float(item.get("y", 0))
            width = float(item.get("width", 40))
            height = float(item.get("height", 40))
            rotation = float(item.get("rotation", 0))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail=f"decorations[{i}] x/y/width/height/rotation must be numbers",
            )
        if width < 4 or width > 800 or height < 4 or height > 800:
            raise HTTPException(
                status_code=400,
                detail=f"decorations[{i}] width/height must be between 4 and 800",
            )
        # Keep positions on a generous canvas; client clamps further.
        if abs(x) > 5000 or abs(y) > 5000:
            raise HTTPException(status_code=400, detail=f"decorations[{i}] x/y out of range")
        # Normalize rotation to [-360, 360]
        if abs(rotation) > 360:
            rotation = ((rotation + 180) % 360) - 180
        out.append(
            {
                "id": did,
                "kind": kind,
                "x": round(x, 2),
                "y": round(y, 2),
                "width": round(width, 2),
                "height": round(height, 2),
                "rotation": round(rotation, 2),
            }
        )
    return out


def _floor_matches_seating_preference(floor: models.Floor, seating_pref: str | None) -> bool:
    """Whether a floor's seating_zone is compatible with reservation seating_preference."""
    zone = _normalize_floor_seating_zone_value(getattr(floor, "seating_zone", None))
    sp = (seating_pref or "no_preference").strip().lower()
    if sp in ("", "no_preference"):
        return True
    if zone == "any":
        return True
    if sp == "indoor":
        return zone == "indoor"
    if sp == "terrace":
        return zone == "outdoor"
    return True


def _bookable_floors_matching_seating(
    session: Session, tenant_id: int, seating_pref: str | None
) -> list[models.Floor]:
    """Active public book zones whose seating_zone matches the guest's seating preference."""
    bookable = _bookable_floors_for_public(session, tenant_id)
    return [f for f in bookable if _floor_matches_seating_preference(f, seating_pref)]


def _validate_floor_seating_pair_or_raise(
    floor: models.Floor | None, seating_pref: str | None, lang: str
) -> None:
    if floor is None:
        return
    if not _floor_matches_seating_preference(floor, seating_pref):
        raise HTTPException(
            status_code=400, detail=api_error_payload("reservation_seating_floor_mismatch", lang)
        )


def _demand_for_slot(
    session: Session,
    tenant_id: int,
    slot_date: date,
    slot_time: time,
    exclude_reservation_id: int | None = None,
    floor_id: int | None = None,
) -> tuple[int, int]:
    """Return (reserved_guests, reserved_parties) for the slot. Active = booked, seated.

    Venue-wide (floor_id None): all reservations on the slot count.

    Zone-scoped (floor_id set): counts reservations with ``preferred_floor_id == floor_id``, plus
    reservations with no preferred floor but a seated table on that floor (``table.floor_id``).
    Booked parties without preferred floor and without a table do not consume zone capacity (they
    only count venue-wide).
    """
    q = select(models.Reservation).where(
        models.Reservation.tenant_id == tenant_id,
        models.Reservation.reservation_date == slot_date,
        models.Reservation.reservation_time == slot_time,
        models.Reservation.status.in_([models.ReservationStatus.booked, models.ReservationStatus.seated]),
    )
    if exclude_reservation_id is not None:
        q = q.where(models.Reservation.id != exclude_reservation_id)
    reservations = session.exec(q).all()
    if floor_id is None:
        reserved_guests = sum(r.party_size for r in reservations)
        return (reserved_guests, len(reservations))
    table_ids = [r.table_id for r in reservations if r.table_id]
    tables_map: dict[int, models.Table] = {}
    if table_ids:
        tbls = session.exec(select(models.Table).where(models.Table.id.in_(table_ids))).all()
        tables_map = {t.id: t for t in tbls if t.id is not None}
    included: list[models.Reservation] = []
    for r in reservations:
        pf = getattr(r, "preferred_floor_id", None)
        if pf == floor_id:
            included.append(r)
        elif pf is None and r.table_id:
            t = tables_map.get(r.table_id)
            if t and t.floor_id == floor_id:
                included.append(r)
    reserved_guests = sum(r.party_size for r in included)
    return (reserved_guests, len(included))


def _normalize_reservation_service_type(raw: str | None) -> str | None:
    if raw is None or not str(raw).strip():
        return None
    s = str(raw).strip().lower()
    if s in ("all", "any"):
        return None
    if s in ("lunch", "dinner"):
        return s
    raise HTTPException(status_code=400, detail="Invalid service_type")


def _normalize_seating_preference(raw: str | None) -> str | None:
    if raw is None or not str(raw).strip():
        return None
    s = str(raw).strip().lower()
    if s in ("indoor", "terrace", "no_preference"):
        return s
    raise HTTPException(status_code=400, detail="Invalid seating_preference")


def _normalize_allergies_for_booking(
    allergies_has: bool | None, allergies_detail: str | None
) -> tuple[bool, str | None]:
    has = bool(allergies_has) if allergies_has is not None else False
    detail = (allergies_detail or "").strip() if allergies_detail else None
    if has and not detail:
        raise HTTPException(
            status_code=400,
            detail="Allergies detail is required when allergies are indicated",
        )
    if not has:
        return (False, None)
    return (True, detail)


def _normalize_guest_birthday(
    month: int | None,
    day: int | None,
    *,
    lang: str,
) -> tuple[int | None, int | None]:
    """Validate optional month/day pair (no year). Empty = clear. Both required when either set."""
    if month is None and day is None:
        return None, None
    if month is None or day is None:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("invalid_guest_birthday", lang),
        )
    try:
        m = int(month)
        d = int(day)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("invalid_guest_birthday", lang),
        )
    if m < 1 or m > 12 or d < 1 or d > 31:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("invalid_guest_birthday", lang),
        )
    try:
        # Leap year so 29 Feb is allowed without collecting year of birth.
        date(2000, m, d)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("invalid_guest_birthday", lang),
        )
    return m, d


@app.get("/reservations/slot-capacity")
def get_slot_capacity(
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    date_str: str = Query(..., description="Date YYYY-MM-DD"),
    time_str: str = Query(..., description="Time HH:MM"),
    exclude_reservation_id: int | None = Query(None, description="Exclude this reservation (for edit)"),
    floor_id: int | None = Query(None, description="Optional zone: capacity for that floor only"),
) -> dict:
    """Capacity and demand for one slot (for create/edit form). Staff only."""
    try:
        d = _parse_reservation_date(date_str)
        slot_time = _parse_reservation_time(time_str)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    tenant_id = current_user.tenant_id
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    total_seats, total_tables = _reservable_capacity_for_tenant(
        session, tenant_id, d, tenant, slot_time, floor_id=floor_id
    )
    reserved_guests, reserved_parties = _demand_for_slot(
        session, tenant_id, d, slot_time, exclude_reservation_id=exclude_reservation_id, floor_id=floor_id
    )
    return {
        "total_seats": total_seats,
        "total_tables": total_tables,
        "reserved_guests": reserved_guests,
        "reserved_parties": reserved_parties,
        "seats_left": max(0, total_seats - reserved_guests),
        "tables_left": max(0, total_tables - reserved_parties),
    }


@app.get("/reservations/upcoming-no-table-count")
def get_upcoming_reservations_no_table_count(
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    date_str: str = Query(..., description="Date YYYY-MM-DD (e.g. reservation date for seat modal)"),
    reservation_id: int | None = Query(None, description="If seating this reservation, exclude it and count others at same time or later"),
) -> dict:
    """Count of other booked reservations on the given date with no table assigned (for seat modal warning). Staff only."""
    try:
        d = _parse_reservation_date(date_str)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    tenant_id = current_user.tenant_id

    q = select(models.Reservation).where(
        models.Reservation.tenant_id == tenant_id,
        models.Reservation.reservation_date == d,
        models.Reservation.status == models.ReservationStatus.booked,
        models.Reservation.table_id.is_(None),
    )
    if reservation_id is not None:
        res = session.exec(
            select(models.Reservation).where(
                models.Reservation.id == reservation_id,
                models.Reservation.tenant_id == tenant_id,
            )
        ).first()
        if res:
            q = q.where(models.Reservation.id != reservation_id)
            q = q.where(models.Reservation.reservation_time >= res.reservation_time)
        # else reservation not found; count all
    else:
        today_utc = datetime.now(timezone.utc).date()
        now_utc = datetime.now(timezone.utc).time()
        if d == today_utc:
            q = q.where(models.Reservation.reservation_time > now_utc)

    count = len(session.exec(q).all())
    return {"count": count}


@app.get("/reservations/overbooking-report")
def get_reservations_overbooking_report(
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    date_str: str = Query(..., description="Date YYYY-MM-DD"),
    time_from: str | None = Query(None, description="Start time HH:MM (optional)"),
    time_to: str | None = Query(None, description="End time HH:MM (optional)"),
) -> dict:
    """Per-slot overbooking metrics for the given date. Staff only."""
    try:
        d = _parse_reservation_date(date_str)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    tenant_id = current_user.tenant_id
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Collect slot times: distinct reservation times on that date, or default 08:00–23:00 in 15-min steps
    reservations_on_date = session.exec(
        select(models.Reservation.reservation_time).where(
            models.Reservation.tenant_id == tenant_id,
            models.Reservation.reservation_date == d,
            models.Reservation.status.in_([models.ReservationStatus.booked, models.ReservationStatus.seated]),
        ).distinct()
    ).all()
    slot_times_set: set[time] = set(reservations_on_date)
    if not slot_times_set:
        slot_step = _effective_reservation_slot_minutes(tenant)
        for st in _grid_slot_times_for_windows([(time(8, 0), time(23, 0))], slot_step):
            slot_times_set.add(st)
    slot_times = sorted(slot_times_set)

    time_from_parsed: time | None = None
    time_to_parsed: time | None = None
    if time_from:
        try:
            time_from_parsed = _parse_reservation_time(time_from)
        except ValueError:
            pass
    if time_to:
        try:
            time_to_parsed = _parse_reservation_time(time_to)
        except ValueError:
            pass
    if time_from_parsed is not None:
        slot_times = [t for t in slot_times if t >= time_from_parsed]
    if time_to_parsed is not None:
        slot_times = [t for t in slot_times if t <= time_to_parsed]

    slots = []
    for st in slot_times:
        total_seats, total_tables = _reservable_capacity_for_tenant(
            session, tenant_id, d, tenant, st
        )
        reserved_guests, reserved_parties = _demand_for_slot(session, tenant_id, d, st)
        over_seats = reserved_guests > total_seats
        over_tables = reserved_parties > total_tables
        slots.append({
            "reservation_time": st.strftime("%H:%M"),
            "total_seats": total_seats,
            "total_tables": total_tables,
            "reserved_guests": reserved_guests,
            "reserved_parties": reserved_parties,
            "over_seats": over_seats,
            "over_tables": over_tables,
        })
    phys_seats, phys_tables = _capacity_for_tenant(session, tenant_id)
    return {
        "date": d.isoformat(),
        "total_seats": phys_seats,
        "total_tables": phys_tables,
        "slots": slots,
    }


def _client_ip_from_request(request: Request) -> str | None:
    """Client IP: X-Forwarded-For (first hop) or request.client.host."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return None


def _send_reservation_confirmation_background(tenant_id: int, reservation_id: int) -> None:
    """Background task: load tenant and reservation, send confirmation email if customer_email is set."""
    # Load + expunge, then send with no Session open (avoid idle-in-transaction during SMTP #490).
    with Session(engine) as session:
        tenant = session.get(models.Tenant, tenant_id)
        reservation = session.get(models.Reservation, reservation_id)
        if not tenant or not reservation:
            logger.warning("Reservation confirmation skipped: tenant_id=%s reservation_id=%s not found", tenant_id, reservation_id)
            return
        if not (reservation.customer_email and reservation.customer_email.strip()):
            logger.info("Reservation confirmation skipped: reservation_id=%s has no customer_email", reservation_id)
            return
        # Use tenant SMTP if configured; else fall back to global config.env SMTP
        has_tenant_smtp = bool(tenant.smtp_user and tenant.smtp_password)
        has_global_smtp = bool(settings.smtp_user and settings.smtp_password)
        if not has_tenant_smtp and not has_global_smtp:
            logger.warning(
                "Reservation confirmation skipped: tenant_id=%s (name=%s) has no SMTP and global SMTP not set. "
                "Configure Settings → Email for this tenant or set SMTP_* in config.env.",
                tenant_id,
                tenant.name,
            )
            return
        smtp_tenant = tenant if has_tenant_smtp else None  # None => email_svc uses global config
        view_url = None
        if settings.public_app_base_url and reservation.token:
            view_url = f"{settings.public_app_base_url.rstrip('/')}/reservation?token={reservation.token}"
        date_str = reservation.reservation_date.isoformat() if reservation.reservation_date else ""
        time_str = reservation.reservation_time.strftime("%H:%M") if reservation.reservation_time else ""
        to_email = reservation.customer_email.strip()
        customer_name = reservation.customer_name
        party_size = reservation.party_size
        session.expunge(tenant)
        session.expunge(reservation)

    try:
        asyncio.run(
            email_svc.send_reservation_confirmation(
                to_email=to_email,
                customer_name=customer_name,
                reservation_date=date_str,
                reservation_time=time_str,
                party_size=party_size,
                tenant=tenant,
                view_url=view_url,
                smtp_tenant=smtp_tenant,
                reservation=reservation,
            )
        )
        logger.info(
            "Reservation confirmation email sent for reservation_id=%s to %s",
            reservation_id,
            to_email,
        )
    except Exception as e:
        logger.exception(
            "Reservation confirmation email failed for reservation_id=%s: %s",
            reservation_id,
            e,
        )


def _send_post_visit_thank_you_background(tenant_id: int, reservation_id: int) -> None:
    """Background: optional thank-you after reservation finished (#462). Never raises to callers."""
    # Close Session before SMTP so the pool slot is not held idle-in-transaction (#490).
    with Session(engine) as session:
        tenant = session.get(models.Tenant, tenant_id)
        reservation = session.get(models.Reservation, reservation_id)
        if not tenant or not reservation:
            logger.warning(
                "Post-visit thank-you skipped: tenant_id=%s reservation_id=%s not found",
                tenant_id,
                reservation_id,
            )
            return
        if not getattr(tenant, "post_visit_thank_you_email_enabled", False):
            logger.info(
                "Post-visit thank-you skipped: tenant_id=%s setting off",
                tenant_id,
            )
            return
        if reservation.thank_you_email_sent_at is not None:
            logger.info(
                "Post-visit thank-you skipped: reservation_id=%s already sent at %s",
                reservation_id,
                reservation.thank_you_email_sent_at,
            )
            return
        email = (reservation.customer_email or "").strip()
        if not email:
            logger.info(
                "Post-visit thank-you skipped: reservation_id=%s has no customer_email",
                reservation_id,
            )
            return
        has_tenant_smtp = bool(tenant.smtp_user and tenant.smtp_password)
        has_global_smtp = bool(settings.smtp_user and settings.smtp_password)
        if not has_tenant_smtp and not has_global_smtp:
            logger.warning(
                "Post-visit thank-you skipped: tenant_id=%s (name=%s) has no SMTP and global SMTP not set.",
                tenant_id,
                tenant.name,
            )
            return
        smtp_tenant = tenant if has_tenant_smtp else None
        base = (settings.public_app_base_url or "").rstrip("/")
        if not base:
            logger.warning(
                "Post-visit thank-you skipped: PUBLIC_APP_BASE_URL not set (tenant_id=%s)",
                tenant_id,
            )
            return
        feedback_url = f"{base}/feedback/{tenant_id}"
        if reservation.token:
            feedback_url = f"{feedback_url}?token={reservation.token}"
        review_url = (tenant.public_google_review_url or "").strip() or None
        customer_name = reservation.customer_name or ""
        session.expunge(tenant)
        session.expunge(reservation)

    try:
        ok = asyncio.run(
            email_svc.send_post_visit_thank_you(
                to_email=email,
                customer_name=customer_name,
                tenant=tenant,
                feedback_url=feedback_url,
                google_review_url=review_url,
                smtp_tenant=smtp_tenant,
                reservation=reservation,
            )
        )
    except Exception as e:
        logger.exception(
            "Post-visit thank-you email failed for reservation_id=%s: %s",
            reservation_id,
            e,
        )
        return

    if not ok:
        logger.warning(
            "Post-visit thank-you email returned False for reservation_id=%s",
            reservation_id,
        )
        return

    with Session(engine) as session:
        reservation = session.get(models.Reservation, reservation_id)
        if reservation is None:
            return
        reservation.thank_you_email_sent_at = datetime.now(timezone.utc)
        reservation.updated_at = datetime.now(timezone.utc)
        session.add(reservation)
        session.commit()
        logger.info(
            "Post-visit thank-you email sent for reservation_id=%s to %s",
            reservation_id,
            email,
        )


def _schedule_post_visit_thank_you(
    background_tasks: BackgroundTasks | None,
    tenant_id: int,
    reservation_id: int | None,
) -> None:
    """Queue thank-you send after finish; safe no-op when BackgroundTasks missing."""
    if background_tasks is None or reservation_id is None:
        return
    background_tasks.add_task(_send_post_visit_thank_you_background, tenant_id, reservation_id)


@app.post("/reservations")
def create_reservation(
    request: Request,
    body: models.ReservationCreate,
    current_user: Annotated[models.User | None, Depends(security.get_current_user_optional)],
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
    idempotency_key_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict:
    """Create a reservation. Authenticated: tenant from user. Public: tenant_id required in body.

    Optional Idempotency-Key (header preferred, or body.idempotency_key): replay returns the same
    reservation; same key with a materially different payload → 409 (#572).
    """
    from app.reservation_idempotency import (
        find_reservation_idempotency,
        get_replay_reservation,
        normalize_idempotency_key,
        reservation_create_request_hash,
    )

    if current_user:
        tenant_id = current_user.tenant_id
        data = body
    else:
        if body.tenant_id is None:
            raise HTTPException(
                status_code=400,
                detail=api_error_payload("tenant_id_required_for_booking", lang),
            )
        tenant_id = body.tenant_id
        data = body
    # Validate tenant exists
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=api_error_payload("tenant_not_found", lang))

    raw_key = idempotency_key_header if idempotency_key_header is not None else getattr(data, "idempotency_key", None)
    idem_key = normalize_idempotency_key(raw_key)
    if raw_key is not None and str(raw_key).strip() and idem_key == "":
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_idempotency_key", lang))

    try:
        res_date = _parse_reservation_date(data.reservation_date)
        res_time = _parse_reservation_time(data.reservation_time)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("invalid_reservation_datetime", lang),
        )

    try:
        phone_e164 = normalize_phone_e164(data.customer_phone, settings.default_phone_country)
    except ValueError:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))
    cust_email = None
    if data.customer_email is not None and str(data.customer_email).strip():
        try:
            cust_email = normalize_email_address(data.customer_email)
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))

    service_type = _normalize_reservation_service_type(getattr(data, "service_type", None))
    seating_pref = _normalize_seating_preference(getattr(data, "seating_preference", None))
    ah_raw = getattr(data, "allergies_has", None)
    ad_raw = getattr(data, "allergies_detail", None)
    allergies_has, allergies_detail = _normalize_allergies_for_booking(ah_raw, ad_raw)

    request_hash: str | None = None
    if idem_key:
        # Preferred floor enters the hash as sent; effective floor may be inferred later.
        request_hash = reservation_create_request_hash(
            tenant_id=tenant_id,
            customer_name=data.customer_name,
            customer_phone=phone_e164,
            customer_email=cust_email,
            reservation_date=data.reservation_date,
            reservation_time=data.reservation_time,
            party_size=data.party_size,
            client_notes=data.client_notes,
            customer_notes=getattr(data, "customer_notes", None),
            service_type=service_type,
            seating_preference=seating_pref,
            allergies_has=allergies_has,
            allergies_detail=allergies_detail,
            preferred_floor_id=getattr(data, "preferred_floor_id", None),
            guest_birthday_month=getattr(data, "guest_birthday_month", None),
            guest_birthday_day=getattr(data, "guest_birthday_day", None),
            guest_birthday_marketing_consent=getattr(data, "guest_birthday_marketing_consent", None),
            sms_marketing_consent=getattr(data, "sms_marketing_consent", None),
        )
        existing_ledger = find_reservation_idempotency(
            session, tenant_id=tenant_id, idempotency_key=idem_key
        )
        if existing_ledger:
            if existing_ledger.request_hash != request_hash:
                raise HTTPException(
                    status_code=409,
                    detail=api_error_payload("reservation_idempotency_conflict", lang),
                )
            replay = get_replay_reservation(
                session, tenant_id=tenant_id, ledger=existing_ledger
            )
            if replay is None:
                raise HTTPException(
                    status_code=409,
                    detail=api_error_payload("reservation_idempotency_orphan", lang),
                )
            return _reservation_to_dict(replay, session, include_client_tech=current_user is not None)

    # Reject past date/time (use business timezone if configured, else UTC)
    tz = ZoneInfo(tenant.timezone) if tenant.timezone else timezone.utc
    now_local = datetime.now(tz)
    if res_date < now_local.date():
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("reservation_date_must_be_today_or_future", lang),
        )
    max_ahead_date = now_local.date() + timedelta(days=366)
    if res_date > max_ahead_date:
        raise HTTPException(status_code=400, detail=api_error_payload("reservation_date_too_far", lang))
    res_dt = datetime.combine(res_date, res_time, tzinfo=tz)
    if not current_user:
        min_dt = now_local + timedelta(minutes=RESERVATION_PUBLIC_MIN_LEAD_MINUTES)
        if res_dt < min_dt:
            raise HTTPException(
                status_code=400,
                detail=api_error_payload(
                    "reservation_min_lead_time",
                    lang,
                    minutes=RESERVATION_PUBLIC_MIN_LEAD_MINUTES,
                ),
            )
    else:
        if res_dt <= now_local:
            raise HTTPException(
                status_code=400,
                detail=api_error_payload("reservation_time_must_be_future", lang),
            )
    bday_month: int | None = None
    bday_day: int | None = None
    bday_consent = False
    allow_public_birthday = current_user is not None or bool(
        getattr(tenant, "guest_birthday_capture_enabled", True)
    )
    if allow_public_birthday:
        raw_bm = getattr(data, "guest_birthday_month", None)
        raw_bd = getattr(data, "guest_birthday_day", None)
        if raw_bm is not None or raw_bd is not None:
            bday_month, bday_day = _normalize_guest_birthday(raw_bm, raw_bd, lang=lang)
        raw_consent = getattr(data, "guest_birthday_marketing_consent", None)
        marketing_on = bool(getattr(tenant, "guest_birthday_marketing_enabled", False))
        bday_consent = bool(raw_consent) if marketing_on and bday_month is not None else False
    sms_consent = False
    if bool(getattr(tenant, "sms_marketing_enabled", False)):
        sms_consent = bool(getattr(data, "sms_marketing_consent", None))
    _raise_if_reservation_time_invalid_for_opening_hours(
        session, tenant, res_date, res_time, service_type
    )
    bookable = _bookable_floors_for_public(session, tenant_id)
    matching = _bookable_floors_matching_seating(session, tenant_id, seating_pref)
    matching_ids = {f.id for f in matching if f.id is not None}
    bookable_ids = {f.id for f in bookable if f.id is not None}
    raw_pf = getattr(data, "preferred_floor_id", None)
    eff_floor: int | None = None
    if current_user:
        if raw_pf is not None:
            fl = session.exec(
                select(models.Floor).where(
                    models.Floor.id == raw_pf,
                    models.Floor.tenant_id == tenant_id,
                )
            ).first()
            if not fl:
                raise HTTPException(status_code=400, detail=api_error_payload("floor_not_found", lang))
            _validate_floor_seating_pair_or_raise(fl, seating_pref, lang)
            eff_floor = raw_pf
    else:
        if raw_pf is not None:
            if raw_pf not in bookable_ids:
                raise HTTPException(status_code=400, detail=api_error_payload("reservation_invalid_seating_area", lang))
            if raw_pf not in matching_ids:
                raise HTTPException(status_code=400, detail=api_error_payload("reservation_invalid_seating_area", lang))
            eff_floor = raw_pf
        elif len(matching) == 1:
            eff_floor = matching[0].id
        elif len(matching) >= 2:
            raise HTTPException(status_code=400, detail=api_error_payload("reservation_location_required", lang))
        elif len(bookable) >= 1 and len(matching) == 0:
            raise HTTPException(
                status_code=400, detail=api_error_payload("reservation_seating_no_matching_zone", lang)
            )
        else:
            eff_floor = None
    total_seats, total_tables = _reservable_capacity_for_tenant(
        session, tenant_id, res_date, tenant, res_time, floor_id=eff_floor
    )
    reserved_guests, reserved_parties = _demand_for_slot(
        session, tenant_id, res_date, res_time, exclude_reservation_id=None, floor_id=eff_floor
    )
    if reserved_guests + data.party_size > total_seats or reserved_parties + 1 > total_tables:
        raise HTTPException(
            status_code=400,
            detail=f"Slot is over capacity: {reserved_guests + data.party_size} guests / {reserved_parties + 1} parties for this time (max {total_seats} seats, {total_tables} tables).",
        )
    token_str = str(uuid4())
    client_ip = _client_ip_from_request(request)
    user_agent = (request.headers.get("user-agent") or "")[:512]
    reservation = models.Reservation(
        tenant_id=tenant_id,
        customer_name=data.customer_name,
        customer_phone=phone_e164,
        customer_email=cust_email,
        reservation_date=res_date,
        reservation_time=res_time,
        party_size=data.party_size,
        status=models.ReservationStatus.booked,
        token=token_str,
        client_notes=data.client_notes,
        customer_notes=getattr(data, "customer_notes", None),
        owner_notes=None,
        client_ip=client_ip,
        client_user_agent=user_agent or None,
        client_fingerprint=data.client_fingerprint,
        client_screen_width=data.client_screen_width,
        client_screen_height=data.client_screen_height,
        service_type=service_type,
        seating_preference=seating_pref,
        allergies_has=allergies_has,
        allergies_detail=allergies_detail,
        preferred_floor_id=eff_floor,
        locale=lang,
        guest_birthday_month=bday_month,
        guest_birthday_day=bday_day,
        guest_birthday_marketing_consent=bday_consent,
        sms_marketing_consent=sms_consent,
    )
    session.add(reservation)
    session.flush()
    if sms_consent:
        sms_marketing_svc.upsert_opt_in(
            session,
            tenant_id=tenant_id,
            phone=phone_e164,
            display_name=data.customer_name,
            default_country=settings.default_phone_country or "ES",
            commit=False,
        )
    if idem_key and request_hash:
        session.add(
            models.ReservationCreateIdempotency(
                tenant_id=tenant_id,
                idempotency_key=idem_key,
                reservation_id=reservation.id,
                request_hash=request_hash,
            )
        )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        if not idem_key or not request_hash:
            raise
        # Concurrent create with same key: return winner if payload matches.
        existing_ledger = find_reservation_idempotency(
            session, tenant_id=tenant_id, idempotency_key=idem_key
        )
        if existing_ledger and existing_ledger.request_hash == request_hash:
            replay = get_replay_reservation(
                session, tenant_id=tenant_id, ledger=existing_ledger
            )
            if replay is not None:
                return _reservation_to_dict(
                    replay, session, include_client_tech=current_user is not None
                )
        if existing_ledger and existing_ledger.request_hash != request_hash:
            raise HTTPException(
                status_code=409,
                detail=api_error_payload("reservation_idempotency_conflict", lang),
            )
        raise HTTPException(
            status_code=409,
            detail=api_error_payload("reservation_idempotency_orphan", lang),
        )
    session.refresh(reservation)
    # Send confirmation whenever customer email is present (staff or public; token only adds view/cancel link)
    if reservation.customer_email and reservation.customer_email.strip():
        background_tasks.add_task(_send_reservation_confirmation_background, tenant_id, reservation.id)
    out = _reservation_to_dict(reservation, session, include_client_tech=current_user is not None)
    publish_reservation_update(tenant_id, {"type": "new_reservation", "reservation": out})
    return out


@app.get("/reservations")
def list_reservations(
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    reservation_date: str | None = Query(None, description="Filter by date YYYY-MM-DD"),
    from_date: str | None = Query(None, description="Range start YYYY-MM-DD (inclusive)"),
    to_date: str | None = Query(None, description="Range end YYYY-MM-DD (inclusive)"),
    status: str | None = Query(None, description="Filter by status"),
    phone: str | None = Query(None, description="Search by phone (partial)"),
) -> list[dict]:
    """List reservations for the tenant. Staff only."""
    q = select(models.Reservation).where(models.Reservation.tenant_id == current_user.tenant_id)
    if from_date or to_date:
        try:
            fd = _parse_reservation_date(from_date) if from_date else None
            td = _parse_reservation_date(to_date) if to_date else None
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid from_date or to_date (use YYYY-MM-DD)")
        if fd and td and fd > td:
            raise HTTPException(status_code=400, detail="from_date must be <= to_date")
        if fd and td and (td - fd).days > 31:
            raise HTTPException(status_code=400, detail="Date range must be at most 31 days")
        if fd:
            q = q.where(models.Reservation.reservation_date >= fd)
        if td:
            q = q.where(models.Reservation.reservation_date <= td)
    elif reservation_date:
        try:
            d = _parse_reservation_date(reservation_date)
            q = q.where(models.Reservation.reservation_date == d)
        except ValueError:
            pass
    if status:
        q = q.where(models.Reservation.status == status)
    if phone and phone.strip():
        q = q.where(models.Reservation.customer_phone.contains(phone.strip()))
    q = q.order_by(models.Reservation.reservation_date, models.Reservation.reservation_time)
    reservations = session.exec(q).all()
    return [_reservation_to_dict(r, session, include_client_tech=True) for r in reservations]


@app.get("/waiting-list")
def list_waiting_list(
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    status: str | None = Query(None, description="Filter by status"),
    phone: str | None = Query(None, description="Search by phone (partial)"),
    active_only: bool = Query(True, description="When true, exclude seated/cancelled/no_show"),
    for_date: str | None = Query(
        None,
        description="YYYY-MM-DD host day: preferred_date match, or NULL preferred when for_date is today (tenant TZ)",
    ),
) -> list[dict]:
    """List waiting-list entries for the tenant. Staff only. Soft-deleted rows are omitted (#558)."""
    q = select(models.WaitingListEntry).where(
        models.WaitingListEntry.tenant_id == current_user.tenant_id,
        models.WaitingListEntry.deleted_at.is_(None),
    )
    if status:
        q = q.where(models.WaitingListEntry.status == status)
    elif active_only:
        q = q.where(
            models.WaitingListEntry.status.in_(
                [
                    models.WaitingListStatus.waiting,
                    models.WaitingListStatus.notified,
                ]
            )
        )
    if phone and phone.strip():
        q = q.where(models.WaitingListEntry.customer_phone.contains(phone.strip()))
    if for_date:
        try:
            day = _parse_reservation_date(for_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid for_date (use YYYY-MM-DD)")
        tenant = session.get(models.Tenant, current_user.tenant_id)
        tz = ZoneInfo(tenant.timezone) if tenant and tenant.timezone else timezone.utc
        today_local = datetime.now(timezone.utc).astimezone(tz).date()
        if day == today_local:
            q = q.where(
                (models.WaitingListEntry.preferred_date == day)
                | (models.WaitingListEntry.preferred_date.is_(None))
            )
        else:
            q = q.where(models.WaitingListEntry.preferred_date == day)
    q = q.order_by(models.WaitingListEntry.created_at)
    rows = session.exec(q).all()
    return [_waiting_list_entry_to_dict(r, include_client_tech=True) for r in rows]


@app.get("/reservations/host-calendar")
def get_reservations_host_calendar(
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD (inclusive)"),
    to_date: str = Query(..., description="End date YYYY-MM-DD (inclusive)"),
) -> dict:
    """Staff multi-day host calendar: bookings + waitlist bucketed by day (#579)."""
    try:
        fd = _parse_reservation_date(from_date)
        td = _parse_reservation_date(to_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid from_date or to_date (use YYYY-MM-DD)")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    if (td - fd).days > 31:
        raise HTTPException(status_code=400, detail="Date range must be at most 31 days")

    tenant = session.get(models.Tenant, current_user.tenant_id)
    tz = ZoneInfo(tenant.timezone) if tenant and tenant.timezone else timezone.utc
    today_local = datetime.now(timezone.utc).astimezone(tz).date()

    res_rows = session.exec(
        select(models.Reservation)
        .where(
            models.Reservation.tenant_id == current_user.tenant_id,
            models.Reservation.reservation_date >= fd,
            models.Reservation.reservation_date <= td,
            models.Reservation.status.in_(
                [
                    models.ReservationStatus.booked,
                    models.ReservationStatus.seated,
                ]
            ),
        )
        .order_by(models.Reservation.reservation_date, models.Reservation.reservation_time)
    ).all()

    wl_rows = session.exec(
        select(models.WaitingListEntry).where(
            models.WaitingListEntry.tenant_id == current_user.tenant_id,
            models.WaitingListEntry.deleted_at.is_(None),
            models.WaitingListEntry.status.in_(
                [
                    models.WaitingListStatus.waiting,
                    models.WaitingListStatus.notified,
                ]
            ),
        )
    ).all()

    days: list[dict] = []
    d = fd
    while d <= td:
        day_res = [
            _reservation_to_dict(r, session, include_client_tech=True)
            for r in res_rows
            if r.reservation_date == d
        ]
        day_wl: list[dict] = []
        for w in wl_rows:
            pref = getattr(w, "preferred_date", None)
            if pref == d:
                day_wl.append(_waiting_list_entry_to_dict(w, include_client_tech=True))
            elif pref is None and d == today_local:
                day_wl.append(_waiting_list_entry_to_dict(w, include_client_tech=True))
        days.append(
            {
                "date": d.isoformat(),
                "is_today": d == today_local,
                "reservations": day_res,
                "waitlist": day_wl,
            }
        )
        d += timedelta(days=1)

    return {
        "from_date": fd.isoformat(),
        "to_date": td.isoformat(),
        "today": today_local.isoformat(),
        "days": days,
    }


@app.post("/waiting-list")
def create_waiting_list_entry_staff(
    request: Request,
    body: models.WaitingListEntryCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Staff creates a waiting-list entry."""
    name, phone_e164, email_norm, party_size, notify_whatsapp, notify_email = (
        _waiting_list_create_fields(body, lang)
    )
    preferred_date = _waiting_list_preferred_date_from_body(body, lang)
    now = datetime.now(timezone.utc)
    row = models.WaitingListEntry(
        tenant_id=current_user.tenant_id,
        customer_name=name,
        customer_phone=phone_e164,
        customer_email=email_norm,
        party_size=party_size,
        status=models.WaitingListStatus.waiting,
        notify_whatsapp=notify_whatsapp,
        notify_email=notify_email,
        preferred_date=preferred_date,
        client_ip=_client_ip_from_request(request),
        client_user_agent=(request.headers.get("user-agent") or "")[:512] or None,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    out = _waiting_list_entry_to_dict(row, include_client_tech=True)
    publish_reservation_update(current_user.tenant_id, {"type": "waiting_list_update", "entry": out})
    return out


@app.put("/waiting-list/{entry_id}/status")
def update_waiting_list_status(
    entry_id: int,
    body: models.WaitingListStatusUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Update waiting-list entry status. Staff only.

    When status is seated, table_id is required and validated (#561).
    Soft-deleted / cancelled entries cannot be seated.
    """
    entry = session.exec(
        select(models.WaitingListEntry).where(
            models.WaitingListEntry.id == entry_id,
            models.WaitingListEntry.tenant_id == current_user.tenant_id,
            models.WaitingListEntry.deleted_at.is_(None),
        )
    ).first()
    if not entry:
        raise HTTPException(
            status_code=404, detail=api_error_payload("waiting_list_entry_not_found", lang)
        )
    now = datetime.now(timezone.utc)

    if body.status == models.WaitingListStatus.seated:
        if entry.status not in (
            models.WaitingListStatus.waiting,
            models.WaitingListStatus.notified,
        ):
            raise HTTPException(
                status_code=400, detail=api_error_payload("waiting_list_cannot_seat", lang)
            )
        if body.table_id is None or body.table_id <= 0:
            raise HTTPException(
                status_code=400, detail=api_error_payload("waiting_list_table_required", lang)
            )
        table = session.exec(
            select(models.Table).where(
                models.Table.id == body.table_id,
                models.Table.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not table:
            raise HTTPException(
                status_code=404, detail=api_error_payload("table_not_found", lang)
            )
        group_total = _group_total_seats(session, current_user.tenant_id, table)
        if group_total < entry.party_size:
            raise HTTPException(
                status_code=400, detail=api_error_payload("waiting_list_table_capacity", lang)
            )
        entry.table_id = body.table_id
        entry.seated_at = now
        entry.status = models.WaitingListStatus.seated
    else:
        entry.status = body.status
        if body.status == models.WaitingListStatus.notified:
            entry.notified_at = now

    entry.updated_at = now
    session.add(entry)
    session.commit()
    session.refresh(entry)
    out = _waiting_list_entry_to_dict(entry, include_client_tech=True)
    publish_reservation_update(current_user.tenant_id, {"type": "waiting_list_update", "entry": out})
    return out


@app.delete("/waiting-list/{entry_id}")
def soft_delete_waiting_list_entry(
    entry_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Soft-delete a waiting-list entry (staff Remove on /waiter). Keeps row for audit (#558)."""
    entry = session.exec(
        select(models.WaitingListEntry).where(
            models.WaitingListEntry.id == entry_id,
            models.WaitingListEntry.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not entry:
        raise HTTPException(
            status_code=404, detail=api_error_payload("waiting_list_entry_not_found", lang)
        )
    if entry.deleted_at is not None:
        raise HTTPException(
            status_code=400, detail=api_error_payload("waiting_list_already_deleted", lang)
        )
    now = datetime.now(timezone.utc)
    entry.deleted_at = now
    entry.deleted_by_user_id = current_user.id
    entry.updated_at = now
    session.add(entry)
    session.commit()
    session.refresh(entry)
    out = _waiting_list_entry_to_dict(entry, include_client_tech=True)
    publish_reservation_update(
        current_user.tenant_id, {"type": "waiting_list_update", "entry": out, "removed": True}
    )
    return out


@app.post("/waiting-list/{entry_id}/notify")
async def notify_waiting_list_entry(
    entry_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """
    Notify a waiting guest via opted-in WhatsApp and/or email, then mark notified (#551).
    When no channel prefs are set, marks notified only (staff verbal contact).
    """
    entry = session.exec(
        select(models.WaitingListEntry).where(
            models.WaitingListEntry.id == entry_id,
            models.WaitingListEntry.tenant_id == current_user.tenant_id,
            models.WaitingListEntry.deleted_at.is_(None),
        )
    ).first()
    if not entry:
        raise HTTPException(
            status_code=404, detail=api_error_payload("waiting_list_entry_not_found", lang)
        )
    if entry.status != models.WaitingListStatus.waiting:
        raise HTTPException(
            status_code=400, detail=api_error_payload("waiting_list_not_waiting", lang)
        )

    want_wa = bool(entry.notify_whatsapp)
    want_email = bool(entry.notify_email)
    phone = (entry.customer_phone or "").strip() or None
    email = (entry.customer_email or "").strip() or None
    tenant = session.get(models.Tenant, current_user.tenant_id)
    whatsapp_ok = whatsapp_svc.is_whatsapp_configured(tenant)
    email_ok = email_svc.smtp_credentials_configured(tenant)

    if want_wa and not phone:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("waiting_list_notify_whatsapp_needs_phone", lang),
        )
    if want_wa and not whatsapp_ok:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("waiting_list_whatsapp_not_configured", lang),
        )
    if want_email and not email:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("waiting_list_notify_email_needs_email", lang),
        )
    if want_email and not email_ok:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("waiting_list_email_not_configured", lang),
        )

    tenant_name = tenant.name if tenant else "Restaurant"
    customer_name = entry.customer_name
    party_size = entry.party_size
    entry_id_int = int(entry.id)
    tid = int(current_user.tenant_id) if current_user.tenant_id is not None else None
    if tenant is not None:
        session.expunge(tenant)
    release_db_session(session)

    email_sent = False
    whatsapp_sent = False
    if want_email and email:
        email_sent = await email_svc.send_waiting_list_ready(
            to_email=email,
            customer_name=customer_name,
            party_size=party_size,
            tenant_name=tenant_name,
            tenant=tenant,
            lang=lang,
        )
    if want_wa and phone:
        whatsapp_sent = await whatsapp_svc.send_waiting_list_ready_whatsapp_async(
            to_phone=phone,
            customer_name=customer_name,
            party_size=party_size,
            tenant_name=tenant_name,
            default_country=settings.default_phone_country or "ES",
            tenant=tenant,
        )

    if (want_email or want_wa) and not (email_sent or whatsapp_sent):
        raise HTTPException(
            status_code=503, detail=api_error_payload("waiting_list_notify_failed", lang)
        )

    now = datetime.now(timezone.utc)
    with Session(engine) as mark_session:
        row = mark_session.exec(
            select(models.WaitingListEntry).where(
                models.WaitingListEntry.id == entry_id_int,
                models.WaitingListEntry.tenant_id == tid,
            )
        ).first()
        if row is None:
            raise HTTPException(
                status_code=404, detail=api_error_payload("waiting_list_entry_not_found", lang)
            )
        row.status = models.WaitingListStatus.notified
        row.notified_at = now
        row.updated_at = now
        mark_session.add(row)
        mark_session.commit()
        mark_session.refresh(row)
        out = _waiting_list_entry_to_dict(row, include_client_tech=True)
        if tid is not None:
            publish_reservation_update(tid, {"type": "waiting_list_update", "entry": out})

    return {
        "entry": out,
        "email_sent": email_sent,
        "whatsapp_sent": whatsapp_sent,
        "marked_only": not (want_email or want_wa),
    }


@app.get("/reservations/prefill-by-phone")
def get_reservation_prefill_by_phone(
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
    phone: str = Query(..., min_length=1, description="Customer phone (partial match)"),
) -> dict:
    """Return the most recent reservation for this tenant matching the phone, for pre-filling a new reservation form. Staff only."""
    if not phone or not phone.strip():
        raise HTTPException(status_code=400, detail="Phone is required")
    q = (
        select(models.Reservation)
        .where(models.Reservation.tenant_id == current_user.tenant_id)
        .where(models.Reservation.customer_phone.contains(phone.strip()))
        .order_by(
            models.Reservation.reservation_date.desc(),
            models.Reservation.reservation_time.desc(),
        )
        .limit(1)
    )
    r = session.exec(q).first()
    if not r:
        raise HTTPException(status_code=404, detail="No previous reservation found for this phone")
    return _reservation_to_dict(r, session, include_client_tech=False)


@app.get("/reservations/book-calendar")
def get_reservation_book_calendar(
    tenant_id: int = Query(...),
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    session: Session = Depends(get_session),
) -> dict:
    """Public: per-day open/closed for a month from tenant opening hours (for book page calendar)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    _, last_day = monthrange(year, month)
    days: list[dict] = []
    for dom in range(1, last_day + 1):
        d = date(year, month, dom)
        windows = _opening_service_windows_for_date(session, tenant, d)
        if windows is None:
            state = "open"
        elif len(windows) == 0:
            state = "closed"
        else:
            state = "open"
        days.append({"date": d.isoformat(), "state": state})

    return {"year": year, "month": month, "days": days}


def _public_book_slot_cells_for_single_date(
    session: Session,
    tenant_id: int,
    tenant: models.Tenant,
    d: date,
    party_size: int,
    exclude_reservation_id: int | None,
    svc: str | None,
    tz: ZoneInfo,
    now_local: datetime,
    today_local: date,
    min_dt: datetime,
    max_book: date,
    floor_id: int | None = None,
) -> dict[str, str]:
    """Per time-slot state for one calendar day (same rules as book-week-slots)."""
    slot_step = _effective_reservation_slot_minutes(tenant)
    windows = _opening_service_windows_for_date(session, tenant, d)
    if windows is None:
        windows = [(time(8, 0), time(23, 0))]
    windows_f = _filter_windows_by_service(windows, svc)
    day_closed = len(windows) == 0 or len(windows_f) == 0
    allowed_times: set[time] = set()
    if not day_closed:
        allowed_times = set(_grid_slot_times_for_windows(windows_f, slot_step))
    times_sorted = sorted(allowed_times, key=lambda x: x.hour * 60 + x.minute)
    cells: dict[str, str] = {}
    for st in times_sorted:
        key = st.strftime("%H:%M")
        if d > max_book:
            cells[key] = "out_of_range"
            continue
        if day_closed:
            cells[key] = "closed_day"
            continue
        if st not in allowed_times:
            cells[key] = "out_of_hours"
            continue
        if d < today_local:
            cells[key] = "past"
            continue
        slot_dt = datetime.combine(d, st, tzinfo=tz)
        if slot_dt < min_dt:
            cells[key] = "past"
            continue
        total_seats, total_tables = _reservable_capacity_for_tenant(
            session, tenant_id, d, tenant, st, floor_id=floor_id
        )
        if total_tables < 1 or total_seats < party_size:
            cells[key] = "full"
            continue
        reserved_guests, reserved_parties = _demand_for_slot(
            session, tenant_id, d, st, exclude_reservation_id=exclude_reservation_id, floor_id=floor_id
        )
        if reserved_guests + party_size <= total_seats and reserved_parties + 1 <= total_tables:
            cells[key] = "available"
        else:
            cells[key] = "full"
    return cells


def _aggregate_public_day_slot_state(cells: dict[str, str]) -> str:
    """Single UI state for a day cell from per-slot states."""
    if not cells:
        return "closed_day"
    vals = set(cells.values())
    if "available" in vals:
        return "available"
    if vals == {"closed_day"}:
        return "closed_day"
    if vals == {"out_of_range"}:
        return "out_of_range"
    if "full" in vals:
        return "full"
    if vals <= {"past"}:
        return "past"
    if "past" in vals:
        return "past"
    return "out_of_hours"


def _monday_on_or_before(d: date) -> date:
    """ISO weekday: Monday=0 … Sunday=6."""
    return d - timedelta(days=d.weekday())


@app.get("/reservations/book-week-slots")
def get_reservation_book_week_slots(
    tenant_id: int = Query(...),
    week_anchor: str | None = Query(
        None,
        alias="week_anchor",
        description="Any date YYYY-MM-DD in the target week; Mon–Sun grid (tenant calendar). Omit = week containing today",
    ),
    party_size: int = Query(2, ge=1, le=100),
    exclude_reservation_id: int | None = Query(
        None,
        description="Exclude this reservation from demand (staff edit: current booking)",
    ),
    service: str | None = Query(
        None,
        description="Optional lunch|dinner to show only that service window when opening hours have a break",
    ),
    floor_id: int | None = Query(
        None,
        description="Optional seating zone: capacity and demand for that floor only",
    ),
    session: Session = Depends(get_session),
) -> dict:
    """Public: per-slot availability for a Mon–Sun grid (party size and capacity)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    svc: str | None = None
    if service and str(service).strip():
        svc = _normalize_reservation_service_type(str(service).strip())

    tz = ZoneInfo(tenant.timezone) if tenant.timezone else timezone.utc
    now_local = datetime.now(tz)
    today_local = now_local.date()
    min_dt = now_local + timedelta(minutes=RESERVATION_PUBLIC_MIN_LEAD_MINUTES)
    max_book = today_local + timedelta(days=366)

    if week_anchor and str(week_anchor).strip():
        try:
            anchor_day = _parse_reservation_date(str(week_anchor).strip())
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    else:
        anchor_day = today_local

    anchor_monday = _monday_on_or_before(anchor_day)

    slot_step = _effective_reservation_slot_minutes(tenant)
    all_slot_times: set[time] = set()
    for i in range(7):
        d = anchor_monday + timedelta(days=i)
        windows = _opening_service_windows_for_date(session, tenant, d)
        if windows is None:
            windows = [(time(8, 0), time(23, 0))]
        if len(windows) == 0:
            continue
        windows = _filter_windows_by_service(windows, svc)
        if len(windows) == 0:
            continue
        for st in _grid_slot_times_for_windows(windows, slot_step):
            all_slot_times.add(st)

    times_sorted = sorted(all_slot_times, key=lambda x: x.hour * 60 + x.minute)
    time_strings = [t.strftime("%H:%M") for t in times_sorted]

    days_out: list[dict] = []
    for i in range(7):
        d = anchor_monday + timedelta(days=i)
        cells: dict[str, str] = {}
        windows = _opening_service_windows_for_date(session, tenant, d)
        if windows is None:
            windows = [(time(8, 0), time(23, 0))]
        windows_f = _filter_windows_by_service(windows, svc)
        day_closed = len(windows) == 0 or len(windows_f) == 0
        allowed_times = set()
        if not day_closed:
            allowed_times = set(_grid_slot_times_for_windows(windows_f, slot_step))

        for st in times_sorted:
            key = st.strftime("%H:%M")
            if d > max_book:
                cells[key] = "out_of_range"
                continue
            if day_closed:
                cells[key] = "closed_day"
                continue
            if st not in allowed_times:
                cells[key] = "out_of_hours"
                continue
            if d < today_local:
                cells[key] = "past"
                continue
            slot_dt = datetime.combine(d, st, tzinfo=tz)
            if slot_dt < min_dt:
                cells[key] = "past"
                continue

            total_seats, total_tables = _reservable_capacity_for_tenant(
                session, tenant_id, d, tenant, st, floor_id=floor_id
            )
            if total_tables < 1 or total_seats < party_size:
                cells[key] = "full"
                continue

            reserved_guests, reserved_parties = _demand_for_slot(
                session, tenant_id, d, st, exclude_reservation_id=exclude_reservation_id, floor_id=floor_id
            )
            if reserved_guests + party_size <= total_seats and reserved_parties + 1 <= total_tables:
                cells[key] = "available"
            else:
                cells[key] = "full"

        days_out.append({"date": d.isoformat(), "cells": cells})

    earliest_week_monday = _monday_on_or_before(today_local)

    return {
        "week_start": anchor_monday.isoformat(),
        "earliest_week_monday": earliest_week_monday.isoformat(),
        "times": time_strings,
        "days": days_out,
    }


@app.get("/reservations/book-month-day-states")
def get_reservation_book_month_day_states(
    tenant_id: int = Query(...),
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    party_size: int = Query(2, ge=1, le=100),
    exclude_reservation_id: int | None = Query(
        None,
        description="Exclude this reservation from demand (staff edit: current booking)",
    ),
    service: str | None = Query(
        None,
        description="Optional lunch|dinner when opening hours have a break",
    ),
    floor_id: int | None = Query(
        None,
        description="Optional seating zone: capacity for that floor only",
    ),
    session: Session = Depends(get_session),
) -> dict:
    """Public: per-day aggregate slot state for a month (month calendar cells)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    svc: str | None = None
    if service and str(service).strip():
        svc = _normalize_reservation_service_type(str(service).strip())

    tz = ZoneInfo(tenant.timezone) if tenant.timezone else timezone.utc
    now_local = datetime.now(tz)
    today_local = now_local.date()
    min_dt = now_local + timedelta(minutes=RESERVATION_PUBLIC_MIN_LEAD_MINUTES)
    max_book = today_local + timedelta(days=366)

    _, last_day = monthrange(year, month)
    days_out: list[dict] = []
    for dom in range(1, last_day + 1):
        d = date(year, month, dom)
        cells = _public_book_slot_cells_for_single_date(
            session,
            tenant_id,
            tenant,
            d,
            party_size,
            exclude_reservation_id,
            svc,
            tz,
            now_local,
            today_local,
            min_dt,
            max_book,
            floor_id=floor_id,
        )
        days_out.append({"date": d.isoformat(), "state": _aggregate_public_day_slot_state(cells)})

    return {"year": year, "month": month, "days": days_out}


@app.get("/reservations/book-day-slots")
def get_reservation_book_day_slots(
    tenant_id: int = Query(...),
    date_str: str = Query(..., alias="date", description="Reservation date YYYY-MM-DD"),
    party_size: int = Query(2, ge=1, le=100),
    exclude_reservation_id: int | None = Query(
        None,
        description="Exclude this reservation from demand (staff edit: current booking)",
    ),
    service: str | None = Query(
        None,
        description="Optional lunch|dinner when opening hours have a break",
    ),
    floor_id: int | None = Query(
        None,
        description="Optional seating zone: capacity for that floor only",
    ),
    session: Session = Depends(get_session),
) -> dict:
    """Public: time rows for one day (dropdown after date pick on book page)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    svc: str | None = None
    if service and str(service).strip():
        svc = _normalize_reservation_service_type(str(service).strip())

    try:
        d = _parse_reservation_date(str(date_str).strip())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    tz = ZoneInfo(tenant.timezone) if tenant.timezone else timezone.utc
    now_local = datetime.now(tz)
    today_local = now_local.date()
    min_dt = now_local + timedelta(minutes=RESERVATION_PUBLIC_MIN_LEAD_MINUTES)
    max_book = today_local + timedelta(days=366)

    cells = _public_book_slot_cells_for_single_date(
        session,
        tenant_id,
        tenant,
        d,
        party_size,
        exclude_reservation_id,
        svc,
        tz,
        now_local,
        today_local,
        min_dt,
        max_book,
        floor_id=floor_id,
    )
    times_sorted = sorted(cells.keys(), key=lambda k: int(k[:2]) * 60 + int(k[3:5]))
    return {"date": d.isoformat(), "times": times_sorted, "cells": cells}


@app.get("/reservations/next-available")
def get_next_available_reservation_time(
    tenant_id: int = Query(...),
    date_str: str = Query(..., alias="date"),
    party_size: int = Query(2, ge=1, le=100, description="Party size for capacity check"),
    min_lead_minutes: int = Query(
        10,
        ge=0,
        le=240,
        description="Earliest slot must be at least this many minutes from now (use 0 for staff tools)",
    ),
    service: str | None = Query(None, description="Optional lunch|dinner for split opening hours"),
    floor_id: int | None = Query(None, description="Optional seating zone: capacity for that floor only"),
    session: Session = Depends(get_session),
) -> dict:
    """Public: find the next slot with capacity (by seats and table count)."""
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    svc: str | None = None
    if service and str(service).strip():
        svc = _normalize_reservation_service_type(str(service).strip())

    tz = ZoneInfo(tenant.timezone) if tenant.timezone else timezone.utc
    now_local = datetime.now(tz)
    min_dt = now_local + timedelta(minutes=min_lead_minutes)

    try:
        check_date = _parse_reservation_date(date_str)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    slot_step = _effective_reservation_slot_minutes(tenant)
    for day_offset in range(8):
        d = check_date + timedelta(days=day_offset)
        windows = _opening_service_windows_for_date(session, tenant, d)
        if windows is None:
            windows = [(time(8, 0), time(23, 0))]
        if len(windows) == 0:
            continue
        windows = _filter_windows_by_service(windows, svc)
        if len(windows) == 0:
            continue

        for slot_time in _grid_slot_times_for_windows(windows, slot_step):
            slot_dt = datetime.combine(d, slot_time, tzinfo=tz)
            if slot_dt < min_dt:
                continue

            total_seats, total_tables = _reservable_capacity_for_tenant(
                session, tenant_id, d, tenant, slot_time, floor_id=floor_id
            )
            if total_tables < 1 or total_seats < party_size:
                continue

            reserved_guests, reserved_parties = _demand_for_slot(
                session, tenant_id, d, slot_time, exclude_reservation_id=None, floor_id=floor_id
            )
            if reserved_guests + party_size <= total_seats and reserved_parties + 1 <= total_tables:
                return {
                    "date": d.isoformat(),
                    "time": slot_time.strftime("%H:%M"),
                }

    raise HTTPException(status_code=404, detail="No available time slots found")


@app.get("/reservations/by-token")
def get_reservation_by_token(
    token: str = Query(..., description="Reservation token from booking confirmation"),
    session: Session = Depends(get_session),
) -> dict:
    """Public: get one reservation by token (for view/cancel)."""
    reservation = session.exec(
        select(models.Reservation).where(models.Reservation.token == token)
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return _reservation_to_dict(reservation, session)


@app.get("/reservations/{reservation_id}")
def get_reservation(
    reservation_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get one reservation by id. Staff only."""
    reservation = session.exec(
        select(models.Reservation).where(
            models.Reservation.id == reservation_id,
            models.Reservation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return _reservation_to_dict(reservation, session, include_client_tech=True)


@app.put("/reservations/{reservation_id}")
def update_reservation(
    reservation_id: int,
    body: models.ReservationUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Update reservation. Only when status is booked. Staff only."""
    reservation = session.exec(
        select(models.Reservation).where(
            models.Reservation.id == reservation_id,
            models.Reservation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation.status != models.ReservationStatus.booked:
        raise HTTPException(status_code=400, detail="Can only edit reservations that are booked")
    if body.customer_name is not None:
        reservation.customer_name = body.customer_name
    if body.customer_phone is not None:
        try:
            reservation.customer_phone = normalize_phone_e164(
                body.customer_phone, settings.default_phone_country
            )
        except ValueError:
            raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))
    if body.customer_email is not None:
        if not str(body.customer_email).strip():
            reservation.customer_email = None
        else:
            try:
                reservation.customer_email = normalize_email_address(body.customer_email)
            except ValueError:
                raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))
    if body.client_notes is not None:
        reservation.client_notes = body.client_notes
    if body.customer_notes is not None:
        reservation.customer_notes = body.customer_notes
    if body.owner_notes is not None:
        reservation.owner_notes = body.owner_notes
    if body.delay_notice is not None:
        reservation.delay_notice = body.delay_notice
    if body.reservation_date is not None:
        reservation.reservation_date = _parse_reservation_date(body.reservation_date)
    if body.reservation_time is not None:
        reservation.reservation_time = _parse_reservation_time(body.reservation_time)
    if body.party_size is not None:
        reservation.party_size = body.party_size
    upd = body.model_dump(exclude_unset=True)
    if "service_type" in upd:
        reservation.service_type = (
            _normalize_reservation_service_type(body.service_type) if body.service_type else None
        )
    if "seating_preference" in upd:
        reservation.seating_preference = (
            _normalize_seating_preference(body.seating_preference) if body.seating_preference else None
        )
    if "allergies_has" in upd:
        reservation.allergies_has = bool(body.allergies_has)
    if "allergies_detail" in upd:
        reservation.allergies_detail = (body.allergies_detail or "").strip() or None
    if "preferred_floor_id" in upd:
        if body.preferred_floor_id is None:
            reservation.preferred_floor_id = None
        else:
            fl = session.exec(
                select(models.Floor).where(
                    models.Floor.id == body.preferred_floor_id,
                    models.Floor.tenant_id == current_user.tenant_id,
                )
            ).first()
            if not fl:
                raise HTTPException(status_code=400, detail=api_error_payload("floor_not_found", lang))
            _validate_floor_seating_pair_or_raise(fl, reservation.seating_preference, lang)
            reservation.preferred_floor_id = body.preferred_floor_id
    if (
        "guest_birthday_month" in upd
        or "guest_birthday_day" in upd
        or "guest_birthday_marketing_consent" in upd
    ):
        bm = (
            body.guest_birthday_month
            if "guest_birthday_month" in upd
            else reservation.guest_birthday_month
        )
        bd = (
            body.guest_birthday_day
            if "guest_birthday_day" in upd
            else reservation.guest_birthday_day
        )
        if "guest_birthday_month" in upd and "guest_birthday_day" in upd:
            bm, bd = body.guest_birthday_month, body.guest_birthday_day
        elif "guest_birthday_month" in upd and body.guest_birthday_month is None:
            bm, bd = None, None
        elif "guest_birthday_day" in upd and body.guest_birthday_day is None:
            bm, bd = None, None
        nm, nd = _normalize_guest_birthday(bm, bd, lang=lang)
        reservation.guest_birthday_month = nm
        reservation.guest_birthday_day = nd
        tenant_for_bday = session.get(models.Tenant, reservation.tenant_id)
        marketing_on = bool(
            getattr(tenant_for_bday, "guest_birthday_marketing_enabled", False)
            if tenant_for_bday
            else False
        )
        if "guest_birthday_marketing_consent" in upd:
            reservation.guest_birthday_marketing_consent = (
                bool(body.guest_birthday_marketing_consent)
                if marketing_on and nm is not None
                else False
            )
        elif not marketing_on or nm is None:
            reservation.guest_birthday_marketing_consent = False
    ah_ok, ad_ok = _normalize_allergies_for_booking(
        reservation.allergies_has, reservation.allergies_detail
    )
    reservation.allergies_has = ah_ok
    reservation.allergies_detail = ad_ok
    # Drop zone if it no longer matches seating (e.g. staff changed indoor/terrace without sending preferred_floor_id).
    if reservation.preferred_floor_id is not None:
        fl_pf = session.get(models.Floor, reservation.preferred_floor_id)
        if not fl_pf or fl_pf.tenant_id != current_user.tenant_id:
            reservation.preferred_floor_id = None
        elif not _floor_matches_seating_preference(fl_pf, reservation.seating_preference):
            reservation.preferred_floor_id = None
    tenant = session.get(models.Tenant, reservation.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tz = ZoneInfo(tenant.timezone) if tenant.timezone else timezone.utc
    now_local = datetime.now(tz)
    max_ahead_date = now_local.date() + timedelta(days=366)
    if reservation.reservation_date and reservation.reservation_date > max_ahead_date:
        raise HTTPException(status_code=400, detail=api_error_payload("reservation_date_too_far", lang))
    _raise_if_reservation_time_invalid_for_opening_hours(
        session,
        tenant,
        reservation.reservation_date,
        reservation.reservation_time,
        reservation.service_type,
    )
    cap_floor = reservation.preferred_floor_id
    total_seats, total_tables = _reservable_capacity_for_tenant(
        session,
        current_user.tenant_id,
        reservation.reservation_date,
        tenant,
        reservation.reservation_time,
        floor_id=cap_floor,
    )
    reserved_guests, reserved_parties = _demand_for_slot(
        session,
        current_user.tenant_id,
        reservation.reservation_date,
        reservation.reservation_time,
        exclude_reservation_id=reservation_id,
        floor_id=cap_floor,
    )
    if reserved_guests + reservation.party_size > total_seats or reserved_parties + 1 > total_tables:
        raise HTTPException(
            status_code=400,
            detail=f"Slot is over capacity: {reserved_guests + reservation.party_size} guests / {reserved_parties + 1} parties for this time (max {total_seats} seats, {total_tables} tables).",
        )
    reservation.updated_at = datetime.now(timezone.utc)
    session.add(reservation)
    session.commit()
    session.refresh(reservation)
    out = _reservation_to_dict(reservation, session, include_client_tech=True)
    publish_reservation_update(current_user.tenant_id, {"type": "reservation_updated", "reservation": out})
    return out


@app.put("/reservations/{reservation_id}/status")
def update_reservation_status(
    reservation_id: int,
    body: models.ReservationStatusUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
) -> dict:
    """Update reservation status (e.g. cancel, seat, finish). Staff only."""
    reservation = session.exec(
        select(models.Reservation).where(
            models.Reservation.id == reservation_id,
            models.Reservation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    became_finished = False
    if body.status == models.ReservationStatus.cancelled:
        reservation.status = models.ReservationStatus.cancelled
        reservation.table_id = None
        reservation.seated_at = None
    elif body.status == models.ReservationStatus.no_show:
        reservation.status = models.ReservationStatus.no_show
        reservation.table_id = None
        reservation.seated_at = None
    elif body.status == models.ReservationStatus.finished:
        _mark_reservation_finished(reservation)
        became_finished = True
    else:
        reservation.status = body.status
    reservation.updated_at = datetime.now(timezone.utc)
    session.add(reservation)
    session.commit()
    session.refresh(reservation)
    if became_finished:
        _schedule_post_visit_thank_you(background_tasks, current_user.tenant_id, reservation.id)
    out = _reservation_to_dict(reservation, session, include_client_tech=True)
    publish_reservation_update(current_user.tenant_id, {"type": "reservation_status", "reservation": out})
    return out


@app.put("/reservations/{reservation_id}/seat")
def seat_reservation(
    reservation_id: int,
    body: models.ReservationSeat,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Assign table to reservation (seat the party). Staff only."""
    reservation = session.exec(
        select(models.Reservation).where(
            models.Reservation.id == reservation_id,
            models.Reservation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation.status != models.ReservationStatus.booked:
        raise HTTPException(status_code=400, detail="Reservation must be booked to seat")
    table = session.exec(
        select(models.Table).where(
            models.Table.id == body.table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    group_total = _group_total_seats(session, current_user.tenant_id, table)
    if group_total < reservation.party_size:
        raise HTTPException(status_code=400, detail="Table capacity is less than party size")
    if table.floor_id is not None:
        fl = session.get(models.Floor, table.floor_id)
        if fl and fl.tenant_id == current_user.tenant_id:
            _validate_floor_seating_pair_or_raise(fl, getattr(reservation, "seating_preference", None), lang)
    member_ids = _group_member_table_ids(session, current_user.tenant_id, table)
    if any((mt := session.get(models.Table, mid)) and mt.is_active for mid in member_ids):
        raise HTTPException(
            status_code=400,
            detail="Table has an active ordering session; close the table or finish orders before seating a reservation here.",
        )
    # Check no member table already occupied or reserved by another
    for mid in member_ids:
        active_order = session.exec(
            select(models.Order).where(
                models.Order.table_id == mid,
                models.Order.status.in_(
                    [
                        models.OrderStatus.pending,
                        models.OrderStatus.preparing,
                        models.OrderStatus.ready,
                        models.OrderStatus.partially_delivered,
                    ]
                ),
            )
        ).first()
        if active_order:
            raise HTTPException(status_code=400, detail="Table is already occupied")
        other_reserved = session.exec(
            select(models.Reservation).where(
                models.Reservation.table_id == mid,
                models.Reservation.status == models.ReservationStatus.booked,
                models.Reservation.id != reservation_id,
            )
        ).first()
        if other_reserved:
            raise HTTPException(status_code=400, detail="Table is already reserved")
    reservation.table_id = body.table_id
    reservation.status = models.ReservationStatus.seated
    reservation.seated_at = datetime.now(timezone.utc)
    reservation.updated_at = reservation.seated_at
    session.add(reservation)
    session.commit()
    session.refresh(reservation)
    out = _reservation_to_dict(reservation, session, include_client_tech=True)
    publish_reservation_update(current_user.tenant_id, {"type": "reservation_seated", "reservation": out})
    return out


def _mark_reservation_finished(reservation: models.Reservation) -> None:
    """Set reservation to finished and clear table assignment. Caller commits and publishes."""
    reservation.status = models.ReservationStatus.finished
    reservation.table_id = None
    reservation.seated_at = None
    reservation.updated_at = datetime.now(timezone.utc)


@app.put("/reservations/{reservation_id}/finish")
def finish_reservation(
    reservation_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
) -> dict:
    """Clear table assignment and mark reservation finished. Staff only."""
    reservation = session.exec(
        select(models.Reservation).where(
            models.Reservation.id == reservation_id,
            models.Reservation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    _mark_reservation_finished(reservation)
    session.add(reservation)
    session.commit()
    session.refresh(reservation)
    _schedule_post_visit_thank_you(background_tasks, current_user.tenant_id, reservation.id)
    out = _reservation_to_dict(reservation, session, include_client_tech=True)
    publish_reservation_update(current_user.tenant_id, {"type": "reservation_finished", "reservation": out})
    return out


@app.put("/reservations/{reservation_id}/cancel")
def cancel_reservation_public(
    reservation_id: int,
    token: str = Query(..., description="Reservation token"),
    session: Session = Depends(get_session),
) -> dict:
    """Public: cancel reservation with token."""
    reservation = session.exec(
        select(models.Reservation).where(
            models.Reservation.id == reservation_id,
            models.Reservation.token == token,
        )
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation.status == models.ReservationStatus.cancelled:
        return _reservation_to_dict(reservation, session)
    reservation.status = models.ReservationStatus.cancelled
    reservation.table_id = None
    reservation.seated_at = None
    reservation.updated_at = datetime.now(timezone.utc)
    session.add(reservation)
    session.commit()
    session.refresh(reservation)
    out = _reservation_to_dict(reservation, session)
    publish_reservation_update(reservation.tenant_id, {"type": "reservation_cancelled", "reservation": out})
    return out


@app.put("/reservations/{reservation_id}/public")
def update_reservation_public(
    request: Request,
    reservation_id: int,
    token: str = Query(..., description="Reservation token from booking confirmation"),
    body: models.PublicReservationUpdate | None = Body(None),
    session: Session = Depends(get_session),
) -> dict:
    """Public: update reservation by token (delay notice, reservation notes, customer notes). Only when status is booked."""
    reservation = session.exec(
        select(models.Reservation).where(
            models.Reservation.id == reservation_id,
            models.Reservation.token == token,
        )
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation.status != models.ReservationStatus.booked:
        raise HTTPException(status_code=400, detail="Can only update a booked reservation")
    if body:
        if body.delay_notice is not None:
            _dn = body.delay_notice.strip() if isinstance(body.delay_notice, str) else ""
            if _dn:
                _enforce_reservation_delay_notice_rate_limit(request, reservation_id)
            reservation.delay_notice = _dn if _dn else None
        if body.client_notes is not None:
            reservation.client_notes = body.client_notes.strip() if isinstance(body.client_notes, str) and body.client_notes.strip() else None
        if body.customer_notes is not None:
            reservation.customer_notes = body.customer_notes.strip() if isinstance(body.customer_notes, str) and body.customer_notes.strip() else None
    reservation.updated_at = datetime.now(timezone.utc)
    session.add(reservation)
    session.commit()
    session.refresh(reservation)
    out = _reservation_to_dict(reservation, session)
    publish_reservation_update(reservation.tenant_id, {"type": "reservation_updated", "reservation": out})
    return out


@app.post("/reservations/{reservation_id}/send-reminder")
async def send_reservation_reminder(
    reservation_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.RESERVATION_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Send a reminder for an upcoming reservation via email and/or WhatsApp. Staff only.
    Requires at least one of customer_email or customer_phone (when WhatsApp is configured)."""
    reservation = session.exec(
        select(models.Reservation).where(
            models.Reservation.id == reservation_id,
            models.Reservation.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation.status != models.ReservationStatus.booked:
        raise HTTPException(status_code=400, detail="Can only send reminders for booked reservations")

    has_email = bool(reservation.customer_email and reservation.customer_email.strip())
    has_phone = bool(reservation.customer_phone and reservation.customer_phone.strip())
    tenant = session.get(models.Tenant, reservation.tenant_id)
    whatsapp_ok = whatsapp_svc.is_whatsapp_configured(tenant)

    if not has_email and not (has_phone and whatsapp_ok):
        raise HTTPException(
            status_code=400,
            detail="Reservation has no email address and no phone for WhatsApp reminder (or WhatsApp is not configured)",
        )

    tenant_name = tenant.name if tenant else "Restaurant"
    date_str = reservation.reservation_date.isoformat() if reservation.reservation_date else ""
    time_str = reservation.reservation_time.strftime("%H:%M") if reservation.reservation_time else ""
    default_country = settings.default_phone_country or "ES"
    customer_name = reservation.customer_name
    party_size = reservation.party_size
    customer_email = reservation.customer_email.strip() if has_email else None
    customer_phone = reservation.customer_phone.strip() if has_phone else None
    view_url = None
    if reservation.token and settings.public_app_base_url:
        base = settings.public_app_base_url.rstrip("/")
        view_url = f"{base}/reservation?token={reservation.token}"
    if tenant is not None:
        session.expunge(tenant)
    # Capture id then release pool slot before SMTP/WhatsApp I/O (#490).
    rid = int(reservation.id)
    tid = int(current_user.tenant_id) if current_user.tenant_id is not None else None
    release_db_session(session)

    email_sent = False
    whatsapp_sent = False
    to_email = customer_email
    to_phone = None

    if has_email and customer_email:
        ok = await email_svc.send_reservation_reminder(
            to_email=customer_email,
            customer_name=customer_name,
            reservation_date=date_str,
            reservation_time=time_str,
            party_size=party_size,
            tenant_name=tenant_name,
            view_url=view_url,
            tenant=tenant,
            reservation=None,
        )
        email_sent = ok

    if has_phone and whatsapp_ok and customer_phone:
        ok_wa = await whatsapp_svc.send_reservation_reminder_whatsapp_async(
            to_phone=customer_phone,
            customer_name=customer_name,
            reservation_date=date_str,
            reservation_time=time_str,
            party_size=party_size,
            tenant_name=tenant_name,
            default_country=default_country,
            tenant=tenant,
            view_url=view_url,
        )
        whatsapp_sent = ok_wa
        if ok_wa:
            to_phone = normalize_phone_to_e164(customer_phone, default_country)

    attempted_email = has_email
    attempted_wa = bool(has_phone and whatsapp_ok)
    delivered = email_sent or whatsapp_sent
    if (attempted_email or attempted_wa) and not delivered:
        raise HTTPException(
            status_code=503,
            detail=email_svc.reminder_send_failure_message(
                attempted_email,
                email_sent,
                attempted_wa,
                whatsapp_sent,
                tenant,
            ),
        )

    # Mark both reminder slots as sent so the autonomous heartbeat won't send again
    now_utc = datetime.now(timezone.utc)
    with Session(engine) as mark_session:
        row = mark_session.exec(
            select(models.Reservation).where(
                models.Reservation.id == rid,
                models.Reservation.tenant_id == tid,
            )
        ).first()
        if row is None:
            raise HTTPException(status_code=404, detail="Reservation not found")
        row.reminder_24h_sent_at = now_utc
        row.reminder_2h_sent_at = now_utc
        mark_session.add(row)
        mark_session.commit()

    return {
        "email_sent": email_sent,
        "whatsapp_sent": whatsapp_sent,
        "to_email": to_email,
        "to_phone": to_phone,
    }


# ============ TABLE SESSION MANAGEMENT ============


@app.post("/tables/{table_id}/activate")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def activate_table(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_ACTIVATE))],
    session: Session = Depends(get_session),
) -> dict:
    """
    Activate a table for ordering.
    Generates a PIN; no order is created until the first item is added via the menu.
    """
    import secrets

    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    # Generate a cryptographically random 4-digit PIN
    pin = str(secrets.randbelow(9000) + 1000)

    # Activate table only; order is created when customer adds first items via POST /menu/.../order
    table.order_pin = pin
    table.is_active = True
    table.active_order_id = None
    table.activated_at = datetime.now(timezone.utc)

    session.commit()
    session.refresh(table)

    return JSONResponse(content={
        "id": table.id,
        "name": table.name,
        "pin": pin,
        "is_active": True,
        "active_order_id": None,
        "activated_at": table.activated_at.isoformat() if table.activated_at else None,
    })


@app.post("/tables/{table_id}/close")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def close_table(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_ACTIVATE))],
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    body: models.StrictMustPayOverrideBody | None = Body(default=None),
) -> dict:
    """
    Close a table session.
    Clears the PIN and deactivates the table. Deletes the active order if it has no items.
    Finishes any seated reservation on this table so floor status matches staff closing the session.
    When strict must-pay-to-close is on, unpaid billable active orders block close (#465).
    """
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    override_pw = body.override_password if body else None

    # If there is an active order with no (active) items, delete it so we don't keep empty orders
    if table.active_order_id:
        order = session.get(models.Order, table.active_order_id)
        if order:
            all_items = session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == order.id)
            ).all()
            active_count = sum(
                1 for it in all_items
                if not it.removed_by_customer and it.removed_by_user_id is None and it.status != models.OrderItemStatus.cancelled
            )
            if active_count == 0:
                for it in all_items:
                    session.delete(it)
                session.delete(order)
            else:
                tenant = session.get(models.Tenant, current_user.tenant_id)
                strict_must_pay_svc.enforce_or_override(
                    session=session,
                    tenant=tenant,
                    current_user=current_user,
                    order=order,
                    override_password=override_pw,
                    action="table_close",
                )

    # Clear session data
    table.order_pin = None
    table.is_active = False
    table.active_order_id = None

    seated_at_table = session.exec(
        select(models.Reservation).where(
            models.Reservation.tenant_id == current_user.tenant_id,
            models.Reservation.table_id == table_id,
            models.Reservation.status == models.ReservationStatus.seated,
        )
    ).all()
    finished_reservation_ids: list[int] = []
    for res in seated_at_table:
        _mark_reservation_finished(res)
        session.add(res)
        if res.id is not None:
            finished_reservation_ids.append(res.id)

    session.commit()
    session.refresh(table)

    for rid in finished_reservation_ids:
        r = session.get(models.Reservation, rid)
        if r:
            out = _reservation_to_dict(r, session, include_client_tech=True)
            publish_reservation_update(
                current_user.tenant_id, {"type": "reservation_finished", "reservation": out}
            )
            _schedule_post_visit_thank_you(background_tasks, current_user.tenant_id, rid)

    # Drop ephemeral shared draft cart for this table
    table_cart_svc.clear_cart(get_redis(), table_id)

    # Notify connected customers via WebSocket that the table has been closed
    publish_order_update(
        tenant_id=current_user.tenant_id,
        order_data={"type": "table_closed", "table_id": table_id},
        table_id=table_id,
    )

    return JSONResponse(content={
        "id": table.id,
        "name": table.name,
        "is_active": False,
        "message": "Table closed successfully",
    })


@app.post("/tables/{table_id}/regenerate-pin")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def regenerate_table_pin(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_ACTIVATE))],
    session: Session = Depends(get_session),
) -> dict:
    """
    Generate a new PIN for an active table without closing it.
    Useful when staff suspects PIN has been shared.
    """
    import secrets

    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    if not table.is_active:
        raise HTTPException(status_code=400, detail="Table is not active. Activate it first.")

    # Generate a cryptographically random 4-digit PIN
    pin = str(secrets.randbelow(9000) + 1000)
    table.order_pin = pin

    session.commit()
    session.refresh(table)

    return JSONResponse(content={
        "id": table.id,
        "name": table.name,
        "pin": pin,
        "is_active": True,
    })


@app.put("/tables/{table_id}/assign-waiter")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def assign_waiter_to_table(
    request: Request,
    table_id: int,
    body: dict,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Assign a waiter to a specific table. Send waiter_id=null to unassign."""
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    waiter_id = body.get("waiter_id")
    if waiter_id is not None:
        waiter = session.exec(
            select(models.User).where(
                models.User.id == waiter_id,
                models.User.tenant_id == current_user.tenant_id,
                models.User.role == models.UserRole.waiter,
            )
        ).first()
        if not waiter:
            raise HTTPException(status_code=400, detail="Waiter not found or not a waiter role")
        table.assigned_waiter_id = waiter.id
    else:
        table.assigned_waiter_id = None

    session.add(table)
    session.commit()
    session.refresh(table)

    # Resolve waiter name for response
    waiter_name = None
    if table.assigned_waiter_id:
        w = session.get(models.User, table.assigned_waiter_id)
        waiter_name = w.full_name or w.email if w else None

    return JSONResponse(content={
        "table_id": table.id,
        "assigned_waiter_id": table.assigned_waiter_id,
        "assigned_waiter_name": waiter_name,
    })


@app.get("/tables/{table_id}/staff-menu-token")
def get_staff_menu_token(
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Return a short-lived token for opening the public menu for this table without PIN (staff link)."""
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    token = _sign_staff_menu_token(table.token, current_user.id)
    display = (current_user.full_name or "").strip() or (current_user.email or "").strip() or None
    return {
        "token": token,
        "table_token": table.token,
        "expires_in": STAFF_MENU_TOKEN_EXPIRY,
        "staff_display_name": display,
        "staff_user_id": current_user.id,
    }


# ============ INTERNAL VALIDATION (for ws-bridge) ============

@app.get("/internal/validate-table/{table_token}")
@public_menu_ip_limit()
def validate_table_token(
    request: Request,
    response: Response,
    table_token: str,
    session: Session = Depends(get_session),
) -> dict:
    """Internal endpoint for ws-bridge to validate table tokens."""
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    return {
        "table_id": table.id,
        "tenant_id": table.tenant_id,
        "valid": True
    }


# ============ PUBLIC MENU ============


@app.get("/menu/{table_token}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def get_menu(
    request: Request,
    table_token: str,
    staff_access: str | None = Query(None, description="Staff link token: when valid, PIN is not required"),
    lang: str = Depends(_get_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    """Public endpoint - get menu for a table by its token."""
    if staff_access and not _verify_staff_menu_token(table_token, staff_access):
        logger.warning("Menu staff_access token invalid or expired for table_token=%s", table_token[:8] + "...")
    # Use raw SQL to avoid SQLAlchemy model issues
    from sqlalchemy import text

    try:
        result = session.execute(
            text("""
            SELECT id, tenant_id, name, token, is_active, order_pin, active_order_id
            FROM "table"
            WHERE token = :token
        """),
            {"token": table_token},
        )
        table_row = result.fetchone()
        logger.debug("get_menu table query token=%s row=%s", table_token[:8] + "...", table_row)
    except Exception as e:
        logger.exception("get_menu table query failed: %s", e)
        raise HTTPException(
            status_code=500,
            detail=api_error_payload("database_error", lang),
        )

    if not table_row:
        logger.debug("get_menu: no table for token prefix=%s", table_token[:8] + "...")
        raise HTTPException(status_code=404, detail=api_error_payload("table_not_found", lang))

    # Create a simple object with the needed attributes
    class TableData:
        def __init__(self, id, tenant_id, name, token, is_active, order_pin, active_order_id):
            self.id = id
            self.tenant_id = tenant_id
            self.name = name
            self.token = token
            self.is_active = is_active or False
            self.order_pin = order_pin
            self.active_order_id = active_order_id

    table = TableData(
        table_row[0],
        table_row[1],
        table_row[2],
        table_row[3],
        table_row[4],
        table_row[5],
        table_row[6],
    )

    # Guests see "table closed" when the session is inactive. Valid staff_access
    # (Start order / Open menu) may load the menu anyway; POST /order re-activates.
    staff_menu_ok = bool(
        staff_access and _verify_staff_menu_token(table_token, staff_access)
    )
    if not table.is_active and not staff_menu_ok:
        # Return tenant/table info so the frontend can show a branded "table closed" page
        tenant = session.exec(
            select(models.Tenant).where(models.Tenant.id == table.tenant_id)
        ).first()
        raise HTTPException(
            status_code=403,
            detail={
                "code": "TABLE_CLOSED",
                "message": get_message("table_currently_closed", lang),
                "table_name": table.name,
                "tenant_name": tenant.name if tenant else None,
                "tenant_logo": tenant.logo_filename if tenant else None,
                "tenant_header_background_filename": tenant.header_background_filename if tenant else None,
                "tenant_id": table.tenant_id,
                "tenant_public_background_color": tenant.public_background_color if tenant else None,
                "tenant_public_primary_color": getattr(tenant, "public_primary_color", None) if tenant else None,
            },
        )

    # Get products from TenantProduct (new catalog system) and Product (legacy)
    tenant_products = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.tenant_id == table.tenant_id,
            models.TenantProduct.is_active == True,
        )
    ).all()

    legacy_products = session.exec(
        select(models.Product).where(models.Product.tenant_id == table.tenant_id)
    ).all()

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == table.tenant_id)
    ).first()

    # Customer-facing: only show products available today (within available_from..available_until)
    try:
        tz = ZoneInfo(tenant.timezone) if tenant and tenant.timezone else timezone.utc
    except Exception:
        tz = timezone.utc
    today = datetime.now(tz).date()
    def _is_available(available_from, available_until):
        if available_from is not None and available_from > today:
            return False
        if available_until is not None and available_until < today:
            return False
        return True
    tenant_products = [tp for tp in tenant_products if _is_available(tp.available_from, tp.available_until)]
    legacy_products = [p for p in legacy_products if _is_available(p.available_from, p.available_until)]

    linked_legacy_product_ids = {
        tp.product_id for tp in tenant_products if tp.product_id is not None
    }

    # Load product questions for all effective product IDs (for customization e.g. doneness, spice level)
    effective_product_ids = [tp.product_id for tp in tenant_products if tp.product_id is not None]
    effective_product_ids.extend(
        lp.id for lp in legacy_products if lp.id not in linked_legacy_product_ids
    )
    questions_by_product: dict[int, list[dict]] = {}
    if effective_product_ids:
        product_questions = session.exec(
            select(models.ProductQuestion).where(
                models.ProductQuestion.tenant_id == table.tenant_id,
                models.ProductQuestion.product_id.in_(effective_product_ids),
            ).order_by(models.ProductQuestion.sort_order, models.ProductQuestion.id)
        ).all()
        for q in product_questions:
            questions_by_product.setdefault(q.product_id, []).append({
                "id": q.id,
                "type": q.type.value if hasattr(q.type, "value") else str(q.type),
                "label": q.label,
                "options": q.options,
                "required": q.required,
                "multi": (
                    choice_options_is_multi(q.options)
                    if q.type == models.ProductQuestionType.choice
                    else False
                ),
            })

    # Combine products from both sources
    products_list = []

    # Add TenantProducts (from catalog)
    for tp in tenant_products:
        # Get image from provider product if available, otherwise use tenant product image
        image_filename = tp.image_filename
        provider_product = None
        catalog_item = None

        # Get catalog item for description
        catalog_item = session.exec(
            select(models.ProductCatalog).where(
                models.ProductCatalog.id == tp.catalog_id
            )
        ).first()

        # Get provider product for detailed wine info
        if tp.provider_product_id:
            provider_product = session.exec(
                select(models.ProviderProduct).where(
                    models.ProviderProduct.id == tp.provider_product_id
                )
            ).first()
            if provider_product and provider_product.image_filename:
                provider = session.exec(
                    select(models.Provider).where(
                        models.Provider.id == provider_product.provider_id
                    )
                ).first()
                if provider:
                    stored = provider_product_stored_image_path(
                        provider.token, provider_product.image_filename
                    )
                    if stored:
                        image_filename = stored

        # Build product data with detailed wine information
        product_data = {
            "id": tp.id,
            "name": tp.name or "",
            "price_cents": tp.price_cents,
            "image_filename": image_filename,
            "tenant_id": tp.tenant_id,
            "ingredients": tp.ingredients,
            "tax_id": getattr(tp, "tax_id", None),
            "_source": "tenant_product",  # Indicate this is from TenantProduct table
        }

        # Get the actual product record to check for customized description / stock alert
        if tp.product_id:
            custom_product = session.get(models.Product, tp.product_id)
            if custom_product:
                if custom_product.description:
                    product_data["description"] = custom_product.description
                from .product_stock import product_stock_alert_payload

                product_data.update(product_stock_alert_payload(custom_product))

        # Add translations for tenant product
        if lang != "en":  # Only add if different from default
            display_name = TranslationService.get_translated_field(
                session,
                table.tenant_id,
                "tenant_product",
                tp.id,
                "name",
                lang,
                tp.name or "",
            )
            if display_name != (tp.name or ""):
                product_data["display_name"] = display_name

            if tp.ingredients:
                display_ingredients = TranslationService.get_translated_field(
                    session,
                    table.tenant_id,
                    "tenant_product",
                    tp.id,
                    "ingredients",
                    lang,
                    tp.ingredients,
                )
                if display_ingredients != tp.ingredients:
                    product_data["display_ingredients"] = display_ingredients

        # Add catalog category, subcategory and description
        # Use codes for internationalization
        if catalog_item:
            if catalog_item.category:
                from .category_codes import get_category_code

                product_data["category"] = catalog_item.category
                product_data["category_code"] = get_category_code(catalog_item.category)
            if catalog_item.subcategory:
                product_data["subcategory"] = catalog_item.subcategory
            if catalog_item.description and not product_data.get("description"):
                product_data["description"] = catalog_item.description

                # Add translated description if available
                if lang != "en":
                    display_description = TranslationService.get_translated_field(
                        session,
                        table.tenant_id,
                        "product_catalog",
                        catalog_item.id,
                        "description",
                        lang,
                        catalog_item.description,
                    )
                    if display_description != catalog_item.description:
                        product_data["display_description"] = display_description

        # Extract wine type - use API category ID first, but check description for conflicts
        wine_type = None
        description_wine_type = None

        # Get description text first to check for conflicts
        description_text = ""
        if provider_product and provider_product.detailed_description:
            description_text = provider_product.detailed_description.lower()
        elif catalog_item and catalog_item.description:
            description_text = catalog_item.description.lower()

        # Extract wine type from description
        if description_text:
            if "vino blanco" in description_text:
                description_wine_type = "White Wine"
            elif "vino tinto" in description_text:
                description_wine_type = "Red Wine"
            elif "espumoso" in description_text or "cava" in description_text:
                description_wine_type = "Sparkling Wine"
            elif "rosado" in description_text or "rosé" in description_text:
                description_wine_type = "Rosé Wine"

        # First, use the category ID from provider product (direct from API)
        category_wine_type = None
        if provider_product and provider_product.wine_category_id:
            from app.seeds.wine_import import get_category_name

            category_wine_type = get_category_name(
                provider_product.wine_category_id, None
            )
            # If we got a valid wine type, use it
            if category_wine_type and category_wine_type == "Wine":
                category_wine_type = None

        # If description explicitly contradicts category, trust description (more reliable)
        if description_wine_type and category_wine_type:
            if description_wine_type != category_wine_type:
                # Description contradicts category - trust description
                wine_type = description_wine_type
            else:
                # They match - use category (from API)
                wine_type = category_wine_type
        elif description_wine_type:
            # Only description available
            wine_type = description_wine_type
        elif category_wine_type:
            # Only category available
            wine_type = category_wine_type

        # If still no wine type, try subcategory as last resort
        if not wine_type and catalog_item and catalog_item.subcategory:
            # Subcategory format: "Red Wine - D.O. Empordà - Wine by Glass"
            # Extract first part before first " - "
            subcategory_parts = catalog_item.subcategory.split(" - ")
            first_part = subcategory_parts[0].strip()
            # Check if it's a known wine type
            wine_types = [
                "Red Wine",
                "White Wine",
                "Sparkling Wine",
                "Rosé Wine",
                "Sweet Wine",
                "Fortified Wine",
            ]
            if first_part in wine_types:
                wine_type = first_part
            # Also check for Spanish terms
            elif "Red" in first_part or "Tinto" in first_part or "Tintos" in first_part:
                wine_type = "Red Wine"
            elif (
                "White" in first_part
                or "Blanco" in first_part
                or "Blancos" in first_part
            ):
                wine_type = "White Wine"
            elif (
                "Sparkling" in first_part
                or "Espumoso" in first_part
                or "Cava" in first_part
            ):
                wine_type = "Sparkling Wine"
            elif "Rosé" in first_part or "Rosado" in first_part:
                wine_type = "Rosé Wine"

        # Now build subcategory_codes AFTER wine_type is determined
        # This ensures wine_type takes precedence over subcategory string
        subcategory_codes = []

        # First, extract all non-wine-type codes from subcategory (e.g., WINE_BY_GLASS)
        if catalog_item and catalog_item.subcategory:
            from .category_codes import (
                get_all_subcategory_codes,
                extract_wine_type_code,
            )

            all_codes = get_all_subcategory_codes(catalog_item.subcategory)
            # Remove wine type codes - we'll add the correct one based on wine_type
            wine_type_codes = [
                "WINE_RED",
                "WINE_WHITE",
                "WINE_SPARKLING",
                "WINE_ROSE",
                "WINE_SWEET",
                "WINE_FORTIFIED",
            ]
            for code in all_codes:
                if code not in wine_type_codes:
                    subcategory_codes.append(code)

        # Add the correct wine type code based on determined wine_type
        if wine_type:
            product_data["wine_type"] = wine_type
            from .category_codes import extract_wine_type_code

            wine_type_code = extract_wine_type_code(wine_type)
            if wine_type_code and wine_type_code not in subcategory_codes:
                subcategory_codes.append(wine_type_code)

        # Set subcategory_codes if we have any
        if subcategory_codes:
            product_data["subcategory_codes"] = subcategory_codes

        # Product customization questions (e.g. doneness, spice level)
        if tp.product_id is not None:
            product_data["questions"] = questions_by_product.get(tp.product_id, [])
        else:
            product_data["questions"] = []

        # Add detailed wine information from provider product
        if provider_product:
            if provider_product.detailed_description:
                product_data["detailed_description"] = (
                    provider_product.detailed_description
                )
            if provider_product.country:
                product_data["country"] = provider_product.country
            if provider_product.region:
                product_data["region"] = provider_product.region
            if provider_product.wine_style:
                product_data["wine_style"] = provider_product.wine_style
            if provider_product.vintage:
                product_data["vintage"] = provider_product.vintage
            if provider_product.winery:
                product_data["winery"] = provider_product.winery
            if provider_product.grape_variety:
                product_data["grape_variety"] = provider_product.grape_variety
            if provider_product.aromas:
                product_data["aromas"] = provider_product.aromas
            if provider_product.elaboration:
                product_data["elaboration"] = provider_product.elaboration

        products_list.append(product_data)

    # Add legacy Products (skip rows already represented via TenantProduct.product_id)
    for lp in legacy_products:
        if lp.id in linked_legacy_product_ids:
            continue
        from .product_stock import product_stock_alert_payload

        product_data = {
            "id": lp.id,
            "name": lp.name,
            "price_cents": lp.price_cents,
            "description": lp.description,
            "image_filename": lp.image_filename,
            "tenant_id": lp.tenant_id,
            "ingredients": lp.ingredients,
            "category": lp.category,
            "subcategory": lp.subcategory,
            "tax_id": getattr(lp, "tax_id", None),
            "_source": "product",
            **product_stock_alert_payload(lp),
        }

        # Add translations for legacy product
        if lang != "en":
            display_name = TranslationService.get_translated_field(
                session, table.tenant_id, "product", lp.id, "name", lang, lp.name or ""
            )
            if display_name != (lp.name or ""):
                product_data["display_name"] = display_name

            if lp.ingredients:
                display_ingredients = TranslationService.get_translated_field(
                    session,
                    table.tenant_id,
                    "product",
                    lp.id,
                    "ingredients",
                    lang,
                    lp.ingredients,
                )
                if display_ingredients != lp.ingredients:
                    product_data["display_ingredients"] = display_ingredients

        # Add category and subcategory if they exist
        if lp.category:
            product_data["category"] = lp.category
            from .category_codes import get_category_code

            product_data["category_code"] = get_category_code(lp.category)

        if lp.subcategory:
            product_data["subcategory"] = lp.subcategory
            from .category_codes import get_all_subcategory_codes

            subcategory_codes = get_all_subcategory_codes(lp.subcategory)
            if subcategory_codes:
                product_data["subcategory_codes"] = subcategory_codes

        # Product customization questions
        product_data["questions"] = questions_by_product.get(lp.id, [])

        products_list.append(product_data)

    # Live promo prices for QR menu (#322)
    eligible_promos = promo_svc.eligible_promos(
        session,
        tenant_id=table.tenant_id,
        channel=models.OrderChannel.table.value,
    )
    from .price_display import (
        decorate_menu_product_display,
        effective_tax_rate_percent,
        tenant_price_display_mode,
    )

    price_mode = tenant_price_display_mode(tenant)
    for product_data in products_list:
        promo_svc.decorate_menu_product(
            session,
            tenant_id=table.tenant_id,
            product=product_data,
            channel=models.OrderChannel.table.value,
            eligible=eligible_promos,
        )
        rate = effective_tax_rate_percent(
            session, tenant, product_data.get("tax_id")
        )
        decorate_menu_product_display(
            product_data, mode=price_mode, tax_rate_percent=rate
        )

    # Build tenant response data
    tenant_data = {
        "table_name": table.name,
        "table_id": table.id,
        "tenant_id": table.tenant_id,  # For WebSocket connection
        "tenant_name": tenant.name if tenant else "Unknown",
        "tenant_logo": tenant.logo_filename if tenant else None,
        "tenant_header_background_filename": tenant.header_background_filename if tenant else None,
        "tenant_description": tenant.description if tenant else None,
        "tenant_phone": tenant.phone if tenant else None,
        "tenant_whatsapp": tenant.whatsapp if tenant else None,
        "tenant_address": tenant.address if tenant else None,
        "tenant_website": tenant.website if tenant else None,
        "tenant_currency_code": (
            _menu_cc := normalize_tenant_currency_fields(
                tenant.currency_code if tenant else None,
                tenant.currency if tenant else None,
            )
        )[0],
        "tenant_currency": _menu_cc[1],
        "tenant_stripe_publishable_key": tenant.stripe_publishable_key
        if tenant
        else None,
        "tenant_revolut_configured": bool(
            tenant
            and (
                (tenant.revolut_merchant_secret and tenant.revolut_merchant_secret.strip())
                or (settings.revolut_merchant_secret and settings.revolut_merchant_secret.strip())
            )
        ),
        "tenant_stripe_crypto_configured": _tenant_stripe_crypto_configured(tenant),
        "tenant_immediate_payment_required": tenant.immediate_payment_required
        if tenant
        else False,
        "tenant_public_background_color": tenant.public_background_color if tenant else None,
        "tenant_public_primary_color": getattr(tenant, "public_primary_color", None) if tenant else None,
        "price_display_mode": price_mode,
        # Table session status (take-away/home ordering tables do not require PIN; staff_access also skips PIN)
        "table_is_active": table.is_active,
        "table_requires_pin": False
        if _is_take_away_table(table)
        or (staff_access and _verify_staff_menu_token(table.token, staff_access))
        else (table.is_active and table.order_pin is not None),
        "active_order_id": table.active_order_id,
        # Shared draft cart: dine-in activated tables only (not take-away). Needs Redis.
        "table_shared_cart": bool(table.is_active and not _is_take_away_table(table)),
        "products": products_list,
    }
    staff_display = _staff_display_name_from_access(
        session, table.tenant_id, table.token, staff_access
    )
    if staff_display:
        tenant_data["staff_display_name"] = staff_display

    # Add translations for tenant fields if requested language differs from default
    if tenant and lang != "en":
        # Translate tenant name
        display_name = TranslationService.get_translated_field(
            session, tenant.id, "tenant", tenant.id, "name", lang, tenant.name or ""
        )
        if display_name != (tenant.name or ""):
            tenant_data["display_tenant_name"] = display_name

        # Translate tenant description
        if tenant.description:
            display_description = TranslationService.get_translated_field(
                session,
                tenant.id,
                "tenant",
                tenant.id,
                "description",
                lang,
                tenant.description,
            )
            if display_description != tenant.description:
                tenant_data["display_tenant_description"] = display_description

        # Translate tenant address
        if tenant.address:
            display_address = TranslationService.get_translated_field(
                session, tenant.id, "tenant", tenant.id, "address", lang, tenant.address
            )
            if display_address != tenant.address:
                tenant_data["display_tenant_address"] = display_address

    return JSONResponse(content=tenant_data)


# ============ PUBLIC: SHARED TABLE DRAFT CART (#349) ============


class TableCartItemCreate(_BaseModel):
    session_id: str = Field(min_length=8, max_length=128)
    customer_name: str | None = Field(default=None, max_length=120)
    product_id: int
    quantity: int = Field(default=1, ge=1, le=99)
    notes: str | None = Field(default=None, max_length=500)
    source: str | None = None
    customization_answers: dict[str, Any] | None = None


class TableCartItemUpdate(_BaseModel):
    session_id: str = Field(min_length=8, max_length=128)
    quantity: int | None = Field(default=None, ge=0, le=99)
    notes: str | None = Field(default=None, max_length=500)


def _table_allows_shared_cart(table: models.Table) -> bool:
    return bool(table.is_active and not _is_take_away_table(table))


def _resolve_menu_cart_product(
    session: Session, tenant_id: int, product_id: int, source: str | None
) -> tuple[str, int]:
    """Return (product_name, price_cents) for a menu cart line. Raises HTTPException if missing."""
    if source == "tenant_product" or source is None:
        tp = session.exec(
            select(models.TenantProduct).where(
                models.TenantProduct.id == product_id,
                models.TenantProduct.tenant_id == tenant_id,
            )
        ).first()
        if tp:
            price = tp.price_cents
            if price is None and tp.product_id:
                linked = session.get(models.Product, tp.product_id)
                price = linked.price_cents if linked else None
            if price is None:
                raise HTTPException(status_code=400, detail=f"Menu item «{tp.name}» has no price.")
            return tp.name, int(price)
        if source == "tenant_product":
            raise HTTPException(status_code=400, detail=f"TenantProduct {product_id} not found")

    product = session.exec(
        select(models.Product).where(
            models.Product.id == product_id,
            models.Product.tenant_id == tenant_id,
        )
    ).first()
    if not product:
        raise HTTPException(status_code=400, detail=f"Product {product_id} not found")
    return product.name, int(product.price_cents)


def _cart_response(shared: bool, cart: dict, *, reason: str | None = None) -> JSONResponse:
    payload: dict[str, Any] = {
        "shared": shared,
        "items": cart.get("items") or [] if shared else [],
        "updated_at": cart.get("updated_at"),
    }
    if reason:
        payload["reason"] = reason
    return JSONResponse(content=payload)


def _publish_cart_updated(table: models.Table) -> None:
    publish_order_update(
        table.tenant_id,
        {"type": "cart_updated", "table_id": table.id},
        table_id=table.id,
    )


@app.get("/menu/{table_token}/cart")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def get_table_cart(
    request: Request,
    table_token: str,
    session: Session = Depends(get_session),
) -> dict:
    """Shared draft cart for an activated dine-in table (Redis). Local-only when disabled."""
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    if not _table_allows_shared_cart(table):
        return _cart_response(False, {}, reason="local_only")
    r = get_redis()
    if r is None:
        return _cart_response(False, {}, reason="redis_unavailable")
    return _cart_response(True, table_cart_svc.load_cart(r, table.id))


@app.post("/menu/{table_token}/cart/items")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def add_table_cart_item(
    request: Request,
    table_token: str,
    body: TableCartItemCreate,
    session: Session = Depends(get_session),
) -> dict:
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    if not _table_allows_shared_cart(table):
        raise HTTPException(status_code=400, detail="Shared cart is not available for this table")
    r = get_redis()
    if r is None:
        raise HTTPException(status_code=503, detail="Shared cart temporarily unavailable")

    name, price = _resolve_menu_cart_product(
        session, table.tenant_id, body.product_id, body.source
    )
    cart = table_cart_svc.add_item(
        r,
        table.id,
        session_id=body.session_id.strip(),
        customer_name=(body.customer_name or "").strip() or None,
        product_id=body.product_id,
        product_name=name,
        price_cents=price,
        quantity=body.quantity,
        notes=body.notes,
        source=body.source,
        customization_answers=body.customization_answers,
    )
    _publish_cart_updated(table)
    return _cart_response(True, cart)


@app.put("/menu/{table_token}/cart/items/{line_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def update_table_cart_item(
    request: Request,
    table_token: str,
    line_id: str,
    body: TableCartItemUpdate,
    session: Session = Depends(get_session),
) -> dict:
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    if not _table_allows_shared_cart(table):
        raise HTTPException(status_code=400, detail="Shared cart is not available for this table")
    r = get_redis()
    if r is None:
        raise HTTPException(status_code=503, detail="Shared cart temporarily unavailable")

    cart = table_cart_svc.update_item(
        r,
        table.id,
        line_id,
        session_id=body.session_id.strip(),
        quantity=body.quantity,
        notes=body.notes,
    )
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart line not found or not owned by this session")
    _publish_cart_updated(table)
    return _cart_response(True, cart)


@app.delete("/menu/{table_token}/cart/items/{line_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def delete_table_cart_item(
    request: Request,
    table_token: str,
    line_id: str,
    session_id: str = Query(..., min_length=8, max_length=128),
    session: Session = Depends(get_session),
) -> dict:
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    if not _table_allows_shared_cart(table):
        raise HTTPException(status_code=400, detail="Shared cart is not available for this table")
    r = get_redis()
    if r is None:
        raise HTTPException(status_code=503, detail="Shared cart temporarily unavailable")

    cart = table_cart_svc.remove_item(
        r, table.id, line_id, session_id=session_id.strip()
    )
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart line not found or not owned by this session")
    _publish_cart_updated(table)
    return _cart_response(True, cart)


def _public_menu_payment_options(tenant: models.Tenant | None) -> dict:
    """Read-only payment labels for customer-facing display (#434)."""
    stripe_ok = bool(
        tenant
        and tenant.stripe_publishable_key
        and str(tenant.stripe_publishable_key).strip()
    )
    revolut_ok = bool(
        tenant
        and (
            (tenant.revolut_merchant_secret and tenant.revolut_merchant_secret.strip())
            or (settings.revolut_merchant_secret and settings.revolut_merchant_secret.strip())
        )
    )
    return {
        "cash": True,
        "card_terminal": True,
        "stripe": stripe_ok,
        "revolut": revolut_ok,
    }


def _resolve_table_active_order(
    session: Session,
    table: models.Table,
    session_id: str | None,
    *,
    include_paid: bool = False,
) -> models.Order | None:
    """Resolve the current order for a public table token (menu / customer display)."""
    active_order = None
    closed = {models.OrderStatus.cancelled}
    if not include_paid:
        closed.add(models.OrderStatus.paid)

    if table.active_order_id:
        shared_order = session.get(models.Order, table.active_order_id)
        if shared_order and shared_order.status not in closed:
            if include_paid or "[PAID:" not in (shared_order.notes or ""):
                active_order = shared_order

    if not active_order:
        _not_closed = ~models.Order.status.in_(list(closed))
        if session_id:
            potential_orders = session.exec(
                select(models.Order)
                .where(
                    models.Order.table_id == table.id,
                    models.Order.session_id == session_id,
                    models.Order.deleted_at.is_(None),
                    _not_closed,
                )
                .order_by(models.Order.created_at.desc())
            ).all()
        else:
            potential_orders = session.exec(
                select(models.Order)
                .where(
                    models.Order.table_id == table.id,
                    models.Order.deleted_at.is_(None),
                    _not_closed,
                )
                .order_by(models.Order.created_at.desc())
            ).all()

        for order in potential_orders:
            if include_paid or "[PAID:" not in (order.notes or ""):
                active_order = order
                break

    if not active_order and table.active_order_id:
        active_order = session.get(models.Order, table.active_order_id)
        if active_order and active_order.status == models.OrderStatus.cancelled:
            active_order = None
        elif (
            active_order
            and not include_paid
            and (
                active_order.status == models.OrderStatus.paid
                or "[PAID:" in (active_order.notes or "")
            )
        ):
            active_order = None

    return active_order


def _public_order_summary_dict(
    session: Session,
    order: models.Order,
    tenant: models.Tenant | None,
) -> dict:
    items = session.exec(
        select(models.OrderItem)
        .where(
            models.OrderItem.order_id == order.id,
            models.OrderItem.removed_by_customer == False,
        )
        .order_by(models.OrderItem.id.desc())
    ).all()
    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    computed_status = compute_order_status_from_items(all_items)
    if order.status == models.OrderStatus.paid or order.paid_at:
        status_value = models.OrderStatus.paid.value
    else:
        status_value = computed_status.value
    subtotal_cents = sum(item.price_cents * item.quantity for item in items)
    loyalty_discount = order_level_discount_cents(order)
    tip_amt = int(getattr(order, "tip_amount_cents", 0) or 0)
    floor_surcharge_cents = order_pay_svc.order_floor_surcharge_for_display(session, order)
    floor_surcharge_percent = order_pay_svc.order_floor_surcharge_percent_for_display(session, order)
    total_cents = order_pay_svc.order_due_cents(session, order, include_tip=True)
    return {
        "id": order.id,
        "status": status_value,
        "notes": order.notes,
        "session_id": order.session_id,
        "customer_name": order.customer_name,
        "invoice_email": getattr(order, "invoice_email", None),
        "created_at": order.created_at.isoformat(),
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "payment_method": order.payment_method,
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": item.quantity,
                "price_cents": item.price_cents,
                "notes": item.notes,
                "customization_answers": getattr(item, "customization_answers", None) or None,
                "customization_summary": getattr(item, "customization_summary", None) or None,
                "line_modifiers": getattr(item, "line_modifiers", None) or None,
                "line_modifiers_summary": getattr(item, "line_modifiers_summary", None) or None,
                "status": item.status.value if hasattr(item.status, "value") else str(item.status),
                "tax_rate_percent": getattr(item, "tax_rate_percent", None),
                "tax_amount_cents": getattr(item, "tax_amount_cents", None),
            }
            for item in items
        ],
        "subtotal_cents": subtotal_cents,
        "loyalty_discount_cents": loyalty_discount,
        "floor_surcharge_cents": floor_surcharge_cents,
        "floor_surcharge_percent": floor_surcharge_percent if floor_surcharge_cents else None,
        "tip_amount_cents": tip_amt if tip_amt else None,
        "total_cents": total_cents,
        "payment_options": _public_menu_payment_options(tenant),
    }


@app.get("/menu/{table_token}/order")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def get_current_order(
    request: Request,
    table_token: str,
    session_id: str | None = Query(None, description="Session identifier for order isolation"),
    for_display: bool = Query(
        False,
        description="When true, include paid active order for customer display (#434)",
    ),
    session: Session = Depends(get_session),
) -> dict:
    """Public endpoint - get current active order for a table (if any)."""
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    active_order = _resolve_table_active_order(
        session, table, session_id, include_paid=for_display
    )

    if not active_order:
        tenant = session.get(models.Tenant, table.tenant_id) if table.tenant_id else None
        return JSONResponse(
            content={
                "order": None,
                "payment_options": _public_menu_payment_options(tenant),
            }
        )

    tenant = session.get(models.Tenant, active_order.tenant_id)
    payload = {"order": _public_order_summary_dict(session, active_order, tenant)}
    return JSONResponse(content=payload)


class InvoiceEmailBody(_BaseModel):
    email: str = Field(..., min_length=3, max_length=255)


@app.post("/menu/{table_token}/order/invoice-email")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute",
    key_func=_rate_limit_key,
)
def set_order_invoice_email(
    request: Request,
    response: Response,
    table_token: str,
    body: InvoiceEmailBody,
    session: Session = Depends(get_session),
) -> dict:
    """Public: guest enters email on customer display for invoice / receipt (#434)."""
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    active_order = _resolve_table_active_order(
        session, table, None, include_paid=True
    )
    if not active_order:
        raise HTTPException(status_code=404, detail="No active order")
    if active_order.status == models.OrderStatus.cancelled:
        raise HTTPException(status_code=400, detail="Order is cancelled")

    try:
        email = normalize_email_address(body.email)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid email address")

    active_order.invoice_email = email
    session.add(active_order)
    session.commit()
    session.refresh(active_order)

    publish_order_update(
        active_order.tenant_id,
        {
            "type": "invoice_email_set",
            "order_id": active_order.id,
            "table_id": table.id,
        },
        table_id=table.id,
    )
    return {"ok": True, "invoice_email": email, "order_id": active_order.id}


def _menu_order_history_session_scope(session_id: str):
    """Orders where this browser session contributed items (shared table model)."""
    sid = session_id.strip()
    return or_(
        models.Order.session_id == sid,
        exists(
            select(models.OrderItem.id).where(
                models.OrderItem.order_id == models.Order.id,
                models.OrderItem.added_by_session == sid,
                models.OrderItem.removed_by_customer == False,
            )
        ),
    )


def _menu_order_history_items_for_viewer(
    session: Session,
    order: models.Order,
    session_id: str,
    customer: models.Customer | None,
) -> list[models.OrderItem]:
    items = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.order_id == order.id,
            models.OrderItem.removed_by_customer == False,
        )
    ).all()
    if customer and order.customer_id == customer.id:
        return items
    sid = session_id.strip()
    scoped = [
        item
        for item in items
        if item.added_by_session == sid or (item.added_by_session is None and order.session_id == sid)
    ]
    return scoped


@app.get("/menu/{table_token}/order-history")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def get_table_order_history(
    request: Request,
    table_token: str,
    session_id: str = Query(..., min_length=8, max_length=128),
    limit: int = Query(10, ge=1, le=50),
    customer: Annotated[
        models.Customer | None, Depends(security.get_current_customer_optional)
    ] = None,
    session: Session = Depends(get_session),
) -> list[dict]:
    """Public endpoint — paid/completed orders scoped to session or logged-in customer (#350)."""
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    sid = session_id.strip()
    session_scope = _menu_order_history_session_scope(sid)
    if customer:
        scope_filter = or_(
            models.Order.customer_id == customer.id,
            session_scope,
        )
        base_filters = [
            models.Order.tenant_id == table.tenant_id,
            models.Order.deleted_at.is_(None),
            models.Order.status.in_([models.OrderStatus.paid, models.OrderStatus.completed]),
            scope_filter,
        ]
    else:
        base_filters = [
            models.Order.table_id == table.id,
            models.Order.deleted_at.is_(None),
            models.Order.status.in_([models.OrderStatus.paid, models.OrderStatus.completed]),
            session_scope,
        ]

    orders = session.exec(
        select(models.Order)
        .where(*base_filters)
        .order_by(models.Order.created_at.desc())
        .limit(limit)
    ).all()

    result = []
    for order in orders:
        items = _menu_order_history_items_for_viewer(session, order, sid, customer)
        if not items:
            continue
        total_cents = sum(item.price_cents * item.quantity for item in items)
        result.append({
            "id": order.id,
            "status": order.status.value,
            "created_at": order.created_at.isoformat(),
            "paid_at": order.paid_at.isoformat() if order.paid_at else None,
            "items": [
                {
                    "id": item.id,
                    "product_name": item.product_name,
                    "quantity": item.quantity,
                    "price_cents": item.price_cents,
                    "customization_answers": getattr(item, "customization_answers", None) or None,
                    "customization_summary": getattr(item, "customization_summary", None) or None,
                    "line_modifiers": getattr(item, "line_modifiers", None) or None,
                    "line_modifiers_summary": getattr(item, "line_modifiers_summary", None) or None,
                }
                for item in items
            ],
            "total_cents": total_cents,
        })
    return JSONResponse(content=result)


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the distance in meters between two GPS coordinates using Haversine formula."""
    import math
    R = 6371000  # Earth's radius in meters
    
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c


def _get_effective_tax(
    session: Session,
    tenant_id: int,
    product_tax_id: int | None,
    as_of: date | None = None,
) -> models.Tax | None:
    """
    Resolve the tax to apply for a product: product override or tenant default, valid at as_of date.
    Returns the Tax row or None (meaning 0% / exempt).
    """
    as_of = as_of or date.today()
    tax_id = product_tax_id
    if not tax_id:
        tenant = session.get(models.Tenant, tenant_id)
        if tenant and getattr(tenant, "default_tax_id", None):
            tax_id = tenant.default_tax_id
    if not tax_id:
        return None
    tax = session.get(models.Tax, tax_id)
    if not tax or tax.tenant_id != tenant_id:
        return None
    if tax.valid_from and as_of < tax.valid_from:
        return None
    if tax.valid_to is not None and as_of > tax.valid_to:
        return None
    return tax


def _price_cents_from_tenant_product_row(
    session: Session, tp: models.TenantProduct
) -> int | None:
    """Resolve selling price when tenant_product.price_cents is missing (legacy NULL rows)."""
    if tp.price_cents is not None:
        return tp.price_cents
    if tp.provider_product_id:
        pp = session.get(models.ProviderProduct, tp.provider_product_id)
        if pp is not None and pp.price_cents is not None:
            return pp.price_cents
    if tp.product_id:
        p = session.get(models.Product, tp.product_id)
        if p is not None and p.price_cents is not None:
            return p.price_cents
    return None


def _finalize_menu_order_line_price_cents(
    session: Session,
    *,
    tenant_id: int,
    request_product_id: int,
    effective_product_id: int,
    line_tenant_product: models.TenantProduct | None,
    price_cents: int | None,
    product_name: str | None,
) -> int:
    """Ensure order lines never insert NULL price_cents (DB NOT NULL on orderitem)."""
    if price_cents is not None:
        return price_cents
    if line_tenant_product is not None:
        resolved = _price_cents_from_tenant_product_row(session, line_tenant_product)
        if resolved is not None:
            return resolved
    p = session.get(models.Product, effective_product_id)
    if p is not None and p.price_cents is not None:
        return p.price_cents
    tp_by_request = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.id == request_product_id,
            models.TenantProduct.tenant_id == tenant_id,
        )
    ).first()
    if tp_by_request is not None:
        resolved = _price_cents_from_tenant_product_row(session, tp_by_request)
        if resolved is not None:
            return resolved
    tp_linked = session.exec(
        select(models.TenantProduct).where(
            models.TenantProduct.tenant_id == tenant_id,
            models.TenantProduct.product_id == effective_product_id,
            models.TenantProduct.is_active == True,
        )
    ).first()
    if tp_linked is not None:
        resolved = _price_cents_from_tenant_product_row(session, tp_linked)
        if resolved is not None:
            return resolved
    raise HTTPException(
        status_code=400,
        detail=(
            f"Cannot add «{product_name or 'item'}»: no selling price is set. "
            "Set a price on the menu or product, or link a supplier price."
        ),
    )


@event.listens_for(Session, "before_flush")
def _tenantproduct_price_cents_guard(
    session: Session, flush_context: object, instances: object | None
) -> None:
    """Never persist tenantproduct.price_cents = NULL (column is NOT NULL). Coalesce from provider/product."""
    for obj in session.new.union(session.dirty):
        if not isinstance(obj, models.TenantProduct):
            continue
        if obj.price_cents is not None:
            continue
        resolved = _price_cents_from_tenant_product_row(session, obj)
        if resolved is not None:
            obj.price_cents = resolved
            continue
        raise InvalidRequestError(
            "tenantproduct.price_cents cannot be NULL; set a menu price or link a supplier/product price."
        )


def _tax_amount_cents_inclusive(price_cents: int, quantity: int, rate_percent: int) -> int:
    """Tax amount from tax-inclusive price. rate_percent e.g. 10, 21, 0."""
    if rate_percent <= 0:
        return 0
    total_incl = price_cents * quantity
    return round(total_incl * rate_percent / (100 + rate_percent))


@app.post("/menu/{table_token}/order")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def create_order(
    table_token: str,
    order_data: models.OrderCreate,
    request: Request,
    customer: Annotated[
        models.Customer | None, Depends(security.get_current_customer_optional)
    ] = None,
    session: Session = Depends(get_session),
) -> dict:
    """Public endpoint - add items to the table's shared order."""
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    if not order_data.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")

    # Get tenant for location verification
    tenant = session.get(models.Tenant, table.tenant_id)

    # ============ TABLE ACTIVATION & PIN VALIDATION ============
    # Staff edit / Open menu: valid staff_access skips PIN and may order even if the table
    # session was closed (common after join / expand). Guests still need an active table.
    staff_skip_pin = bool(
        order_data.staff_access and _verify_staff_menu_token(table_token, order_data.staff_access)
    )
    if not table.is_active and not staff_skip_pin and not _is_take_away_table(table):
        raise HTTPException(
            status_code=403,
            detail="Table is not accepting orders. Please ask staff to activate the table.",
        )

    if staff_skip_pin and not table.is_active:
        import secrets

        table.is_active = True
        if not (table.order_pin or "").strip():
            table.order_pin = str(secrets.randbelow(9000) + 1000)
        if table.activated_at is None:
            table.activated_at = datetime.now(timezone.utc)
        session.add(table)
        session.flush()

    # Validate PIN (with rate limiting). Skip for take-away/home ordering tables or valid staff_access.
    if not _is_take_away_table(table) and not staff_skip_pin:
        redis_conn = get_redis()
        attempts_key = None
        lock_key = None
        if redis_conn:
            client_key = get_pin_client_key(request, order_data.session_id)
            attempts_key = f"pin_attempts:{table_token}:{client_key}"
            lock_key = f"pin_lock:{table_token}:{client_key}"
            lock_ttl = redis_conn.ttl(lock_key)
            if lock_ttl and lock_ttl > 0:
                raise HTTPException(
                    status_code=429,
                    detail=f"Too many PIN attempts. Try again in {lock_ttl} seconds."
                )
        else:
            logger.warning(
                "Redis is unavailable -- PIN rate limiting is disabled. "
                "Brute-force protection will not work until Redis is restored."
            )

        if not order_data.pin:
            raise HTTPException(
                status_code=403,
                detail="PIN required. Please enter the table PIN to place an order."
            )

        if order_data.pin != table.order_pin:
            if redis_conn and attempts_key and lock_key:
                attempts = redis_conn.incr(attempts_key)
                if attempts == 1:
                    redis_conn.expire(attempts_key, PIN_ATTEMPT_WINDOW_SECONDS)
                if attempts >= PIN_MAX_ATTEMPTS:
                    redis_conn.setex(lock_key, PIN_LOCKOUT_SECONDS, "1")
                    redis_conn.delete(attempts_key)
                    raise HTTPException(
                        status_code=429,
                        detail=f"Too many PIN attempts. Try again in {PIN_LOCKOUT_SECONDS} seconds."
                    )
            raise HTTPException(
                status_code=403,
                detail="Invalid PIN. Please check the PIN displayed at your table."
            )

        if redis_conn and attempts_key and lock_key:
            redis_conn.delete(attempts_key)
            redis_conn.delete(lock_key)

    # ============ GET OR CREATE SHARED ORDER ============
    # Order is created when table is activated only as a slot; we create it on first item add.
    # If no active order yet, we will create one below (requires at least one item).
    order = None
    is_new_order = False
    if (
        staff_skip_pin
        and order_data.target_order_id is not None
        and int(order_data.target_order_id) > 0
    ):
        candidate = session.get(models.Order, int(order_data.target_order_id))
        if (
            candidate is None
            or candidate.deleted_at is not None
            or candidate.table_id != table.id
            or candidate.tenant_id != table.tenant_id
        ):
            raise HTTPException(
                status_code=404,
                detail="Target order not found for this table.",
            )
        if candidate.status in (models.OrderStatus.paid, models.OrderStatus.cancelled):
            raise HTTPException(
                status_code=400,
                detail="Cannot add items to a paid or cancelled order.",
            )
        order = candidate
        table.active_order_id = order.id
        session.add(table)
        session.flush()

    if order is None and table.active_order_id:
        order = session.get(models.Order, table.active_order_id)
        if order and order.status in (
            models.OrderStatus.paid,
            models.OrderStatus.cancelled,
        ):
            order = None  # Will create a new order below if we have items

    if order is None and staff_skip_pin:
        # Prefer the latest unpaid open/completed order on this table (staff edit after close).
        order = session.exec(
            select(models.Order)
            .where(
                models.Order.table_id == table.id,
                models.Order.tenant_id == table.tenant_id,
                models.Order.deleted_at.is_(None),
                models.Order.status.notin_(
                    [models.OrderStatus.paid, models.OrderStatus.cancelled]
                ),
            )
            .order_by(models.Order.id.desc())
        ).first()
        if order is not None:
            table.active_order_id = order.id
            session.add(table)
            session.flush()

    if order is None:
        # No order yet, or previous shared order was paid/cancelled: create new order only if customer is adding items
        if not order_data.items or len(order_data.items) == 0:
            raise HTTPException(
                status_code=400,
                detail="Add at least one product to place an order.",
            )
        new_order = models.Order(
            table_id=table.id,
            tenant_id=table.tenant_id,
            status=models.OrderStatus.pending,
            session_id=None,
        )
        session.add(new_order)
        session.flush()
        table.active_order_id = new_order.id
        session.add(table)
        session.flush()
        order = new_order
        is_new_order = True
    else:
        is_new_order = False

    logger.debug(
        "POST /menu/.../order table_id=%s name=%s active=%s order_id=%s new=%s",
        table.id,
        table.name,
        table.is_active,
        order.id,
        is_new_order,
    )

    # ============ LOCATION VERIFICATION ============
    location_flagged = False
    if tenant and tenant.location_check_enabled and tenant.latitude and tenant.longitude:
        if order_data.latitude is not None and order_data.longitude is not None:
            distance = haversine_distance(
                tenant.latitude, tenant.longitude,
                order_data.latitude, order_data.longitude
            )
            logger.debug(
                "Location check: lat=%s lon=%s distance_m=%.0f radius_m=%s",
                order_data.latitude,
                order_data.longitude,
                distance,
                tenant.location_radius_meters,
            )

            if distance > tenant.location_radius_meters:
                location_flagged = True
                order.flagged_for_review = True
                order.flag_reason = f"Order placed from {distance:.0f}m away (limit: {tenant.location_radius_meters}m)"
                logger.debug("Order flagged for review: %s", order.flag_reason)
        else:
            logger.debug("Location check enabled but customer did not send coordinates")
    
    # Update customer name if provided (for display purposes)
    if order_data.customer_name and not order.customer_name:
        order.customer_name = order_data.customer_name

    # Link verified end-user customer when cookie present (#585); guests stay null.
    from app.customer_order_link import maybe_link_verified_customer

    maybe_link_verified_customer(order, customer)

    # Append notes if provided
    order_note = normalize_order_note(order_data.notes)
    if order_note:
        order.notes = f"{order.notes or ''}\n{order_note}".strip()

    # Add order items
    order_date = order.created_at.date() if order.created_at else date.today()
    for item in order_data.items:
        # Use source indicator if provided, otherwise try TenantProduct first, then legacy Product
        product_name = None
        price_cents = None
        cost_cents: int | None = None
        product_tax_id: int | None = None
        effective_product_id: int  # Must be Product.id (OrderItem.product_id FK references product.id)
        line_tenant_product: models.TenantProduct | None = None

        if item.source == "tenant_product":
            # Explicitly look up TenantProduct (menu sends TenantProduct.id as product_id)
            tenant_product = session.exec(
                select(models.TenantProduct).where(
                    models.TenantProduct.id == item.product_id,
                    models.TenantProduct.tenant_id == table.tenant_id
                )
            ).first()
            if not tenant_product:
                raise HTTPException(status_code=400, detail=f"TenantProduct {item.product_id} not found")
            line_tenant_product = tenant_product
            product_name = tenant_product.name
            price_cents = tenant_product.price_cents
            cost_cents = getattr(tenant_product, "cost_cents", None)
            product_tax_id = getattr(tenant_product, "tax_id", None)
            if tenant_product.product_id is not None:
                effective_product_id = tenant_product.product_id
            else:
                # TenantProduct not yet linked to Product (e.g. catalog-only) - create Product and link
                link_price = _price_cents_from_tenant_product_row(session, tenant_product)
                if link_price is None:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Menu item «{tenant_product.name}» has no selling price. "
                            "Set a price in the menu or link a supplier product with a price."
                        ),
                    )
                new_product = models.Product(
                    name=tenant_product.name,
                    price_cents=link_price,
                    cost_cents=cost_cents,
                    tenant_id=table.tenant_id,
                )
                session.add(new_product)
                session.flush()
                effective_product_id = new_product.id
                tenant_product.product_id = new_product.id
                if tenant_product.price_cents is None:
                    tenant_product.price_cents = link_price
                session.add(tenant_product)
                price_cents = link_price
        elif item.source == "product":
            # Explicitly look up legacy Product
            product = session.exec(
                select(models.Product).where(
                    models.Product.id == item.product_id,
                    models.Product.tenant_id == table.tenant_id,
                )
            ).first()
            if not product:
                raise HTTPException(status_code=400, detail=f"Product {item.product_id} not found")
            product_name = product.name
            price_cents = product.price_cents
            cost_cents = getattr(product, "cost_cents", None)
            product_tax_id = getattr(product, "tax_id", None)
            effective_product_id = product.id
        else:
            # No source specified - try TenantProduct first, then fallback to legacy Product
            tenant_product = session.exec(
                select(models.TenantProduct).where(
                    models.TenantProduct.id == item.product_id,
                    models.TenantProduct.tenant_id == table.tenant_id
                )
            ).first()

            if tenant_product:
                line_tenant_product = tenant_product
                product_name = tenant_product.name
                price_cents = tenant_product.price_cents
                cost_cents = getattr(tenant_product, "cost_cents", None)
                product_tax_id = getattr(tenant_product, "tax_id", None)
                if tenant_product.product_id is not None:
                    effective_product_id = tenant_product.product_id
                else:
                    link_price = _price_cents_from_tenant_product_row(session, tenant_product)
                    if link_price is None:
                        raise HTTPException(
                            status_code=400,
                            detail=(
                                f"Menu item «{tenant_product.name}» has no selling price. "
                                "Set a price in the menu or link a supplier product with a price."
                            ),
                        )
                    new_product = models.Product(
                        name=tenant_product.name,
                        price_cents=link_price,
                        cost_cents=cost_cents,
                        tenant_id=table.tenant_id,
                    )
                    session.add(new_product)
                    session.flush()
                    effective_product_id = new_product.id
                    tenant_product.product_id = new_product.id
                    if tenant_product.price_cents is None:
                        tenant_product.price_cents = link_price
                    session.add(tenant_product)
                    price_cents = link_price
            else:
                # Fallback to legacy Product table
                product = session.exec(
                    select(models.Product).where(
                        models.Product.id == item.product_id,
                        models.Product.tenant_id == table.tenant_id
                    )
                ).first()
                if not product:
                    raise HTTPException(status_code=400, detail=f"Product {item.product_id} not found")
                product_name = product.name
                price_cents = product.price_cents
                cost_cents = getattr(product, "cost_cents", None)
                product_tax_id = getattr(product, "tax_id", None)
                effective_product_id = product.id

        price_cents = _finalize_menu_order_line_price_cents(
            session,
            tenant_id=table.tenant_id,
            request_product_id=item.product_id,
            effective_product_id=effective_product_id,
            line_tenant_product=line_tenant_product,
            price_cents=price_cents,
            product_name=product_name,
        )

        # Validate customizations early so per-option price deltas adjust list price before promo (#451)
        raw_answers = item.customization_answers if hasattr(item, "customization_answers") else None
        item_answers, cust_summary, cust_delta_cents = validate_and_normalize_customization_answers(
            session, table.tenant_id, effective_product_id, raw_answers
        )
        if cust_delta_cents:
            price_cents = max(0, int(price_cents) + int(cust_delta_cents))

        # Apply eligible line promo (#322) — discount tax-inclusive list price, recompute tax
        product_category = None
        eff_product = session.get(models.Product, effective_product_id)
        if eff_product and eff_product.category:
            product_category = eff_product.category
        elif line_tenant_product is not None:
            catalog_item = session.get(models.ProductCatalog, line_tenant_product.catalog_id)
            if catalog_item and catalog_item.category:
                product_category = catalog_item.category
        promo_applied = promo_svc.resolve_line_price(
            session,
            tenant_id=table.tenant_id,
            list_price_cents=price_cents,
            product_category=product_category,
            channel=models.OrderChannel.table.value,
        )
        list_price_cents = promo_applied["list_price_cents"]
        unit_discount_cents = promo_applied["discount_cents"]
        promo_id = promo_applied["promo_id"]
        promo_snapshot = promo_applied["promo_snapshot"]
        price_cents = promo_applied["price_cents"]

        # Resolve tax for this line (product override or tenant default)
        effective_tax = _get_effective_tax(session, table.tenant_id, product_tax_id, order_date)
        tax_id = effective_tax.id if effective_tax else None
        tax_rate = effective_tax.rate_percent if effective_tax else 0
        line_tax_cents = _tax_amount_cents_inclusive(price_cents, item.quantity, tax_rate) if effective_tax else 0

        # Check if this product already exists in the order with same customization (only active, non-removed items)
        # Match by effective_product_id and same customization_answers so we merge only when preferences match
        raw_lm = getattr(item, "line_modifiers", None)
        norm_modifiers, lm_summary = validate_and_normalize_line_modifiers(raw_lm)
        existing_items = session.exec(
            select(models.OrderItem).where(
                models.OrderItem.order_id == order.id,
                models.OrderItem.product_id == effective_product_id,
                models.OrderItem.removed_by_customer == False,
                models.OrderItem.status != models.OrderItemStatus.delivered
            )
        ).all()
        existing_item = None
        item_note = normalize_order_note(item.notes)
        for ei in existing_items:
            ei_answers = ei.customization_answers or {}
            if (
                customization_dicts_equal(ei_answers, item_answers or {})
                and line_modifiers_equal(getattr(ei, "line_modifiers", None), norm_modifiers)
                and order_notes_equal(ei.notes, item_note)
                and (getattr(ei, "promo_id", None) == promo_id)
                and (getattr(ei, "price_cents", None) == price_cents)
            ):
                existing_item = ei
                break

        if existing_item:
            existing_item.quantity += item.quantity
            if location_flagged:
                existing_item.location_flagged = True
            # Recompute tax for new total quantity
            existing_item.tax_id = tax_id
            existing_item.tax_rate_percent = tax_rate if effective_tax else None
            existing_item.tax_amount_cents = _tax_amount_cents_inclusive(
                price_cents, existing_item.quantity, tax_rate
            ) if effective_tax else None
            session.add(existing_item)
        else:
            status_product = session.get(models.Product, effective_product_id)
            skip_kds = product_skips_kitchen(status_product)
            course_n, held_n = line_pacing_fields(
                tenant=tenant, product=status_product, skip_kitchen=skip_kds
            )
            order_item = models.OrderItem(
                order_id=order.id,
                product_id=effective_product_id,
                product_name=product_name,
                quantity=item.quantity,
                price_cents=price_cents,
                cost_cents=cost_cents,
                notes=item_note,
                customization_answers=item_answers if item_answers else None,
                customization_summary=cust_summary,
                line_modifiers=norm_modifiers,
                line_modifiers_summary=lm_summary,
                status=initial_order_item_status(status_product),
                course=course_n,
                held=held_n,
                added_by_session=order_data.session_id,
                location_flagged=location_flagged,
                tax_id=tax_id,
                tax_rate_percent=tax_rate if effective_tax else None,
                tax_amount_cents=line_tax_cents if effective_tax else None,
                list_price_cents=list_price_cents,
                discount_cents=unit_discount_cents,
                promo_id=promo_id,
                promo_snapshot=promo_snapshot,
            )
            session.add(order_item)
    
    # After adding items, recompute order status (paid orders may leave completed → paid if new work)
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order.id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    logger.debug("Recomputed order status from items: %s", order.status.value)
    
    session.commit()
    session.refresh(order)

    if is_new_order:
        from . import platform_activation as platform_activation_svc

        platform_activation_svc.claim_activation_event_best_effort(
            table.tenant_id, platform_activation_svc.EVENT_FIRST_ORDER
        )

    # Auto-deduct inventory if enabled for tenant
    tenant = session.get(models.Tenant, table.tenant_id)
    if tenant and getattr(tenant, "inventory_tracking_enabled", False):
        try:
            deduct_inventory_for_order(session, order, tenant)
            session.commit()
            logger.info(f"Inventory deducted for order #{order.id}")
        except Exception as e:
            # Log but don't fail the order - inventory can go negative
            logger.warning(f"Inventory deduction warning for order #{order.id}: {e}")

    # Publish to Redis for real-time updates
    publish_order_update(table.tenant_id, {
        "type": "new_order" if is_new_order else "items_added",
        "order_id": order.id,
        "table_name": table.name,
        "status": order.status.value,
        "created_at": order.created_at.isoformat()
    }, table_id=table.id)

    # Remove this device's draft cart lines after they were submitted to the shared order
    if order_data.session_id and _table_allows_shared_cart(table):
        table_cart_svc.remove_session_items(get_redis(), table.id, order_data.session_id.strip())
        _publish_cart_updated(table)

    return JSONResponse(content={
        "status": "created" if is_new_order else "updated",
        "order_id": order.id,
        "session_id": order.session_id,
        "customer_name": order.customer_name,
    })


# ============ PUBLIC: PAYMENT REQUEST & CALL WAITER ============


class PaymentRequest(_BaseModel):
    payment_method: str  # 'cash', 'card_terminal'
    message: str | None = None  # Optional message/observation from customer


@app.post("/menu/{table_token}/order/{order_id}/request-payment")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def request_payment(
    request: Request,
    table_token: str,
    order_id: int,
    payment_request: PaymentRequest,
    session: Session = Depends(get_session),
) -> dict:
    """
    Public endpoint - customer requests payment via cash or card terminal.
    Notifies staff via WebSocket so they can come to the table.
    """
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    if not table.is_active:
        raise HTTPException(status_code=403, detail="Table is not active.")

    order = session.get(models.Order, order_id)
    if not order or order.table_id != table.id:
        raise HTTPException(status_code=404, detail="Order not found for this table.")

    if order.status == models.OrderStatus.paid:
        raise HTTPException(status_code=400, detail="Order is already paid.")

    if order.bill_requested_at is None:
        order.bill_requested_at = datetime.now(timezone.utc)

    # Store the requested payment method on the order
    order.payment_method = payment_request.payment_method

    # Append customer message to notes if provided
    if payment_request.message:
        order.notes = f"{order.notes or ''}\n[CUSTOMER NOTE] {payment_request.message}".strip()

    session.commit()
    session.refresh(order)

    # Resolve assigned waiter (table-level, then floor-level fallback)
    effective_waiter_id = table.assigned_waiter_id
    effective_waiter_name = None
    if not effective_waiter_id and table.floor_id:
        floor = session.get(models.Floor, table.floor_id)
        if floor:
            effective_waiter_id = floor.default_waiter_id
    if effective_waiter_id:
        waiter = session.get(models.User, effective_waiter_id)
        if waiter:
            effective_waiter_name = waiter.full_name or waiter.email

    # Notify staff via WebSocket
    publish_order_update(table.tenant_id, {
        "type": "payment_requested",
        "order_id": order.id,
        "table_name": table.name,
        "table_id": table.id,
        "payment_method": payment_request.payment_method,
        "message": payment_request.message,
        "assigned_waiter_id": effective_waiter_id,
        "assigned_waiter_name": effective_waiter_name,
    }, table_id=table.id)

    return JSONResponse(content={
        "status": "payment_requested",
        "order_id": order.id,
        "payment_method": payment_request.payment_method,
    })


class CallWaiterRequest(_BaseModel):
    message: str | None = None  # Optional message/reason


@app.post("/menu/{table_token}/call-waiter")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def call_waiter(
    request: Request,
    table_token: str,
    waiter_request: CallWaiterRequest,
    session: Session = Depends(get_session),
) -> dict:
    """
    Public endpoint - customer requests a waiter to come to the table.
    Sends a real-time notification to staff via WebSocket.
    """
    table = session.exec(
        select(models.Table).where(models.Table.token == table_token)
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    if not table.is_active:
        raise HTTPException(status_code=403, detail="Table is not active.")

    # Resolve assigned waiter (table-level, then floor-level fallback)
    effective_waiter_id = table.assigned_waiter_id
    effective_waiter_name = None
    if not effective_waiter_id and table.floor_id:
        floor = session.get(models.Floor, table.floor_id)
        if floor:
            effective_waiter_id = floor.default_waiter_id
    if effective_waiter_id:
        waiter = session.get(models.User, effective_waiter_id)
        if waiter:
            effective_waiter_name = waiter.full_name or waiter.email

    # Notify staff via WebSocket
    publish_order_update(table.tenant_id, {
        "type": "call_waiter",
        "table_name": table.name,
        "table_id": table.id,
        "message": waiter_request.message,
        "assigned_waiter_id": effective_waiter_id,
        "assigned_waiter_name": effective_waiter_name,
    }, table_id=table.id)

    return JSONResponse(content={
        "status": "waiter_called",
        "table_name": table.name,
    })


# ============ ORDERS (Protected) ============


def _tip_presets_from_request(raw: Any) -> list[int]:
    """Validate owner-submitted tip presets: 0–4 unique integers 0–100."""
    if not isinstance(raw, list):
        raise HTTPException(
            status_code=400, detail="tip_preset_percents must be a JSON array"
        )
    out: list[int] = []
    for x in raw:
        try:
            v = int(x)
        except (TypeError, ValueError):
            continue
        if 0 <= v <= 100:
            out.append(v)
    seen: set[int] = set()
    uniq: list[int] = []
    for v in out:
        if v not in seen:
            seen.add(v)
            uniq.append(v)
    if len(uniq) > 4:
        raise HTTPException(
            status_code=400, detail="At most 4 tip percentages are allowed"
        )
    return uniq


def _allowed_tip_presets(tenant: models.Tenant) -> list[int]:
    """Presets offered at checkout; None in DB means legacy default 5/10/15/20."""
    raw = tenant.tip_preset_percents
    if raw is None:
        return [5, 10, 15, 20]
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return []
    if not isinstance(raw, list):
        return []
    try:
        return _tip_presets_from_request(raw)
    except HTTPException:
        return []


def _active_order_subtotal_cents(session: Session, order_id: int) -> int:
    items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order_id)
    ).all()
    active = [
        i
        for i in items
        if not i.removed_by_customer
        and i.removed_by_user_id is None
        and i.status != models.OrderItemStatus.cancelled
    ]
    return sum(i.price_cents * i.quantity for i in active)


def _tenant_tip_entry_mode(tenant: models.Tenant) -> str:
    raw = getattr(tenant, "tip_entry_mode", None) or "preset"
    if raw not in ("preset", "overpayment"):
        return "preset"
    return raw


def _effective_waiter_for_tip(session: Session, order: models.Order) -> int | None:
    if order.table_id is None:
        return None
    table = session.get(models.Table, order.table_id)
    if not table:
        return None
    if table.assigned_waiter_id:
        return table.assigned_waiter_id
    if table.floor_id:
        floor = session.get(models.Floor, table.floor_id)
        if floor and floor.default_waiter_id:
            return floor.default_waiter_id
    return None


def _resolve_tip_for_mark_paid(
    session: Session,
    tenant: models.Tenant,
    order_id: int,
    payment_data: models.OrderMarkPaid,
) -> tuple[int | None, int]:
    """Returns (tip_percent_applied, tip_amount_cents)."""
    mode = _tenant_tip_entry_mode(tenant)
    if mode == "overpayment":
        if payment_data.tip_amount_cents is None:
            raise HTTPException(
                status_code=400,
                detail="tip_amount_cents is required when tip entry mode is overpayment",
            )
        tip_amt = int(payment_data.tip_amount_cents)
        if tip_amt < 0:
            raise HTTPException(status_code=400, detail="Invalid tip_amount_cents")
        if tip_amt > 100_000_000:
            raise HTTPException(status_code=400, detail="tip_amount_cents too large")
        subtotal = _active_order_subtotal_cents(session, order_id)
        if subtotal <= 0 and tip_amt > 0:
            raise HTTPException(status_code=400, detail="Cannot add a tip to an empty order")
        if payment_data.amount_paid_cents is not None:
            ap = int(payment_data.amount_paid_cents)
            if ap < subtotal + tip_amt:
                raise HTTPException(
                    status_code=400,
                    detail="amount_paid_cents must cover subtotal and tip",
                )
        return None, tip_amt
    if payment_data.tip_amount_cents is not None:
        raise HTTPException(
            status_code=400,
            detail="tip_amount_cents is only used when tip entry mode is overpayment",
        )
    if payment_data.amount_paid_cents is not None:
        raise HTTPException(
            status_code=400,
            detail="amount_paid_cents is only used when tip entry mode is overpayment",
        )
    return _resolve_tip_on_mark_paid(
        session, tenant, order_id, payment_data.tip_percent
    )


def _resolve_tip_on_mark_paid(
    session: Session,
    tenant: models.Tenant,
    order_id: int,
    tip_percent: int | None,
) -> tuple[int | None, int]:
    """Returns (tip_percent_applied, tip_amount_cents)."""
    subtotal = _active_order_subtotal_cents(session, order_id)
    tp = 0 if tip_percent is None else int(tip_percent)
    if tp < 0 or tp > 100:
        raise HTTPException(status_code=400, detail="Invalid tip_percent")
    if tp == 0:
        return None, 0
    allowed = _allowed_tip_presets(tenant)
    if not allowed:
        raise HTTPException(
            status_code=400, detail="Tips are disabled for this restaurant"
        )
    if tp not in allowed:
        raise HTTPException(
            status_code=400, detail="Tip percent is not allowed for this restaurant"
        )
    if subtotal <= 0:
        raise HTTPException(status_code=400, detail="Cannot add a tip to an empty order")
    amt = (subtotal * tp + 50) // 100
    return tp, amt


def compute_order_status_from_items(items: list[models.OrderItem]) -> models.OrderStatus:
    """Compute order status from item statuses (single source of truth)."""
    if not items:
        return models.OrderStatus.pending
    
    # Filter out removed items for status computation (removed by customer OR staff)
    active_items = [item for item in items if not item.removed_by_customer and item.removed_by_user_id is None]
    if not active_items:
        return models.OrderStatus.cancelled
    
    # Check if all items are delivered
    all_delivered = all(item.status == models.OrderItemStatus.delivered for item in active_items)
    if all_delivered:
        return models.OrderStatus.completed
    
    # Check if some items are delivered (partial delivery)
    any_delivered = any(item.status == models.OrderItemStatus.delivered for item in active_items)
    if any_delivered:
        return models.OrderStatus.partially_delivered
    
    # Check if all items are ready
    all_ready = all(item.status == models.OrderItemStatus.ready for item in active_items)
    if all_ready:
        return models.OrderStatus.ready
    
    # Check if any item is preparing or ready
    any_preparing_or_ready = any(
        item.status in [models.OrderItemStatus.preparing, models.OrderItemStatus.ready] 
        for item in active_items
    )
    if any_preparing_or_ready:
        return models.OrderStatus.preparing
    
    # All items are pending
    return models.OrderStatus.pending


def recompute_order_status_preserving_payment(
    order: models.Order,
    items: list[models.OrderItem],
) -> None:
    """
    Update order.status from items.

    Unpaid orders follow item-derived workflow status.
    Paid orders stay ``paid`` while service is unfinished (pre-pay); when all
    items are delivered they become ``completed`` so they leave Active Orders (#345).
    Do not overwrite ``out_for_delivery`` (courier journey).
    """
    if order.status == models.OrderStatus.cancelled:
        return
    if order.status == models.OrderStatus.out_for_delivery:
        return
    paid = order.paid_at is not None or order.status == models.OrderStatus.paid
    if paid:
        computed = compute_order_status_from_items(items)
        if computed == models.OrderStatus.completed:
            order.status = models.OrderStatus.completed
        else:
            order.status = models.OrderStatus.paid
        return
    order.status = compute_order_status_from_items(items)


@app.post("/orders/offline-cash")
def create_offline_cash_order_endpoint(
    body: models.OfflineCashOrderCreate,
    current_user: Annotated[
        models.User,
        Depends(require_permission(Permission.ORDER_UPDATE_STATUS, Permission.ORDER_MARK_PAID)),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Staff: sync a sale queued while offline (cash paid, or deferred card unpaid). Idempotent."""
    if not body.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")

    from app.offline_order_service import create_offline_cash_order

    lines = [
        {"product_id": it.product_id, "quantity": it.quantity, "notes": it.notes}
        for it in body.items
    ]
    order, outcome = create_offline_cash_order(
        session,
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        idempotency_key=body.idempotency_key,
        table_id=body.table_id,
        lines=lines,
        notes=body.notes,
        customer_name=body.customer_name,
        payment_intent=body.payment_intent or "cash",
        tip_amount_cents=body.tip_amount_cents,
    )
    if not order:
        detail = outcome.get("detail", "create_failed")
        if detail in ("invalid_idempotency_key",):
            raise HTTPException(status_code=400, detail="idempotency_key must be 8–64 characters")
        if detail == "invalid_payment_intent":
            raise HTTPException(
                status_code=400,
                detail="payment_intent must be 'cash' or 'card'",
            )
        if detail == "tip_not_allowed_for_card":
            raise HTTPException(
                status_code=400,
                detail="Tips are only allowed on offline cash sales, not deferred card",
            )
        if detail in ("invalid_tip_amount_cents",):
            raise HTTPException(status_code=400, detail="Invalid tip_amount_cents")
        if detail == "tip_amount_cents_too_large":
            raise HTTPException(status_code=400, detail="tip_amount_cents too large")
        if detail == "table_not_found":
            raise HTTPException(status_code=404, detail="Table not found")
        if detail == "table_not_active":
            raise HTTPException(
                status_code=400,
                detail="Table is not active. Use Take Away or activate the table first.",
            )
        if detail == "no_lines":
            raise HTTPException(status_code=400, detail="Order must have at least one item")
        if str(detail).startswith("product_not_found"):
            raise HTTPException(status_code=400, detail=f"Product not found: {detail.split(':', 1)[-1]}")
        if detail == "idempotency_orphan":
            raise HTTPException(status_code=409, detail="Idempotency key refers to a missing order")
        raise HTTPException(status_code=400, detail=str(detail))

    table = session.get(models.Table, order.table_id) if order.table_id else None
    intent = outcome.get("payment_intent") or (body.payment_intent or "cash")
    tip_out = outcome.get("tip_amount_cents")
    if tip_out is None:
        tip_out = int(order.tip_amount_cents or 0) or None
    return {
        "status": outcome.get("status", "created"),
        "order_id": order.id,
        "payment_method": order.payment_method,
        "payment_intent": intent,
        "needs_payment": bool(outcome.get("needs_payment", order.paid_at is None)),
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "table_id": order.table_id,
        "table_name": table.name if table else None,
        "idempotency_key": body.idempotency_key.strip(),
        "tip_amount_cents": tip_out,
    }


@app.post("/orders/offline-add-items")
def offline_add_items_endpoint(
    body: models.OfflineAddItemsCreate,
    current_user: Annotated[
        models.User,
        Depends(require_permission(Permission.ORDER_UPDATE_STATUS)),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Staff: sync add-item queued while offline onto an open table order. Idempotent; 409 on conflict (#590)."""
    if not body.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")

    from app.offline_order_service import add_items_to_open_order_offline

    lines = [
        {"product_id": it.product_id, "quantity": it.quantity, "notes": it.notes}
        for it in body.items
    ]
    order, outcome = add_items_to_open_order_offline(
        session,
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        idempotency_key=body.idempotency_key,
        order_id=body.order_id,
        table_id=body.table_id,
        lines=lines,
        expected_fingerprint=body.expected_fingerprint,
        force=bool(body.force),
    )
    if outcome.get("status") == "conflict":
        raise HTTPException(
            status_code=409,
            detail={
                "code": outcome.get("code") or outcome.get("detail") or "order_changed",
                "message": (
                    "Order is no longer open for offline add-item"
                    if outcome.get("code") == "order_not_open"
                    else "Server order changed since this add-item was queued"
                ),
                "order_id": outcome.get("order_id"),
                "order_status": outcome.get("order_status"),
                "paid": outcome.get("paid"),
                "current_fingerprint": outcome.get("current_fingerprint"),
                "expected_fingerprint": outcome.get("expected_fingerprint"),
                "items_summary": outcome.get("items_summary") or [],
            },
        )
    if not order:
        detail = outcome.get("detail", "add_failed")
        if detail in ("invalid_idempotency_key",):
            raise HTTPException(status_code=400, detail="idempotency_key must be 8–64 characters")
        if detail == "invalid_expected_fingerprint":
            raise HTTPException(
                status_code=400,
                detail="expected_fingerprint must be 8–64 characters",
            )
        if detail == "order_not_found":
            raise HTTPException(status_code=404, detail="Order not found")
        if detail == "table_not_found":
            raise HTTPException(status_code=404, detail="Table not found")
        if detail == "order_table_mismatch":
            raise HTTPException(status_code=400, detail="Order does not belong to this table")
        if detail == "no_lines":
            raise HTTPException(status_code=400, detail="Order must have at least one item")
        if str(detail).startswith("product_not_found"):
            raise HTTPException(status_code=400, detail=f"Product not found: {detail.split(':', 1)[-1]}")
        if detail == "idempotency_orphan":
            raise HTTPException(status_code=409, detail="Idempotency key refers to a missing order")
        raise HTTPException(status_code=400, detail=str(detail))

    table = session.get(models.Table, order.table_id) if order.table_id else None
    return {
        "status": outcome.get("status", "created"),
        "order_id": order.id,
        "table_id": order.table_id,
        "table_name": table.name if table else None,
        "fingerprint": outcome.get("fingerprint"),
        "idempotency_key": body.idempotency_key.strip(),
    }


@app.post("/orders/satisfecho-delivery")
def create_satisfecho_delivery_order_endpoint(
    body: models.SatisfechoDeliveryOrderCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_UPDATE_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Staff: create a first-party Satisfecho Delivery order (no table / marketplace)."""
    if not body.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")
    address = (body.delivery_address or "").strip()
    if not address:
        raise HTTPException(status_code=400, detail="delivery_address is required")

    phone = None
    if body.customer_phone and body.customer_phone.strip():
        try:
            phone = normalize_phone_e164(body.customer_phone, settings.default_phone_country)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid customer_phone")

    from app.delivery_order_service import create_satisfecho_delivery_order

    lines = [
        {"product_id": it.product_id, "quantity": it.quantity, "notes": it.notes}
        for it in body.items
    ]
    order, outcome = create_satisfecho_delivery_order(
        session,
        tenant_id=current_user.tenant_id,
        lines=lines,
        delivery_address=address,
        customer_phone=phone,
        customer_name=body.customer_name,
        notes=body.notes,
        courier_user_id=body.courier_user_id,
        delivery_latitude=body.delivery_latitude,
        delivery_longitude=body.delivery_longitude,
    )
    if not order:
        detail = outcome.get("detail", "create_failed")
        if detail == "delivery_address_required":
            raise HTTPException(status_code=400, detail="delivery_address is required")
        if detail == "invalid_courier_user":
            raise HTTPException(status_code=400, detail="courier_user_id must be a courier in this tenant")
        if detail == "no_lines":
            raise HTTPException(status_code=400, detail="Order must have at least one item")
        if str(detail).startswith("product_not_found"):
            raise HTTPException(status_code=400, detail=f"Product not found: {detail.split(':', 1)[-1]}")
        raise HTTPException(status_code=400, detail=str(detail))

    d_lat = getattr(order, "delivery_latitude", None)
    d_lon = getattr(order, "delivery_longitude", None)
    return {
        "id": order.id,
        "status": order.status.value,
        "order_channel": _order_channel_value(order),
        "delivery_address": order.delivery_address,
        "customer_phone": order.customer_phone,
        "customer_name": order.customer_name,
        "notes": order.notes,
        "courier_user_id": order.courier_user_id,
        "delivery_latitude": float(d_lat) if d_lat is not None else None,
        "delivery_longitude": float(d_lon) if d_lon is not None else None,
        "table_id": order.table_id,
        "created_at": order.created_at.isoformat() if order.created_at else None,
    }


@app.put("/orders/{order_id}/delivery")
def update_order_delivery(
    order_id: int,
    body: models.OrderDeliveryUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_UPDATE_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Staff: update delivery metadata on a Satisfecho Delivery order."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    if _order_channel_value(order) != models.OrderChannel.satisfecho_delivery.value:
        raise HTTPException(
            status_code=400,
            detail="Only Satisfecho Delivery orders can update delivery fields via this endpoint",
        )

    updates = body.model_dump(exclude_unset=True)
    if "delivery_address" in updates:
        address = (updates["delivery_address"] or "").strip()
        if not address:
            raise HTTPException(status_code=400, detail="delivery_address cannot be empty")
        order.delivery_address = address
    if "customer_phone" in updates:
        raw_phone = updates["customer_phone"]
        if raw_phone and str(raw_phone).strip():
            try:
                order.customer_phone = normalize_phone_e164(
                    str(raw_phone), settings.default_phone_country
                )
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid customer_phone")
        else:
            order.customer_phone = None
    if "customer_name" in updates:
        name = updates["customer_name"]
        order.customer_name = (name or "").strip() or None
    if "notes" in updates:
        from app.order_notes import normalize_order_note

        order.notes = normalize_order_note(updates["notes"])
    if "courier_user_id" in updates:
        cid = updates["courier_user_id"]
        if cid is None:
            order.courier_user_id = None
        else:
            courier = session.get(models.User, cid)
            if (
                not courier
                or courier.tenant_id != current_user.tenant_id
                or courier.role != models.UserRole.courier
            ):
                raise HTTPException(
                    status_code=400,
                    detail="courier_user_id must be a courier in this tenant",
                )
            order.courier_user_id = cid
    if "delivery_latitude" in updates or "delivery_longitude" in updates:
        from app.delivery_order_service import _normalize_delivery_coords

        lat_in = updates.get(
            "delivery_latitude", getattr(order, "delivery_latitude", None)
        )
        lon_in = updates.get(
            "delivery_longitude", getattr(order, "delivery_longitude", None)
        )
        # Explicit null clears both; partial updates require a valid pair.
        if (
            ("delivery_latitude" in updates and updates["delivery_latitude"] is None)
            or (
                "delivery_longitude" in updates
                and updates["delivery_longitude"] is None
            )
        ):
            order.delivery_latitude = None
            order.delivery_longitude = None
        else:
            lat, lon = _normalize_delivery_coords(lat_in, lon_in)
            if lat is None or lon is None:
                raise HTTPException(
                    status_code=400,
                    detail="delivery_latitude and delivery_longitude must be a valid pair",
                )
            order.delivery_latitude = lat
            order.delivery_longitude = lon

    session.add(order)
    session.commit()
    session.refresh(order)
    d_lat = getattr(order, "delivery_latitude", None)
    d_lon = getattr(order, "delivery_longitude", None)
    return {
        "id": order.id,
        "order_channel": _order_channel_value(order),
        "delivery_address": order.delivery_address,
        "customer_phone": order.customer_phone,
        "customer_name": order.customer_name,
        "notes": order.notes,
        "courier_user_id": order.courier_user_id,
        "delivery_latitude": float(d_lat) if d_lat is not None else None,
        "delivery_longitude": float(d_lon) if d_lon is not None else None,
    }


@app.get("/orders")
def list_orders(
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    include_removed: bool = Query(False, description="Include removed items in response"),
    session: Session = Depends(get_session)
) -> list[dict]:
    orders = session.exec(
        select(models.Order)
        .where(models.Order.tenant_id == current_user.tenant_id)
        .where(models.Order.deleted_at.is_(None))
        .order_by(models.Order.created_at.desc())
    ).all()

    tenant_row = session.get(models.Tenant, current_user.tenant_id)
    station_rows = session.exec(
        select(models.KitchenStation).where(
            models.KitchenStation.tenant_id == current_user.tenant_id
        )
    ).all()
    station_by_id = {s.id: s for s in station_rows if s.id is not None}

    hub_by_order = hub_ff.fulfillments_by_order_ids(
        session, [o.id for o in orders if o.id is not None]
    )
    group_for_user = rg.get_group_for_tenant(session, current_user.tenant_id)
    can_request_hub = bool(
        group_for_user
        and group_for_user.hub_tenant_id
        and group_for_user.hub_tenant_id != current_user.tenant_id
    )

    result = []
    for order in orders:
        table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
        
        # Get items, optionally including removed ones
        if include_removed:
            items = session.exec(
                select(models.OrderItem)
                .where(models.OrderItem.order_id == order.id)
                .order_by(models.OrderItem.removed_by_customer.asc(), models.OrderItem.id.asc())
            ).all()
        else:
            items = session.exec(
                select(models.OrderItem)
                .where(
                    models.OrderItem.order_id == order.id,
                    models.OrderItem.removed_by_customer == False
                )
            ).all()
        
        # Display status from items; paid + fully delivered → completed for Active/History (#345)
        status_items = session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == order.id)
        ).all()
        if order.status == models.OrderStatus.cancelled:
            computed_status = models.OrderStatus.cancelled
        elif order.status == models.OrderStatus.out_for_delivery:
            computed_status = models.OrderStatus.out_for_delivery
        elif order.paid_at is not None or order.status == models.OrderStatus.paid:
            item_status = compute_order_status_from_items(list(status_items))
            computed_status = (
                models.OrderStatus.completed
                if item_status == models.OrderStatus.completed
                else models.OrderStatus.paid
            )
        else:
            computed_status = compute_order_status_from_items(list(status_items))
        
        # Get all items for removed count calculation
        all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order.id)).all()
        
        # Calculate total from active items only (exclude items removed by customer OR staff, and cancelled)
        active_items = [
            item for item in all_items
            if not item.removed_by_customer and item.removed_by_user_id is None and item.status != models.OrderItemStatus.cancelled
        ]
        # Do not list orders that have no products (empty orders are not allowed)
        if len(active_items) == 0:
            continue
        subtotal_cents = sum(item.price_cents * item.quantity for item in active_items)
        tip_amt = int(order.tip_amount_cents or 0)
        loyalty_discount = order_level_discount_cents(order)
        # Server-authoritative payable (#455/#482): delivery fee + floor surcharge + loyalty + tip
        total_cents = order_pay_svc.order_due_cents(session, order, include_tip=True)
        delivery_fee_cents = order_pay_svc.order_delivery_fee_for_display(order)
        floor_surcharge_cents = order_pay_svc.order_floor_surcharge_for_display(session, order)
        floor_surcharge_percent = order_pay_svc.order_floor_surcharge_percent_for_display(
            session, order
        )

        # Product categories for kitchen/bar display filtering (one query per order)
        product_ids = list({i.product_id for i in items})
        product_map = {}
        if product_ids:
            products = session.exec(
                select(models.Product).where(models.Product.id.in_(product_ids))
            ).all()
            product_map = {p.id: p for p in products}

        # Billing customer for Factura (if set)
        billing_customer = None
        if order.billing_customer_id:
            bc = session.get(models.BillingCustomer, order.billing_customer_id)
            if bc and bc.tenant_id == current_user.tenant_id:
                billing_customer = {
                    "id": bc.id,
                    "name": bc.name,
                    "company_name": bc.company_name,
                    "tax_id": bc.tax_id,
                    "address": bc.address,
                    "email": bc.email,
                    "phone": bc.phone,
                    "birth_date": bc.birth_date.isoformat() if bc.birth_date else None,
                }

        from .kitchen_sla import parse_category_prep_map, resolve_line_expected_minutes

        category_prep_map = parse_category_prep_map(
            getattr(tenant_row, "kitchen_expected_prep_by_category", None) if tenant_row else None
        )
        order_items_json: list[dict] = []
        for oi in items:
            prod = product_map.get(oi.product_id) if product_map else None
            if tenant_row:
                kid, knm, krt = resolve_order_item_kds(prod, tenant_row, station_by_id)
            else:
                kid, knm, krt = None, None, "kitchen"
            prod_category = getattr(prod, "category", None) if prod else None
            expected_prep = resolve_line_expected_minutes(
                product_expected=getattr(prod, "expected_prep_minutes", None) if prod else None,
                category=prod_category,
                category_map=category_prep_map,
            )
            order_items_json.append(
                {
                    "id": oi.id,
                    "product_name": oi.product_name,
                    "quantity": oi.quantity,
                    "price_cents": oi.price_cents,
                    "notes": oi.notes,
                    "customization_answers": getattr(oi, "customization_answers", None) or None,
                    "customization_summary": getattr(oi, "customization_summary", None) or None,
                    "line_modifiers": getattr(oi, "line_modifiers", None) or None,
                    "line_modifiers_summary": getattr(oi, "line_modifiers_summary", None) or None,
                    "status": oi.status.value if hasattr(oi.status, "value") else str(oi.status),
                    "status_updated_at": (
                        oi.status_updated_at.isoformat()
                        if getattr(oi, "status_updated_at", None)
                        else None
                    ),
                    "removed_by_customer": oi.removed_by_customer,
                    "removed_at": oi.removed_at.isoformat() if oi.removed_at else None,
                    "removed_reason": oi.removed_reason,
                    "tax_id": getattr(oi, "tax_id", None),
                    "tax_rate_percent": getattr(oi, "tax_rate_percent", None),
                    "tax_amount_cents": getattr(oi, "tax_amount_cents", None),
                    "category": prod_category,
                    "expected_prep_minutes": expected_prep,
                    "kitchen_station_id": kid,
                    "kitchen_station_name": knm,
                    "kitchen_station_route": krt,
                    "skip_kitchen": product_skips_kitchen(prod),
                    "course": normalize_course(getattr(oi, "course", None)),
                    "held": bool(getattr(oi, "held", False)),
                }
            )

        tg_label = None
        if table:
            tg_label = _table_group_display_label(session, current_user.tenant_id, table)

        channel = _order_channel_value(order)
        table_display = "Unknown"
        if channel == models.OrderChannel.satisfecho_delivery.value:
            table_display = "Satisfecho Delivery"
        elif getattr(order, "delivery_integration_id", None) or channel == models.OrderChannel.marketplace.value:
            table_display = "Delivery"
        elif table:
            table_display = table.name

        row_out = {
            "id": order.id,
            "table_name": table_display,
            "table_id": table.id if table else None,
            "table_token": table.token if table else None,
            "status": computed_status.value,
            "notes": order.notes,
            "session_id": order.session_id,
            "customer_name": order.customer_name,
            "invoice_email": getattr(order, "invoice_email", None),
            "invoice_email_sent_at": (
                order.invoice_email_sent_at.isoformat()
                if getattr(order, "invoice_email_sent_at", None)
                else None
            ),
            "billing_customer_id": order.billing_customer_id,
            "billing_customer": billing_customer,
            "created_at": order.created_at.isoformat(),
            "paid_at": order.paid_at.isoformat() if order.paid_at else None,
            "payment_method": order.payment_method,
            "staff_urgent": bool(getattr(order, "staff_urgent", False)),
            "order_channel": channel,
            "delivery_address": getattr(order, "delivery_address", None),
            "customer_phone": getattr(order, "customer_phone", None),
            "courier_user_id": getattr(order, "courier_user_id", None),
            "delivery_latitude": (
                float(order.delivery_latitude)
                if getattr(order, "delivery_latitude", None) is not None
                else None
            ),
            "delivery_longitude": (
                float(order.delivery_longitude)
                if getattr(order, "delivery_longitude", None) is not None
                else None
            ),
            "restaurant_latitude": (
                float(tenant_row.latitude)
                if tenant_row is not None and tenant_row.latitude is not None
                else None
            ),
            "restaurant_longitude": (
                float(tenant_row.longitude)
                if tenant_row is not None and tenant_row.longitude is not None
                else None
            ),
            "delivery_integration_id": getattr(order, "delivery_integration_id", None),
            "external_order_ref": getattr(order, "external_order_ref", None),
            "items": order_items_json,
            "subtotal_cents": subtotal_cents,
            "delivery_fee_cents": delivery_fee_cents,
            "floor_surcharge_cents": floor_surcharge_cents,
            "floor_surcharge_percent": floor_surcharge_percent if floor_surcharge_cents else None,
            "loyalty_membership_id": getattr(order, "loyalty_membership_id", None),
            "loyalty_discount_cents": loyalty_discount,
            "loyalty_units_redeemed": int(getattr(order, "loyalty_units_redeemed", 0) or 0),
            "tip_percent_applied": getattr(order, "tip_percent_applied", None),
            "tip_amount_cents": getattr(order, "tip_amount_cents", None),
            "tip_attributed_user_id": getattr(order, "tip_attributed_user_id", None),
            "total_cents": total_cents,
            "removed_items_count": len([item for item in all_items if item.removed_by_customer]),
            "can_request_hub_fulfillment": can_request_hub and order.id not in hub_by_order,
        }
        recon = order_pay_svc.reconciliation_dict(session, order)
        row_out["amount_due_cents"] = recon["amount_due_cents"]
        row_out["amount_paid_cents"] = recon["amount_paid_cents"]
        row_out["amount_remaining_cents"] = recon["amount_remaining_cents"]
        row_out["payments"] = recon["payments"]
        row_out["guest_sessions"] = recon.get("guest_sessions") or []
        if tg_label:
            row_out["table_group_label"] = tg_label
        ff = hub_by_order.get(order.id) if order.id is not None else None
        if ff:
            row_out["hub_fulfillment"] = hub_ff.fulfillment_to_dict(ff)
        result.append(row_out)
    
    return result


@app.put("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    status_update: models.OrderStatusUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_UPDATE_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")

    if status_update.status == models.OrderStatus.cancelled:
        assert_order_fiscally_mutable(session, current_user.tenant_id, order.id)

    if status_update.status == models.OrderStatus.completed:
        tenant = session.get(models.Tenant, current_user.tenant_id)
        strict_must_pay_svc.enforce_or_override(
            session=session,
            tenant=tenant,
            current_user=current_user,
            order=order,
            override_password=status_update.override_password,
            action="status_completed",
        )

    # Update order status
    order.status = status_update.status

    # For backward compatibility: if updating order-level status, update all active items
    # Map order status to item status
    items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    active_items = [item for item in items if not item.removed_by_customer]
    
    if active_items:
        status_mapping = {
            models.OrderStatus.pending: models.OrderItemStatus.pending,
            models.OrderStatus.preparing: models.OrderItemStatus.preparing,
            models.OrderStatus.ready: models.OrderItemStatus.ready,
            # out_for_delivery: items stay ready (courier en route); no item remapping
            models.OrderStatus.completed: models.OrderItemStatus.delivered,  # completed = all items delivered
            models.OrderStatus.partially_delivered: models.OrderItemStatus.delivered,  # Partial delivery
        }
        
        item_status = status_mapping.get(status_update.status)
        # Reopen (completed/paid → pending/preparing/ready): also remaps delivered lines.
        # Forward complete still skips already-delivered lines.
        reopen_item_statuses = {
            models.OrderItemStatus.pending,
            models.OrderItemStatus.preparing,
            models.OrderItemStatus.ready,
        }
        if item_status:
            for item in active_items:
                if item.status == models.OrderItemStatus.cancelled:
                    continue
                if (
                    item.status == models.OrderItemStatus.delivered
                    and item_status not in reopen_item_statuses
                ):
                    continue
                item.status = item_status
                item.status_updated_at = datetime.now(timezone.utc)
                if item_status == models.OrderItemStatus.ready:
                    item.prepared_by_user_id = current_user.id
                elif item_status == models.OrderItemStatus.delivered:
                    item.delivered_by_user_id = current_user.id
                session.add(item)
    
    session.add(order)
    session.commit()

    # Publish status update
    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(current_user.tenant_id, {
        "type": "status_update",
        "order_id": order.id,
        "table_name": table.name if table else "Unknown",
        "status": order.status.value
    }, table_id=order.table_id)

    # Floor dish-ready alert when ticket moved to ready (#496)
    if status_update.status == models.OrderStatus.ready:
        ready_item_ids = [
            i.id
            for i in active_items
            if i.id is not None and i.status == models.OrderItemStatus.ready
        ]
        tenant_row = session.get(models.Tenant, current_user.tenant_id)
        ready_payload = dish_ready_alert_svc.build_dish_ready_payload(
            session=session,
            tenant=tenant_row,
            order=order,
            table=table,
            actor_user_id=current_user.id,
            item_ids=ready_item_ids,
        )
        if ready_payload:
            publish_order_update(
                current_user.tenant_id, ready_payload, table_id=order.table_id
            )
    
    return {"status": "updated", "order_id": order.id, "new_status": order.status.value}


@app.put("/orders/{order_id}/mark-paid")
def mark_order_paid(
    order_id: int,
    payment_data: models.OrderMarkPaid,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_MARK_PAID))],
    session: Session = Depends(get_session)
) -> dict:
    """Mark order as paid manually (for cash/terminal payments). Pays remaining balance as one leg."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status == models.OrderStatus.paid or order.paid_at:
        raise HTTPException(status_code=400, detail="Order is already paid.")
    if order.status == models.OrderStatus.cancelled:
        raise HTTPException(status_code=400, detail="Cannot mark a cancelled order as paid.")
    
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tip_pct, tip_amt = _resolve_tip_for_mark_paid(
        session, tenant, order_id, payment_data
    )

    # Allow pre-pay: staff can mark as paid even when not all items are delivered (e.g. customer pays before food is ready).
    # Do not clear bill_requested_at here — unmark-paid needs it for /tables/with-status payment_pending (GitHub #190).
    order.tip_percent_applied = tip_pct
    order.tip_amount_cents = tip_amt if tip_amt else None
    order.tip_attributed_user_id = _effective_waiter_for_tip(session, order)
    session.add(order)
    session.flush()
    # Snapshot floor/terrace surcharge before computing due (#482)
    order_pay_svc.snapshot_floor_surcharge_on_settle(session, order)
    session.flush()

    due = order_pay_svc.order_due_cents(session, order, include_tip=True)
    already = order_pay_svc.amount_paid_cents(session, order.id)
    remaining = max(0, due - already)
    method = (payment_data.payment_method or "cash").strip() or "cash"

    if remaining > 0:
        _payment, recon = order_pay_svc.record_payment(
            session,
            order=order,
            amount_cents=remaining,
            payment_method=method,
            paid_by_user_id=current_user.id,
            tip_amount_cents=None,
            note="Full settlement (mark-paid)",
            settle_if_covered=True,
        )
        order_audit_svc.record_order_change(
            session,
            tenant_id=current_user.tenant_id,
            order_id=order.id,
            actor_user_id=current_user.id,
            action=order_audit_svc.ACTION_MARK_PAID,
            summary=f"Marked paid ({method}, {remaining} cents)",
            payload={
                "payment_method": method,
                "amount_cents": remaining,
                "tip_percent_applied": tip_pct,
                "tip_amount_cents": tip_amt,
            },
        )
        session.commit()
    else:
        now = datetime.now(timezone.utc)
        order.paid_at = now
        order.paid_by_user_id = current_user.id
        order.payment_method = order_pay_svc.settlement_payment_method(
            order_pay_svc.list_active_payments(session, order.id)
        ) or method
        order.status = order_pay_svc.status_after_full_payment(session, order)
        session.add(order)
        order_audit_svc.record_order_change(
            session,
            tenant_id=current_user.tenant_id,
            order_id=order.id,
            actor_user_id=current_user.id,
            action=order_audit_svc.ACTION_MARK_PAID,
            summary=f"Marked paid ({method}, already covered)",
            payload={
                "payment_method": method,
                "amount_cents": 0,
                "tip_percent_applied": tip_pct,
                "tip_amount_cents": tip_amt,
            },
        )
        session.commit()
        session.refresh(order)
        recon = order_pay_svc.reconciliation_dict(session, order)

    # Club loyalty: earn once per paid order when membership linked (#327)
    try:
        session.refresh(order)
        if loyalty_svc.award_on_order_paid(session, order):
            session.commit()
    except Exception:
        logging.getLogger(__name__).exception(
            "loyalty award failed after mark-paid order_id=%s", order.id
        )

    # German TSE sale signature when tse_mode is test/live (#316)
    session.refresh(order)
    if order.status == models.OrderStatus.paid or order.paid_at:
        maybe_sign_sale_after_paid(session, order)
        session.refresh(order)

    # Publish update
    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(current_user.tenant_id, {
        "type": "order_paid",
        "order_id": order.id,
        "table_name": table.name if table else "Unknown",
        "payment_method": order.payment_method or method
    }, table_id=order.table_id)

    return {
        "status": "paid",
        "order_id": order.id,
        "payment_method": order.payment_method or method,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "tip_percent_applied": order.tip_percent_applied,
        "tip_amount_cents": order.tip_amount_cents,
        "amount_due_cents": recon.get("amount_due_cents"),
        "amount_paid_cents": recon.get("amount_paid_cents"),
        "amount_remaining_cents": recon.get("amount_remaining_cents"),
        "payments": recon.get("payments"),
    }


@app.get("/orders/{order_id}/payments")
def get_order_payments(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """List payment legs and reconciliation totals for split bill (#318)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    recon = order_pay_svc.reconciliation_dict(session, order)
    return {"order_id": order.id, "paid_at": order.paid_at.isoformat() if order.paid_at else None, **recon}


def _order_change_actor_names(
    session: Session, events: list[models.OrderChangeEvent]
) -> dict[int, str]:
    ids = {e.actor_user_id for e in events if e.actor_user_id}
    if not ids:
        return {}
    users = session.exec(select(models.User).where(models.User.id.in_(ids))).all()
    out: dict[int, str] = {}
    for u in users:
        if u.id is None:
            continue
        name = (u.full_name or "").strip() or (u.email or "").strip() or f"user:{u.id}"
        out[u.id] = name
    return out


@app.get("/orders/change-events")
def list_order_change_events(
    current_user: Annotated[
        models.User, Depends(require_role(models.UserRole.owner, models.UserRole.admin))
    ],
    session: Session = Depends(get_session),
    from_date: date | None = Query(None, description="Inclusive start date (tenant-local calendar day UTC)"),
    to_date: date | None = Query(None, description="Inclusive end date"),
    order_id: int | None = Query(None, description="Optional order filter"),
    limit: int = Query(200, ge=1, le=500),
) -> dict:
    """Owner/admin: tenant order change audit, optional date / order filter (#473)."""
    stmt = select(models.OrderChangeEvent).where(
        models.OrderChangeEvent.tenant_id == current_user.tenant_id
    )
    if order_id is not None:
        stmt = stmt.where(models.OrderChangeEvent.order_id == order_id)
    if from_date is not None:
        start = datetime.combine(from_date, time.min, tzinfo=timezone.utc)
        stmt = stmt.where(models.OrderChangeEvent.created_at >= start)
    if to_date is not None:
        end = datetime.combine(to_date, time.max, tzinfo=timezone.utc)
        stmt = stmt.where(models.OrderChangeEvent.created_at <= end)
    stmt = stmt.order_by(models.OrderChangeEvent.created_at.desc()).limit(limit)
    events = list(session.exec(stmt).all())
    names = _order_change_actor_names(session, events)
    return {
        "events": [
            order_audit_svc.event_to_dict(
                e, actor_name=names.get(e.actor_user_id) if e.actor_user_id else None
            )
            for e in events
        ],
        "count": len(events),
    }


@app.get("/orders/{order_id}/change-events")
def get_order_change_events(
    order_id: int,
    current_user: Annotated[
        models.User, Depends(require_role(models.UserRole.owner, models.UserRole.admin))
    ],
    session: Session = Depends(get_session),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    """Owner/admin: audit trail for one order (#473). Includes soft-deleted orders."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    events = list(
        session.exec(
            select(models.OrderChangeEvent)
            .where(
                models.OrderChangeEvent.tenant_id == current_user.tenant_id,
                models.OrderChangeEvent.order_id == order_id,
            )
            .order_by(models.OrderChangeEvent.created_at.desc())
            .limit(limit)
        ).all()
    )
    names = _order_change_actor_names(session, events)
    return {
        "order_id": order.id,
        "deleted_at": order.deleted_at.isoformat() if order.deleted_at else None,
        "events": [
            order_audit_svc.event_to_dict(
                e, actor_name=names.get(e.actor_user_id) if e.actor_user_id else None
            )
            for e in events
        ],
        "count": len(events),
    }


def _activity_actor_names(
    session: Session, events: list[models.TenantActivityEvent]
) -> dict[int, str]:
    ids = {e.actor_user_id for e in events if e.actor_user_id}
    if not ids:
        return {}
    users = session.exec(select(models.User).where(models.User.id.in_(ids))).all()
    out: dict[int, str] = {}
    for u in users:
        if u.id is None:
            continue
        name = (u.full_name or "").strip() or (u.email or "").strip() or f"user:{u.id}"
        out[u.id] = name
    return out


@app.get("/tenant/activity-events")
def list_tenant_activity_events(
    current_user: Annotated[
        models.User, Depends(require_role(models.UserRole.owner, models.UserRole.admin))
    ],
    session: Session = Depends(get_session),
    from_date: date | None = Query(None, description="Inclusive start date (UTC calendar day)"),
    to_date: date | None = Query(None, description="Inclusive end date"),
    category: str | None = Query(
        None, description="Optional group: login, staff, floor, cash"
    ),
    action: str | None = Query(None, description="Optional exact action filter"),
    limit: int = Query(200, ge=1, le=500),
) -> dict:
    """Owner/admin: security and floor activity (failed logins, roles, joins, cash settings)."""
    stmt = select(models.TenantActivityEvent).where(
        models.TenantActivityEvent.tenant_id == current_user.tenant_id
    )
    cat = (category or "").strip().lower()
    if cat and cat in tenant_activity_svc.CATEGORY_ACTIONS:
        stmt = stmt.where(
            models.TenantActivityEvent.action.in_(
                tenant_activity_svc.CATEGORY_ACTIONS[cat]
            )
        )
    if action:
        stmt = stmt.where(models.TenantActivityEvent.action == action.strip()[:64])
    if from_date is not None:
        start = datetime.combine(from_date, time.min, tzinfo=timezone.utc)
        stmt = stmt.where(models.TenantActivityEvent.created_at >= start)
    if to_date is not None:
        end = datetime.combine(to_date, time.max, tzinfo=timezone.utc)
        stmt = stmt.where(models.TenantActivityEvent.created_at <= end)
    stmt = stmt.order_by(models.TenantActivityEvent.created_at.desc()).limit(limit)
    events = list(session.exec(stmt).all())
    names = _activity_actor_names(session, events)
    return {
        "events": [
            tenant_activity_svc.event_to_dict(
                e, actor_name=names.get(e.actor_user_id) if e.actor_user_id else None
            )
            for e in events
        ],
        "count": len(events),
    }


class ClientErrorBody(_BaseModel):
    message: str = Field(default="", max_length=500)
    source: str | None = Field(default=None, max_length=64)
    path: str | None = Field(default=None, max_length=300)
    request_id: str | None = Field(default=None, max_length=128)
    stack: str | None = Field(default=None, max_length=2000)


@app.post("/client-errors")
@limiter.limit("30/minute")
def post_client_error(
    request: Request,
    body: ClientErrorBody,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
) -> dict:
    """Staff UI error report for devops logs (not shown in owner audit)."""
    rid = (body.request_id or getattr(request.state, "request_id", None) or "").strip()
    logging.getLogger("pos.client").warning(
        "client_error request_id=%s tenant_id=%s user_id=%s source=%s path=%s message=%s stack=%s",
        rid or "-",
        current_user.tenant_id if current_user.tenant_id is not None else "-",
        current_user.id if current_user.id is not None else "-",
        (body.source or "ui")[:64],
        (body.path or "")[:300],
        (body.message or "")[:500],
        (body.stack or "")[:2000],
    )
    return {"ok": True, "request_id": rid or None}


@app.post("/orders/{order_id}/payments")
def post_order_payment(
    order_id: int,
    body: models.OrderPaymentCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_MARK_PAID))],
    session: Session = Depends(get_session),
) -> dict:
    """Record a partial or settling payment leg (#318)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")

    payment, recon = order_pay_svc.record_payment(
        session,
        order=order,
        amount_cents=body.amount_cents,
        payment_method=body.payment_method,
        paid_by_user_id=current_user.id,
        payer_label=body.payer_label,
        tip_amount_cents=body.tip_amount_cents,
        note=body.note,
        order_item_ids=body.order_item_ids,
        guest_session_id=body.guest_session_id,
        settle_if_covered=True,
    )
    settled = bool(order.paid_at)
    order_audit_svc.record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=order.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_PAYMENT_ADD,
        summary=(
            f"Payment {payment.amount_cents} cents via {payment.payment_method}"
            + (" (settled)" if settled else "")
        ),
        payload={
            "payment_id": payment.id,
            "amount_cents": payment.amount_cents,
            "payment_method": payment.payment_method,
            "settled": settled,
        },
    )
    if settled:
        order_audit_svc.record_order_change(
            session,
            tenant_id=current_user.tenant_id,
            order_id=order.id,
            actor_user_id=current_user.id,
            action=order_audit_svc.ACTION_MARK_PAID,
            summary=f"Settled via payment leg ({payment.payment_method})",
            payload={"payment_id": payment.id, "payment_method": payment.payment_method},
        )
    session.commit()

    if order.paid_at:
        try:
            if loyalty_svc.award_on_order_paid(session, order):
                session.commit()
        except Exception:
            logging.getLogger(__name__).exception(
                "loyalty award failed after partial settlement order_id=%s", order.id
            )
        table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
        publish_order_update(
            current_user.tenant_id,
            {
                "type": "order_paid",
                "order_id": order.id,
                "table_name": table.name if table else "Unknown",
                "payment_method": order.payment_method,
            },
            table_id=order.table_id,
        )
    else:
        table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
        publish_order_update(
            current_user.tenant_id,
            {
                "type": "order_payment_recorded",
                "order_id": order.id,
                "table_name": table.name if table else "Unknown",
                "amount_cents": payment.amount_cents,
                "amount_remaining_cents": recon.get("amount_remaining_cents"),
            },
            table_id=order.table_id,
        )

    return {
        "status": "paid" if order.paid_at else "partial",
        "order_id": order.id,
        "payment": order_pay_svc.payment_to_dict(session, payment),
        **recon,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "payment_method": order.payment_method,
    }


@app.delete("/orders/{order_id}/payments/{payment_id}")
def delete_order_payment(
    order_id: int,
    payment_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_MARK_PAID))],
    session: Session = Depends(get_session),
) -> dict:
    """Void a payment leg while the order is not fully paid (#318)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    row = order_pay_svc.void_payment(session, order=order, payment_id=payment_id)
    order_audit_svc.record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=order.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_PAYMENT_VOID,
        summary=f"Voided payment {row.amount_cents} cents ({row.payment_method})",
        payload={
            "payment_id": row.id,
            "amount_cents": row.amount_cents,
            "payment_method": row.payment_method,
        },
    )
    session.commit()
    recon = order_pay_svc.reconciliation_dict(session, order)
    return {
        "status": "voided",
        "order_id": order.id,
        "payment": order_pay_svc.payment_to_dict(session, row),
        **recon,
    }


@app.put("/orders/{order_id}/finish")
def finish_order(
    order_id: int,
    payment_data: models.OrderMarkPaid,
    current_user: Annotated[
        models.User,
        Depends(require_permission(Permission.ORDER_UPDATE_STATUS, Permission.ORDER_MARK_PAID)),
    ],
    session: Session = Depends(get_session),
) -> dict:
    """Mark all active line items as delivered and the order as paid in one step (fast checkout)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status == models.OrderStatus.paid or order.paid_at:
        raise HTTPException(status_code=400, detail="Order is already paid.")
    if order.status == models.OrderStatus.cancelled:
        raise HTTPException(status_code=400, detail="Cannot finish a cancelled order.")

    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tip_pct, tip_amt = _resolve_tip_for_mark_paid(
        session, tenant, order_id, payment_data
    )

    items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    active_items = [item for item in items if not item.removed_by_customer]
    now = datetime.now(timezone.utc)
    for item in active_items:
        if item.status == models.OrderItemStatus.cancelled:
            continue
        if item.status != models.OrderItemStatus.delivered:
            item.status = models.OrderItemStatus.delivered
            item.status_updated_at = now
            item.delivered_by_user_id = current_user.id
            session.add(item)

    order.tip_percent_applied = tip_pct
    order.tip_amount_cents = tip_amt if tip_amt else None
    order.tip_attributed_user_id = _effective_waiter_for_tip(session, order)
    session.add(order)
    session.flush()

    method = (payment_data.payment_method or "cash").strip() or "cash"
    due = order_pay_svc.order_due_cents(session, order, include_tip=True)
    already = order_pay_svc.amount_paid_cents(session, order.id)
    remaining = max(0, due - already)
    if remaining > 0:
        _payment, recon = order_pay_svc.record_payment(
            session,
            order=order,
            amount_cents=remaining,
            payment_method=method,
            paid_by_user_id=current_user.id,
            note="Full settlement (finish)",
            settle_if_covered=True,
        )
    else:
        order.paid_at = now
        order.paid_by_user_id = current_user.id
        order.payment_method = order_pay_svc.settlement_payment_method(
            order_pay_svc.list_active_payments(session, order.id)
        ) or method
        order.status = order_pay_svc.status_after_full_payment(session, order)
        session.add(order)
        session.commit()
        session.refresh(order)
        recon = order_pay_svc.reconciliation_dict(session, order)

    try:
        session.refresh(order)
        if loyalty_svc.award_on_order_paid(session, order):
            session.commit()
    except Exception:
        logging.getLogger(__name__).exception(
            "loyalty award failed after finish order_id=%s", order.id
        )

    session.refresh(order)
    if order.status == models.OrderStatus.paid or order.paid_at:
        maybe_sign_sale_after_paid(session, order)
        session.refresh(order)

    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(
        current_user.tenant_id,
        {
            "type": "order_paid",
            "order_id": order.id,
            "table_name": table.name if table else "Unknown",
            "payment_method": order.payment_method or method,
        },
        table_id=order.table_id,
    )

    return {
        "status": "paid",
        "order_id": order.id,
        "payment_method": order.payment_method or method,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "tip_percent_applied": order.tip_percent_applied,
        "tip_amount_cents": order.tip_amount_cents,
        "amount_paid_cents": recon.get("amount_paid_cents"),
        "payments": recon.get("payments"),
    }


@app.get("/tenant/order-payment-policy")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_admin_per_minute', 30)}/minute",
    key_func=_rate_limit_key_user,
)
def get_order_payment_policy(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_MARK_PAID))],
    session: Session = Depends(get_session),
) -> dict:
    """Staff-readable cash-control flags for Orders UI (#471 / #472). No secrets."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    unmark_roles = normalize_unmark_paid_roles(
        getattr(tenant, "unmark_paid_roles", None),
        managers_only=bool(getattr(tenant, "unmark_paid_managers_only", True)),
    )
    managers_only = unmark_roles_are_managers_only(unmark_roles)
    delete_paid_owner_only = bool(getattr(tenant, "delete_paid_orders_owner_only", True))
    has_delete = has_permission(current_user, Permission.ORDER_DELETE)
    if not has_delete:
        can_delete_paid = False
    elif delete_paid_owner_only:
        can_delete_paid = current_user.role == models.UserRole.owner
    else:
        can_delete_paid = current_user.role in (models.UserRole.owner, models.UserRole.admin)
    out = {
        "unmark_paid_managers_only": managers_only,
        "unmark_paid_roles": sorted(unmark_roles),
        "unmark_paid_candidate_roles": list(UNMARK_PAID_CANDIDATE_ROLES),
        "can_unmark_paid": can_unmark_order_paid(
            current_user, managers_only=managers_only, allowed_roles=unmark_roles
        ),
        "delete_paid_orders_owner_only": delete_paid_owner_only,
        "can_delete_unpaid_orders": has_delete,
        "can_delete_paid_orders": can_delete_paid,
    }
    out.update(strict_must_pay_svc.settings_dict(tenant))
    out["can_strict_must_pay_override"] = bool(
        getattr(tenant, "strict_must_pay_allow_override", True)
    ) and current_user.role in (models.UserRole.owner, models.UserRole.admin)
    return out


@app.put("/orders/{order_id}/unmark-paid")
def unmark_order_paid(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_MARK_PAID))],
    session: Session = Depends(get_session)
) -> dict:
    """Unmark order as paid (clear paid mark only; order status is restored from item statuses)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id
        )
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status == models.OrderStatus.cancelled:
        raise HTTPException(status_code=400, detail="Cannot unmark a cancelled order.")
    if order.status != models.OrderStatus.paid and order.paid_at is None:
        raise HTTPException(status_code=400, detail="Order is not paid.")

    tenant = session.get(models.Tenant, current_user.tenant_id)
    unmark_roles = normalize_unmark_paid_roles(
        getattr(tenant, "unmark_paid_roles", None) if tenant else None,
        managers_only=bool(getattr(tenant, "unmark_paid_managers_only", True)) if tenant else True,
    )
    if not can_unmark_order_paid(
        current_user,
        managers_only=unmark_roles_are_managers_only(unmark_roles),
        allowed_roles=unmark_roles,
    ):
        raise HTTPException(
            status_code=403,
            detail="Your role may not unmark paid orders (cash control / Access rights).",
        )

    # TSE storno before clearing paid mark (#316)
    maybe_sign_storno_after_unmark(session, order)
    session.refresh(order)

    previous_method = order.payment_method
    previous_status = order.status.value if order.status else None
    # Clear the paid mark only
    order.paid_at = None
    order.paid_by_user_id = None
    order.payment_method = None
    order.tip_percent_applied = None
    order.tip_amount_cents = None
    order.tip_attributed_user_id = None
    order_pay_svc.clear_floor_surcharge_snapshot(order)
    # Restore workflow status from items (do not leave status as 'paid')
    items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    order.status = compute_order_status_from_items(list(items))
    order_pay_svc.void_all_payments(session, order_id)

    session.add(order)
    order_audit_svc.record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=order.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_UNMARK_PAID,
        summary=f"Unmarked paid → {order.status.value}",
        payload={
            "previous_status": previous_status,
            "previous_payment_method": previous_method,
            "new_status": order.status.value,
        },
    )
    session.commit()

    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(current_user.tenant_id, {
        "type": "status_update",
        "order_id": order.id,
        "table_name": table.name if table else "Unknown",
        "status": order.status.value
    }, table_id=order.table_id)

    return {"status": "unmarked", "order_id": order.id, "new_status": order.status.value}


@app.delete("/orders/{order_id}")
def delete_order(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_DELETE))],
    session: Session = Depends(get_session),
    body: models.StrictMustPayOverrideBody | None = Body(default=None),
) -> dict:
    """Soft-delete an order: remove from orders list and from book-keeping (reports). For test/cleanup."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.deleted_at is not None:
        raise HTTPException(status_code=400, detail="Order is already deleted")
    assert_order_fiscally_mutable(session, current_user.tenant_id, order.id)

    tenant = session.get(models.Tenant, current_user.tenant_id)
    delete_paid_owner_only = (
        bool(getattr(tenant, "delete_paid_orders_owner_only", True)) if tenant else True
    )
    if not can_soft_delete_order(
        current_user, order, delete_paid_owner_only=delete_paid_owner_only
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Only the owner may delete paid or completed orders (reports integrity)."
                if delete_paid_owner_only
                else "Only owner or admin may delete paid or completed orders."
            ),
        )

    strict_must_pay_svc.enforce_or_override(
        session=session,
        tenant=tenant,
        current_user=current_user,
        order=order,
        override_password=body.override_password if body else None,
        action="soft_delete",
    )

    previous_status = order.status.value if order.status else None
    previous_table_id = order.table_id
    affects_reports = order_affects_sales_reports(order)
    order.deleted_at = datetime.now(timezone.utc)
    order.deleted_by_user_id = current_user.id
    order.table_id = None
    # Unlink from table so it no longer appears as active order
    tables = session.exec(
        select(models.Table).where(
            models.Table.tenant_id == current_user.tenant_id,
            models.Table.active_order_id == order_id,
        )
    ).all()
    for table in tables:
        table.active_order_id = None
        session.add(table)
    session.add(order)
    order_audit_svc.record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=order.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_SOFT_DELETE,
        summary="Soft-deleted order",
        payload={
            "previous_status": previous_status,
            "previous_table_id": previous_table_id,
            "affects_reports": affects_reports,
        },
    )
    session.commit()
    logging.getLogger(__name__).info(
        "order soft-deleted order_id=%s tenant_id=%s by_user_id=%s affects_reports=%s",
        order.id,
        current_user.tenant_id,
        current_user.id,
        affects_reports,
    )
    return {"status": "deleted", "order_id": order.id}


@app.put("/orders/{order_id}/billing-customer")
def set_order_billing_customer(
    order_id: int,
    body: models.OrderBillingCustomerSet,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session)
) -> dict:
    """Set or clear the billing customer (Factura) for an order."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id
        )
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    assert_order_fiscally_mutable(session, current_user.tenant_id, order.id)
    customer_id = body.billing_customer_id
    if customer_id is not None:
        customer = session.get(models.BillingCustomer, customer_id)
        if not customer or not rg.billing_customer_accessible(session, current_user.tenant_id, customer):
            raise HTTPException(status_code=404, detail="Billing customer not found")
    order.billing_customer_id = customer_id
    session.add(order)
    session.commit()
    return {"order_id": order.id, "billing_customer_id": order.billing_customer_id}


@app.post("/orders/{order_id}/invoice-email")
async def send_order_invoice_email_endpoint(
    order_id: int,
    body: models.OrderInvoiceEmailBody,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Email invoice / Factura HTML to a guest mailbox (#549). Allows resend with already-sent hint."""
    from . import invoice_email as invoice_email_svc

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not email_svc.smtp_credentials_configured(tenant):
        raise HTTPException(
            status_code=400,
            detail="SMTP is not configured. Set credentials under Settings → Email, or configure server SMTP.",
        )

    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")

    try:
        to_email = normalize_email_address(body.to_email)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid email address")

    billing_customer: models.BillingCustomer | None = None
    customer_id = body.billing_customer_id
    if customer_id is not None:
        customer = session.get(models.BillingCustomer, customer_id)
        if not customer or not rg.billing_customer_accessible(session, current_user.tenant_id, customer):
            raise HTTPException(status_code=404, detail="Billing customer not found")
        billing_customer = customer
        if order.billing_customer_id != customer_id:
            assert_order_fiscally_mutable(session, current_user.tenant_id, order.id)
            order.billing_customer_id = customer_id
            session.add(order)
    elif order.billing_customer_id:
        bc = session.get(models.BillingCustomer, order.billing_customer_id)
        if bc and rg.billing_customer_accessible(session, current_user.tenant_id, bc):
            billing_customer = bc

    # Keep guest-facing stored email in sync when staff types a recipient.
    if (order.invoice_email or "").strip().lower() != to_email.lower():
        order.invoice_email = to_email
        session.add(order)

    fiscal_mode = (getattr(tenant, "fiscal_mode", None) or "off").strip().lower()
    if fiscal_mode in ("test", "live"):
        try:
            issue_or_get_fiscal_invoice(session, tenant, order)
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("Fiscal issue before invoice email failed for order %s: %s", order_id, exc)
            raise HTTPException(
                status_code=400,
                detail="Could not issue fiscal invoice before email. Fix fiscal settings or print Factura first.",
            ) from exc

    previous_sent_at = getattr(order, "invoice_email_sent_at", None)
    already_sent = previous_sent_at is not None
    previous_iso = previous_sent_at.isoformat() if previous_sent_at else None

    subject, html_content, text_content = invoice_email_svc.build_order_invoice_email_payload(
        session,
        tenant,
        order,
        billing_customer=billing_customer,
        include_fiscal=True,
    )

    # Snapshot SMTP while Tenant is still attached. commit() + expire_on_commit
    # then expunge would leave smtp_* expired and DetachedInstanceError on send (#549).
    smtp_cfg = email_svc.snapshot_smtp_config(tenant)
    order_pk = int(order.id) if order.id is not None else order_id
    tenant_id = int(current_user.tenant_id) if current_user.tenant_id is not None else 0

    session.commit()

    ok = await invoice_email_svc.send_order_invoice_email(
        to_email=to_email,
        tenant=None,
        subject=subject,
        html_content=html_content,
        text_content=text_content,
        smtp_cfg=smtp_cfg,
    )
    if not ok:
        raise HTTPException(
            status_code=502,
            detail="Failed to send invoice email. Check SMTP host, port, TLS, and credentials.",
        )

    # Stamp on the same request session (works with PgClientTestCase savepoints).
    stamped = session.get(models.Order, order_pk)
    if stamped is not None and stamped.tenant_id == tenant_id:
        sent_at = invoice_email_svc.mark_invoice_email_sent(stamped)
        session.add(stamped)
        session.commit()
        sent_iso = sent_at.isoformat()
    else:
        sent_iso = datetime.now(timezone.utc).isoformat()

    logger.info(
        "Invoice email sent order_id=%s tenant_id=%s already_sent=%s",
        order_pk,
        tenant_id,
        already_sent,
    )
    return {
        "ok": True,
        "order_id": order_pk,
        "to_email": to_email,
        "already_sent": already_sent,
        "previous_sent_at": previous_iso,
        "sent_at": sent_iso,
    }


@app.get("/orders/{order_id}/fiscal-invoice")
def get_order_fiscal_invoice(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Return persisted fiscal invoice metadata for an order (tenant-scoped)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    fi = get_fiscal_alta(session, current_user.tenant_id, order.id)
    if not fi:
        raise HTTPException(status_code=404, detail="Fiscal invoice not found")
    return fiscal_invoice_public_dict(fi)


@app.post("/orders/{order_id}/fiscal-invoice/issue")
def issue_order_fiscal_invoice(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Issue or return existing fiscal invoice for an order (idempotent per order)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    fi = issue_or_get_fiscal_invoice(session, tenant, order)
    session.commit()
    session.refresh(fi)
    return fiscal_invoice_public_dict(fi)


@app.post("/orders/{order_id}/payments/{payment_id}/fiscal-invoice/issue")
def issue_payment_fiscal_invoice(
    order_id: int,
    payment_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Issue or return a per-payer fiscal alta for one payment leg (#443 F)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    payment = session.get(models.OrderPayment, payment_id)
    if (
        not payment
        or payment.order_id != order.id
        or payment.tenant_id != current_user.tenant_id
    ):
        raise HTTPException(status_code=404, detail="Payment not found")
    fi = issue_or_get_fiscal_invoice_for_payment(session, tenant, order, payment)
    session.commit()
    session.refresh(fi)
    return fiscal_invoice_public_dict(fi)


@app.get("/orders/{order_id}/payments/{payment_id}/fiscal-invoice")
def get_payment_fiscal_invoice(
    order_id: int,
    payment_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Read per-payer fiscal alta if present (#443 F)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    payment = session.get(models.OrderPayment, payment_id)
    if (
        not payment
        or payment.order_id != order.id
        or payment.tenant_id != current_user.tenant_id
    ):
        raise HTTPException(status_code=404, detail="Payment not found")
    fi = get_fiscal_alta_for_payment(session, current_user.tenant_id, payment_id)
    if not fi:
        raise HTTPException(status_code=404, detail="Fiscal invoice not found")
    return fiscal_invoice_public_dict(fi)


@app.post("/orders/{order_id}/fiscal-invoice/cancel")
def cancel_order_fiscal_invoice(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Issue anulación (credit-note cancel) for the order's fiscal alta; idempotent once cancelled."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    fi = cancel_fiscal_invoice(session, tenant, order)
    session.commit()
    session.refresh(fi)
    return fiscal_invoice_public_dict(fi)


@app.get("/orders/{order_id}/tse-transaction")
def get_order_tse_transaction(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Return latest TSE transaction for an order (tenant-scoped). Prefer sale when present."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    row = get_sale_tse(session, current_user.tenant_id, order.id) or get_latest_tse(
        session, current_user.tenant_id, order.id
    )
    if not row:
        raise HTTPException(status_code=404, detail="TSE transaction not found")
    return tse_transaction_public_dict(row)


@app.post("/orders/{order_id}/tse-transaction/sign")
def sign_order_tse_transaction(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Issue or return existing TSE sale for a paid order (idempotent). Requires tse_mode test/live."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    mode = (getattr(tenant, "tse_mode", None) or "off").strip().lower()
    if mode == "off":
        raise HTTPException(status_code=400, detail="tse_mode is off")
    row = issue_or_get_tse_sale(session, tenant, order)
    if not row:
        raise HTTPException(status_code=400, detail="TSE sale was not created")
    session.commit()
    session.refresh(row)
    return tse_transaction_public_dict(row)


@app.get("/tenant/tse/dsfinvk-export")
def export_tse_dsfinvk(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
    from_date: date = Query(..., alias="from", description="Inclusive start date (UTC)"),
    to_date: date = Query(..., alias="to", description="Inclusive end date (UTC)"),
) -> dict:
    """DSFinV-K-oriented stub export for a date range (not a certified ZIP package)."""
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == current_user.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return dsfinvk_export_stub(session, tenant, from_date, to_date)


@app.put("/orders/{order_id}/staff-urgent")
def set_order_staff_urgent(
    order_id: int,
    body: models.OrderStaffUrgentUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_UPDATE_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Mark or clear kitchen urgency (guest waiting for food)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status in (models.OrderStatus.cancelled,):
        raise HTTPException(status_code=400, detail="Cannot change urgency on cancelled orders")

    order.staff_urgent = bool(body.urgent)
    session.add(order)
    session.commit()

    table = session.exec(
        select(models.Table).where(models.Table.id == order.table_id)
    ).first()
    publish_order_update(
        current_user.tenant_id,
        {
            "type": "order_urgent_updated",
            "order_id": order.id,
            "staff_urgent": order.staff_urgent,
            "table_name": table.name if table else None,
        },
        table_id=order.table_id,
    )
    return {"order_id": order.id, "staff_urgent": order.staff_urgent}


@app.post("/orders/{order_id}/pickup-notice")
def send_order_pickup_notice(
    order_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_ITEM_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Kitchen/bar: re-ping floor that ready food is waiting for pickup (#497).

    Distinct from Mark urgent (card sort) and guest call-waiter. Uses the same
    dish-ready sound/vibrate path and broadcast targeting rules.
    """
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status in (
        models.OrderStatus.cancelled,
        models.OrderStatus.completed,
        models.OrderStatus.out_for_delivery,
    ):
        raise HTTPException(status_code=400, detail="Cannot notify pickup on this order")

    active_items = [
        i
        for i in session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == order.id)
        ).all()
        if not getattr(i, "removed_by_customer", False)
    ]
    ready_items = [i for i in active_items if i.status == models.OrderItemStatus.ready]
    if not ready_items:
        raise HTTPException(
            status_code=400,
            detail="No ready items waiting for pickup",
        )

    remaining = dish_ready_alert_svc.pickup_notice_cooldown_remaining(
        current_user.tenant_id, order.id
    )
    if remaining > 0:
        raise HTTPException(
            status_code=429,
            detail=f"Pickup notice cooldown ({int(remaining)}s remaining)",
        )

    table = (
        session.get(models.Table, order.table_id) if order.table_id is not None else None
    )
    tenant_row = session.get(models.Tenant, current_user.tenant_id)
    ready_ids = [i.id for i in ready_items if i.id is not None]
    payload = dish_ready_alert_svc.build_pickup_notice_payload(
        session=session,
        tenant=tenant_row,
        order=order,
        table=table,
        actor_user_id=current_user.id,
        item_ids=ready_ids,
    )
    dish_ready_alert_svc.mark_pickup_notice_sent(current_user.tenant_id, order.id)
    # Staff tenant channel only (do not fan out to guest table channel)
    publish_order_update(current_user.tenant_id, payload, table_id=None)
    return {
        "order_id": order.id,
        "notified": True,
        "cooldown_sec": dish_ready_alert_svc.PICKUP_NOTICE_COOLDOWN_SEC,
        "assigned_waiter_id": payload.get("assigned_waiter_id"),
        "broadcast": bool(payload.get("broadcast")),
    }


# ---------- Restaurant groups (multi-location) ----------


def _billing_customer_dict(c: models.BillingCustomer, current_tenant_id: int) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "company_name": c.company_name,
        "tax_id": c.tax_id,
        "address": c.address,
        "email": c.email,
        "phone": c.phone,
        "birth_date": c.birth_date.isoformat() if c.birth_date else None,
        "created_at": c.created_at.isoformat(),
        "tenant_id": c.tenant_id,
        "is_shared": c.tenant_id != current_tenant_id,
    }


@app.get("/restaurant-group")
def get_restaurant_group(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_READ))],
    session: Session = Depends(get_session),
) -> dict | None:
    """Return the restaurant group for the current tenant, or null if none."""
    rg.require_owner_or_admin(current_user)
    return rg.group_detail(session, current_user.tenant_id)


@app.post("/restaurant-group")
def create_restaurant_group(
    body: models.RestaurantGroupCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    rg.require_owner_or_admin(current_user)
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Group name is required")
    group = rg.create_group(
        session,
        tenant_id=current_user.tenant_id,
        name=name,
        share_products=body.share_products,
        share_customers=body.share_customers,
    )
    _ = group
    detail = rg.group_detail(session, current_user.tenant_id)
    assert detail is not None
    return detail


@app.put("/restaurant-group")
def update_restaurant_group(
    body: models.RestaurantGroupUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    rg.require_owner_or_admin(current_user)
    group = rg.get_group_for_tenant(session, current_user.tenant_id)
    if not group:
        raise HTTPException(status_code=404, detail="Restaurant group not found")
    if body.name is not None:
        name = body.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Group name is required")
        group.name = name
    if body.share_products is not None:
        group.share_products = body.share_products
    if body.share_customers is not None:
        group.share_customers = body.share_customers
    session.add(group)
    session.commit()
    session.refresh(group)
    detail = rg.group_detail(session, current_user.tenant_id)
    assert detail is not None
    return detail


@app.post("/restaurant-group/join")
def join_restaurant_group(
    body: models.RestaurantGroupJoin,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    rg.require_owner_or_admin(current_user)
    rg.join_group(session, tenant_id=current_user.tenant_id, join_code=body.join_code)
    detail = rg.group_detail(session, current_user.tenant_id)
    assert detail is not None
    return detail


@app.post("/restaurant-group/leave")
def leave_restaurant_group(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    rg.require_owner_or_admin(current_user)
    rg.leave_group(session, current_user.tenant_id)
    return {"status": "left"}


@app.put("/restaurant-group/hub")
def set_restaurant_group_hub(
    body: models.RestaurantGroupHubUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SETTINGS_UPDATE))],
    session: Session = Depends(get_session),
) -> dict:
    """Designate (or clear) the central kitchen hub for the restaurant group (#323)."""
    rg.require_owner_or_admin(current_user)
    hub_ff.set_hub_tenant(
        session, tenant_id=current_user.tenant_id, hub_tenant_id=body.hub_tenant_id
    )
    detail = rg.group_detail(session, current_user.tenant_id)
    assert detail is not None
    return detail


@app.get("/hub-fulfillments")
def list_hub_fulfillments(
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """Branch: own fulfillments. Hub: all fulfillments targeting this kitchen."""
    rows = hub_ff.list_fulfillments(session, tenant_id=current_user.tenant_id)
    out: list[dict] = []
    for row in rows:
        d = hub_ff.fulfillment_to_dict(row)
        order = session.get(models.Order, row.order_id)
        if order:
            d["order_status"] = (
                order.status.value if hasattr(order.status, "value") else str(order.status)
            )
            d["order_customer_name"] = order.customer_name
            d["branch_tenant_id"] = row.branch_tenant_id
        out.append(d)
    return out


@app.post("/orders/{order_id}/hub-fulfillment")
def create_order_hub_fulfillment(
    order_id: int,
    body: models.HubFulfillmentCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_UPDATE_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Branch requests hub kitchen prep for an order (creates transfer-style record)."""
    order = session.get(models.Order, order_id)
    if not order or order.tenant_id != current_user.tenant_id or order.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Order not found")
    row = hub_ff.create_fulfillment(
        session, order=order, user=current_user, notes=body.notes
    )
    return hub_ff.fulfillment_to_dict(row)


@app.patch("/hub-fulfillments/{fulfillment_id}")
def update_hub_fulfillment(
    fulfillment_id: int,
    body: models.HubFulfillmentStatusUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_UPDATE_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Hub advances prep status (incl. prepared_at_hq); branch or hub may cancel."""
    row = hub_ff.update_fulfillment_status(
        session,
        fulfillment_id=fulfillment_id,
        user=current_user,
        new_status=body.status,
        notes=body.notes,
    )
    return hub_ff.fulfillment_to_dict(row)


# ---------- Billing customers (Factura) ----------


@app.get("/billing-customers")
def list_billing_customers(
    current_user: Annotated[models.User, Depends(require_permission(Permission.BILLING_CUSTOMER_READ))],
    search: str | None = Query(None, description="Search by name, company_name, tax_id, email"),
    session: Session = Depends(get_session)
) -> list[dict]:
    from sqlalchemy import or_
    tenant_ids = rg.accessible_billing_customer_tenant_ids(session, current_user.tenant_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = select(models.BillingCustomer).where(
            models.BillingCustomer.tenant_id.in_(tenant_ids)
        ).where(
            or_(
                models.BillingCustomer.name.ilike(term),
                models.BillingCustomer.company_name.ilike(term),
                models.BillingCustomer.tax_id.ilike(term),
                models.BillingCustomer.email.ilike(term),
            )
        ).order_by(models.BillingCustomer.name.asc())
    else:
        q = select(models.BillingCustomer).where(
            models.BillingCustomer.tenant_id.in_(tenant_ids)
        ).order_by(models.BillingCustomer.name.asc())
    customers = session.exec(q).all()
    return [_billing_customer_dict(c, current_user.tenant_id) for c in customers]


@app.post("/billing-customers")
def create_billing_customer(
    body: models.BillingCustomerCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.BILLING_CUSTOMER_WRITE))],
    session: Session = Depends(get_session)
) -> dict:
    customer = models.BillingCustomer(
        tenant_id=current_user.tenant_id,
        name=body.name,
        company_name=body.company_name,
        tax_id=body.tax_id,
        address=body.address,
        email=body.email,
        phone=body.phone,
        birth_date=body.birth_date,
    )
    session.add(customer)
    session.commit()
    session.refresh(customer)
    return _billing_customer_dict(customer, current_user.tenant_id)


@app.get("/billing-customers/{customer_id}")
def get_billing_customer(
    customer_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.BILLING_CUSTOMER_READ))],
    session: Session = Depends(get_session)
) -> dict:
    customer = session.get(models.BillingCustomer, customer_id)
    if not customer or not rg.billing_customer_accessible(session, current_user.tenant_id, customer):
        raise HTTPException(status_code=404, detail="Billing customer not found")
    return _billing_customer_dict(customer, current_user.tenant_id)


@app.put("/billing-customers/{customer_id}")
def update_billing_customer(
    customer_id: int,
    body: models.BillingCustomerUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.BILLING_CUSTOMER_WRITE))],
    session: Session = Depends(get_session)
) -> dict:
    customer = session.exec(
        select(models.BillingCustomer).where(
            models.BillingCustomer.id == customer_id,
            models.BillingCustomer.tenant_id == current_user.tenant_id
        )
    ).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Billing customer not found")
    if body.name is not None:
        customer.name = body.name
    if body.company_name is not None:
        customer.company_name = body.company_name
    if body.tax_id is not None:
        customer.tax_id = body.tax_id
    if body.address is not None:
        customer.address = body.address
    if body.email is not None:
        customer.email = body.email
    if body.phone is not None:
        customer.phone = body.phone
    _bc_upd = body.model_dump(exclude_unset=True)
    if "birth_date" in _bc_upd:
        customer.birth_date = _bc_upd["birth_date"]
    customer.updated_at = datetime.now(timezone.utc)
    session.add(customer)
    session.commit()
    session.refresh(customer)
    return _billing_customer_dict(customer, current_user.tenant_id)


@app.delete("/billing-customers/{customer_id}")
def delete_billing_customer(
    customer_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.BILLING_CUSTOMER_WRITE))],
    session: Session = Depends(get_session)
) -> None:
    customer = session.exec(
        select(models.BillingCustomer).where(
            models.BillingCustomer.id == customer_id,
            models.BillingCustomer.tenant_id == current_user.tenant_id
        )
    ).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Billing customer not found")
    session.delete(customer)
    session.commit()
    return None


@app.put("/orders/{order_id}/items/{item_id}/status")
def update_order_item_status(
    order_id: int,
    item_id: int,
    status_update: models.OrderItemStatusUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_ITEM_STATUS))],
    session: Session = Depends(get_session)
) -> dict:
    """Update individual order item status (restaurant staff)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id
        )
    ).first()
    
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")

    if bool(getattr(item, "held", False)):
        raise HTTPException(
            status_code=400,
            detail="Item is held; fire it before changing status",
        )
    
    # Update item status
    old_status = item.status
    item.status = status_update.status
    item.status_updated_at = datetime.now(timezone.utc)
    
    # Track who prepared/delivered
    if status_update.status == models.OrderItemStatus.ready:
        item.prepared_by_user_id = status_update.user_id or current_user.id
    elif status_update.status == models.OrderItemStatus.delivered:
        item.delivered_by_user_id = status_update.user_id or current_user.id
    
    session.add(item)
    
    # Recompute order status from items
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    
    session.add(order)
    session.commit()
    
    # Publish update
    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(current_user.tenant_id, {
        "type": "item_status_update",
        "order_id": order.id,
        "item_id": item.id,
        "old_status": old_status.value if hasattr(old_status, 'value') else str(old_status),
        "new_status": item.status.value,
        "status": order.status.value if hasattr(order.status, 'value') else str(order.status),  # Include computed order status
        "table_name": table.name if table else "Unknown"
    }, table_id=order.table_id)

    # Dedicated dish-ready event for floor staff (#496)
    became_ready = (
        status_update.status == models.OrderItemStatus.ready
        and old_status != models.OrderItemStatus.ready
    )
    if became_ready and item.id is not None:
        tenant_row = session.get(models.Tenant, current_user.tenant_id)
        ready_payload = dish_ready_alert_svc.build_dish_ready_payload(
            session=session,
            tenant=tenant_row,
            order=order,
            table=table,
            actor_user_id=current_user.id,
            item_ids=[item.id],
        )
        if ready_payload:
            publish_order_update(
                current_user.tenant_id, ready_payload, table_id=order.table_id
            )
    
    return {
        "status": "updated",
        "order_id": order.id,
        "item_id": item.id,
        "item_status": item.status.value,
        "order_status": order.status.value
    }


@app.put("/orders/{order_id}/items/batch-status")
def update_order_items_batch_status(
    order_id: int,
    body: models.OrderItemBatchStatusUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_ITEM_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Update multiple order item statuses in one request (#586)."""
    if not body.items:
        raise HTTPException(status_code=400, detail="items list is required")
    if len(body.items) > 100:
        raise HTTPException(status_code=400, detail="At most 100 items per batch")

    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    now = datetime.now(timezone.utc)
    actor_id = body.user_id or current_user.id
    updates: list[dict] = []
    became_ready_ids: list[int] = []
    seen: set[int] = set()

    for entry in body.items:
        if entry.item_id in seen:
            raise HTTPException(
                status_code=400,
                detail=f"Duplicate item_id {entry.item_id} in batch",
            )
        seen.add(entry.item_id)
        item = session.exec(
            select(models.OrderItem).where(
                models.OrderItem.id == entry.item_id,
                models.OrderItem.order_id == order_id,
            )
        ).first()
        if not item:
            raise HTTPException(
                status_code=404,
                detail=f"Order item {entry.item_id} not found",
            )
        if item.removed_by_customer or item.removed_by_user_id is not None:
            raise HTTPException(
                status_code=400,
                detail=f"Item {entry.item_id} is removed and cannot change status",
            )
        if bool(getattr(item, "held", False)):
            raise HTTPException(
                status_code=400,
                detail=f"Item {entry.item_id} is held; fire it before changing status",
            )
        old_status = item.status
        if old_status == entry.status:
            continue
        item.status = entry.status
        item.status_updated_at = now
        if entry.status == models.OrderItemStatus.ready:
            item.prepared_by_user_id = actor_id
            if old_status != models.OrderItemStatus.ready and item.id is not None:
                became_ready_ids.append(item.id)
        elif entry.status == models.OrderItemStatus.delivered:
            item.delivered_by_user_id = actor_id
        session.add(item)
        updates.append(
            {
                "item_id": item.id,
                "old_status": old_status.value if hasattr(old_status, "value") else str(old_status),
                "new_status": item.status.value,
            }
        )

    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order_id)
    ).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    session.add(order)
    session.commit()

    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(
        current_user.tenant_id,
        {
            "type": "item_batch_status_update",
            "order_id": order.id,
            "updates": updates,
            "status": order.status.value if hasattr(order.status, "value") else str(order.status),
            "table_name": table.name if table else "Unknown",
        },
        table_id=order.table_id,
    )
    if became_ready_ids:
        tenant_row = session.get(models.Tenant, current_user.tenant_id)
        ready_payload = dish_ready_alert_svc.build_dish_ready_payload(
            session=session,
            tenant=tenant_row,
            order=order,
            table=table,
            actor_user_id=current_user.id,
            item_ids=became_ready_ids,
        )
        if ready_payload:
            publish_order_update(
                current_user.tenant_id, ready_payload, table_id=order.table_id
            )

    return {
        "status": "updated",
        "order_id": order.id,
        "updated": updates,
        "order_status": order.status.value
        if hasattr(order.status, "value")
        else str(order.status),
    }


@app.put("/orders/{order_id}/items/mark-delivered")
def mark_order_items_delivered(
    order_id: int,
    body: models.OrderItemMarkDelivered,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_ITEM_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Mark specific order lines as delivered in one request (#586)."""
    if not body.item_ids:
        raise HTTPException(status_code=400, detail="item_ids list is required")
    # Preserve order, drop duplicates
    unique_ids: list[int] = []
    seen_ids: set[int] = set()
    for iid in body.item_ids:
        if iid in seen_ids:
            continue
        seen_ids.add(iid)
        unique_ids.append(iid)
    if len(unique_ids) > 100:
        raise HTTPException(status_code=400, detail="At most 100 items per request")

    batch = models.OrderItemBatchStatusUpdate(
        items=[
            models.OrderItemBatchStatusEntry(
                item_id=iid, status=models.OrderItemStatus.delivered
            )
            for iid in unique_ids
        ],
        user_id=body.user_id,
    )
    result = update_order_items_batch_status(order_id, batch, current_user, session)
    return {
        "status": "delivered",
        "order_id": result["order_id"],
        "updated": result["updated"],
        "order_status": result["order_status"],
    }


@app.put("/orders/{order_id}/items/{item_id}/hold")
def hold_order_item(
    order_id: int,
    item_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_ITEM_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Stage a pending/preparing line on KDS until fire (#511)."""
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant_course_pacing_enabled(tenant):
        raise HTTPException(status_code=400, detail="Course pacing is not enabled for this tenant")

    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id,
        )
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    if item.removed_by_customer or item.removed_by_user_id is not None:
        raise HTTPException(status_code=400, detail="Cannot hold a removed item")
    if item.status in (models.OrderItemStatus.ready, models.OrderItemStatus.delivered, models.OrderItemStatus.cancelled):
        raise HTTPException(status_code=400, detail="Only pending or preparing items can be held")

    item.held = True
    item.status_updated_at = datetime.now(timezone.utc)
    session.add(item)
    session.commit()

    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(
        current_user.tenant_id,
        {
            "type": "item_hold",
            "order_id": order.id,
            "item_id": item.id,
            "held": True,
            "course": normalize_course(getattr(item, "course", None)),
            "table_name": table.name if table else "Unknown",
        },
        table_id=order.table_id,
    )
    return {
        "status": "held",
        "order_id": order.id,
        "item_id": item.id,
        "held": True,
        "course": normalize_course(getattr(item, "course", None)),
        "item_status": item.status.value if hasattr(item.status, "value") else str(item.status),
    }


@app.put("/orders/{order_id}/items/{item_id}/fire")
def fire_order_item(
    order_id: int,
    item_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_ITEM_STATUS))],
    session: Session = Depends(get_session),
) -> dict:
    """Release a held line into active KDS prep (#511)."""
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant_course_pacing_enabled(tenant):
        raise HTTPException(status_code=400, detail="Course pacing is not enabled for this tenant")

    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id,
        )
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    if not bool(getattr(item, "held", False)):
        raise HTTPException(status_code=400, detail="Item is not held")

    item.held = False
    item.status_updated_at = datetime.now(timezone.utc)
    session.add(item)
    session.commit()

    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(
        current_user.tenant_id,
        {
            "type": "item_fire",
            "order_id": order.id,
            "item_id": item.id,
            "held": False,
            "course": normalize_course(getattr(item, "course", None)),
            "table_name": table.name if table else "Unknown",
        },
        table_id=order.table_id,
    )
    return {
        "status": "fired",
        "order_id": order.id,
        "item_id": item.id,
        "held": False,
        "course": normalize_course(getattr(item, "course", None)),
        "item_status": item.status.value if hasattr(item.status, "value") else str(item.status),
    }


@app.put("/orders/{order_id}/items/{item_id}/reset-status")
def reset_item_status(
    order_id: int,
    item_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_ITEM_STATUS))],
    session: Session = Depends(get_session)
) -> dict:
    """Reset item status from preparing to pending (restaurant staff only)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id
        )
    ).first()
    
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    
    # Validation: Can only reset from preparing to pending
    if item.status != models.OrderItemStatus.preparing:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reset status from {item.status.value}. Only 'preparing' items can be reset to 'pending'."
        )
    
    # Reset status
    old_status = item.status
    item.status = models.OrderItemStatus.pending
    item.status_updated_at = datetime.now(timezone.utc)
    item.prepared_by_user_id = None  # Clear prepared_by since we're resetting
    
    session.add(item)
    
    # Recompute order status
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    
    session.add(order)
    session.commit()
    
    # Publish update
    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(current_user.tenant_id, {
        "type": "item_status_update",
        "order_id": order.id,
        "item_id": item.id,
        "old_status": old_status.value,
        "new_status": item.status.value,
        "status": order.status.value,
        "table_name": table.name if table else "Unknown"
    }, table_id=order.table_id)
    
    return {
        "status": "reset",
        "order_id": order.id,
        "item_id": item.id,
        "old_status": old_status.value,
        "new_status": item.status.value,
        "order_status": order.status.value
    }


@app.put("/orders/{order_id}/items/{item_id}/cancel")
def cancel_order_item_staff(
    order_id: int,
    item_id: int,
    cancel_data: models.OrderItemCancel,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_CANCEL))],
    session: Session = Depends(get_session)
) -> dict:
    """Cancel order item (restaurant staff) - requires reason if item is ready."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    assert_order_fiscally_mutable(session, current_user.tenant_id, order.id)

    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id
        )
    ).first()
    
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    
    # Validation: Cannot cancel delivered items
    if item.status == models.OrderItemStatus.delivered:
        raise HTTPException(status_code=400, detail="Cannot cancel delivered items")
    
    # Validation: If item is ready, reason is required (for tax authorities)
    if item.status == models.OrderItemStatus.ready and not cancel_data.reason:
        raise HTTPException(
            status_code=400,
            detail="Reason is required when cancelling ready items (required for tax reporting)"
        )
    
    previous_item_status = item.status.value if item.status else None
    # Cancel item (soft delete)
    item.removed_by_customer = False  # Removed by staff, not customer
    item.removed_by_user_id = current_user.id
    item.removed_at = datetime.now(timezone.utc)
    item.removed_reason = cancel_data.reason
    item.cancelled_reason = cancel_data.reason  # Store for tax reporting
    item.status = models.OrderItemStatus.cancelled
    
    session.add(item)
    
    # Recompute order status and total
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    
    session.add(order)
    order_audit_svc.record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=order.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_ITEM_CANCEL,
        summary=f"Cancelled item #{item.id}",
        payload={
            "item_id": item.id,
            "product_id": item.product_id,
            "previous_status": previous_item_status,
            "reason": (cancel_data.reason or "")[:200] or None,
        },
    )
    session.commit()
    
    # Calculate new total
    active_items = [i for i in all_items if not i.removed_by_customer and i.removed_by_user_id is None]
    new_total = sum(i.price_cents * i.quantity for i in active_items)
    
    # Publish update
    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(current_user.tenant_id, {
        "type": "item_cancelled",
        "order_id": order.id,
        "item_id": item.id,
        "cancelled_by": "staff",
        "table_name": table.name if table else "Unknown",
        "new_total_cents": new_total
    }, table_id=order.table_id)
    
    return {
        "status": "item_cancelled",
        "order_id": order.id,
        "item_id": item.id,
        "new_total_cents": new_total
    }


@app.put("/orders/{order_id}/items/{item_id}")
def update_order_item_staff(
    order_id: int,
    item_id: int,
    item_update: models.OrderItemStaffUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_REMOVE_ITEM))],
    session: Session = Depends(get_session)
) -> dict:
    """Update order item (restaurant staff) - can modify any item except delivered."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    assert_order_fiscally_mutable(session, current_user.tenant_id, order.id)
    
    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id
        )
    ).first()
    
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    
    # Validation: Cannot modify delivered items
    if item.status == models.OrderItemStatus.delivered:
        raise HTTPException(status_code=400, detail="Cannot modify delivered items")

    previous_qty = item.quantity
    previous_status = item.status.value if item.status else None
    post_kitchen = item.status in (
        models.OrderItemStatus.preparing,
        models.OrderItemStatus.ready,
    )
    removed_via_qty = False
    
    # Update item
    if item_update.quantity is not None:
        if item_update.quantity <= 0:
            # Remove item (soft delete)
            item.removed_by_customer = False
            item.removed_by_user_id = current_user.id
            item.removed_at = datetime.now(timezone.utc)
            item.status = models.OrderItemStatus.cancelled
            removed_via_qty = True
        else:
            item.quantity = item_update.quantity
            item.modified_by_user_id = current_user.id
            item.modified_at = datetime.now(timezone.utc)
    
    if item_update.notes is not None:
        item.notes = normalize_order_note(item_update.notes)
        item.modified_by_user_id = current_user.id
        item.modified_at = datetime.now(timezone.utc)

    if item_update.line_modifiers is not None:
        norm_lm, lm_summary = validate_and_normalize_line_modifiers(item_update.line_modifiers)
        item.line_modifiers = norm_lm
        item.line_modifiers_summary = lm_summary
        item.modified_by_user_id = current_user.id
        item.modified_at = datetime.now(timezone.utc)

    session.add(item)
    
    # Recompute order status and total
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    
    session.add(order)
    if removed_via_qty:
        order_audit_svc.record_order_change(
            session,
            tenant_id=current_user.tenant_id,
            order_id=order.id,
            actor_user_id=current_user.id,
            action=order_audit_svc.ACTION_ITEM_REMOVE,
            summary=f"Removed item #{item.id} (qty 0)",
            payload={
                "item_id": item.id,
                "product_id": item.product_id,
                "previous_quantity": previous_qty,
                "previous_status": previous_status,
            },
        )
    elif post_kitchen and (
        item_update.quantity is not None
        or item_update.notes is not None
        or item_update.line_modifiers is not None
    ):
        order_audit_svc.record_order_change(
            session,
            tenant_id=current_user.tenant_id,
            order_id=order.id,
            actor_user_id=current_user.id,
            action=order_audit_svc.ACTION_ITEM_EDIT,
            summary=f"Edited item #{item.id} after kitchen start",
            payload={
                "item_id": item.id,
                "product_id": item.product_id,
                "previous_quantity": previous_qty,
                "new_quantity": item.quantity,
                "previous_status": previous_status,
            },
        )
    session.commit()
    
    # Calculate new total
    active_items = [i for i in all_items if not i.removed_by_customer and i.removed_by_user_id is None]
    new_total = sum(i.price_cents * i.quantity for i in active_items)
    
    # Publish update
    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(current_user.tenant_id, {
        "type": "item_updated",
        "order_id": order.id,
        "item_id": item.id,
        "new_quantity": item.quantity,
        "table_name": table.name if table else "Unknown",
        "new_total_cents": new_total
    }, table_id=order.table_id)
    
    return {
        "status": "item_updated",
        "order_id": order.id,
        "item_id": item.id,
        "new_quantity": item.quantity,
        "new_total_cents": new_total
    }


@app.put("/orders/{order_id}/items/{item_id}/replace")
def replace_order_item_staff(
    order_id: int,
    item_id: int,
    body: models.OrderItemReplace,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_REMOVE_ITEM))],
    session: Session = Depends(get_session),
) -> dict:
    """Replace product on an unpaid, undelivered line (#586). Post-payment replace is out of scope."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.paid_at is not None or order.status == models.OrderStatus.paid:
        raise HTTPException(
            status_code=400,
            detail="Cannot replace items on a paid order (refund/fiscal path not in this slice)",
        )
    if order.status == models.OrderStatus.cancelled:
        raise HTTPException(status_code=400, detail="Cannot replace items on a cancelled order")
    assert_order_fiscally_mutable(session, current_user.tenant_id, order.id)

    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id,
        )
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    if item.removed_by_customer or item.removed_by_user_id is not None:
        raise HTTPException(status_code=400, detail="Cannot replace a removed item")
    if item.status in (models.OrderItemStatus.delivered, models.OrderItemStatus.cancelled):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot replace item with status {item.status.value}",
        )
    if bool(getattr(item, "held", False)):
        raise HTTPException(
            status_code=400,
            detail="Item is held; fire or unhold before replacing",
        )

    tenant_id = current_user.tenant_id
    product_name: str | None = None
    price_cents: int | None = None
    cost_cents: int | None = None
    product_tax_id: int | None = None
    effective_product_id: int
    line_tenant_product: models.TenantProduct | None = None
    source = (body.source or "").strip().lower() or None

    if source == "tenant_product" or source is None:
        tenant_product = session.exec(
            select(models.TenantProduct).where(
                models.TenantProduct.id == body.product_id,
                models.TenantProduct.tenant_id == tenant_id,
            )
        ).first()
        if tenant_product:
            line_tenant_product = tenant_product
            product_name = tenant_product.name
            price_cents = tenant_product.price_cents
            cost_cents = getattr(tenant_product, "cost_cents", None)
            product_tax_id = getattr(tenant_product, "tax_id", None)
            if tenant_product.product_id is not None:
                effective_product_id = tenant_product.product_id
            else:
                link_price = _price_cents_from_tenant_product_row(session, tenant_product)
                if link_price is None:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Menu item «{tenant_product.name}» has no selling price. "
                            "Set a price in the menu or link a supplier product with a price."
                        ),
                    )
                new_product = models.Product(
                    name=tenant_product.name,
                    price_cents=link_price,
                    cost_cents=cost_cents,
                    tenant_id=tenant_id,
                )
                session.add(new_product)
                session.flush()
                effective_product_id = new_product.id
                tenant_product.product_id = new_product.id
                if tenant_product.price_cents is None:
                    tenant_product.price_cents = link_price
                session.add(tenant_product)
                price_cents = link_price
        elif source == "tenant_product":
            raise HTTPException(
                status_code=400, detail=f"TenantProduct {body.product_id} not found"
            )
        else:
            product = session.exec(
                select(models.Product).where(
                    models.Product.id == body.product_id,
                    models.Product.tenant_id == tenant_id,
                )
            ).first()
            if not product:
                raise HTTPException(
                    status_code=400, detail=f"Product {body.product_id} not found"
                )
            product_name = product.name
            price_cents = product.price_cents
            cost_cents = getattr(product, "cost_cents", None)
            product_tax_id = getattr(product, "tax_id", None)
            effective_product_id = product.id
    elif source == "product":
        product = session.exec(
            select(models.Product).where(
                models.Product.id == body.product_id,
                models.Product.tenant_id == tenant_id,
            )
        ).first()
        if not product:
            raise HTTPException(status_code=400, detail=f"Product {body.product_id} not found")
        product_name = product.name
        price_cents = product.price_cents
        cost_cents = getattr(product, "cost_cents", None)
        product_tax_id = getattr(product, "tax_id", None)
        effective_product_id = product.id
    else:
        raise HTTPException(
            status_code=400,
            detail="source must be 'tenant_product', 'product', or omitted",
        )

    price_cents = _finalize_menu_order_line_price_cents(
        session,
        tenant_id=tenant_id,
        request_product_id=body.product_id,
        effective_product_id=effective_product_id,
        line_tenant_product=line_tenant_product,
        price_cents=price_cents,
        product_name=product_name,
    )

    item_answers, cust_summary, cust_delta_cents = validate_and_normalize_customization_answers(
        session, tenant_id, effective_product_id, body.customization_answers
    )
    if cust_delta_cents:
        price_cents = max(0, int(price_cents) + int(cust_delta_cents))

    product_category = None
    eff_product = session.get(models.Product, effective_product_id)
    if eff_product and eff_product.category:
        product_category = eff_product.category
    elif line_tenant_product is not None:
        catalog_item = session.get(models.ProductCatalog, line_tenant_product.catalog_id)
        if catalog_item and catalog_item.category:
            product_category = catalog_item.category

    channel = (
        order.order_channel.value
        if hasattr(order.order_channel, "value")
        else str(order.order_channel or models.OrderChannel.table.value)
    )
    promo_applied = promo_svc.resolve_line_price(
        session,
        tenant_id=tenant_id,
        list_price_cents=price_cents,
        product_category=product_category,
        channel=channel,
    )
    list_price_cents = promo_applied["list_price_cents"]
    unit_discount_cents = promo_applied["discount_cents"]
    promo_id = promo_applied["promo_id"]
    promo_snapshot = promo_applied["promo_snapshot"]
    price_cents = promo_applied["price_cents"]

    order_date = order.created_at.date() if order.created_at else date.today()
    effective_tax = _get_effective_tax(session, tenant_id, product_tax_id, order_date)
    tax_id = effective_tax.id if effective_tax else None
    tax_rate = effective_tax.rate_percent if effective_tax else 0
    line_tax_cents = (
        _tax_amount_cents_inclusive(price_cents, item.quantity, tax_rate)
        if effective_tax
        else 0
    )

    # Customization/modifiers: body fields replace prior line answers (None clears).
    norm_modifiers, lm_summary = validate_and_normalize_line_modifiers(body.line_modifiers)
    if body.notes is not None:
        item_note = normalize_order_note(body.notes)
    else:
        item_note = item.notes

    previous_product_id = item.product_id
    previous_product_name = item.product_name
    previous_price = item.price_cents
    previous_status = item.status.value if item.status else None

    status_product = session.get(models.Product, effective_product_id)
    skip_kds = product_skips_kitchen(status_product)
    tenant = session.get(models.Tenant, tenant_id)
    course_n, held_n = line_pacing_fields(
        tenant=tenant, product=status_product, skip_kitchen=skip_kds
    )

    now = datetime.now(timezone.utc)
    item.product_id = effective_product_id
    item.product_name = product_name or item.product_name
    item.price_cents = price_cents
    item.cost_cents = cost_cents
    item.notes = item_note
    item.customization_answers = item_answers if item_answers else None
    item.customization_summary = cust_summary
    item.line_modifiers = norm_modifiers
    item.line_modifiers_summary = lm_summary
    item.list_price_cents = list_price_cents
    item.discount_cents = unit_discount_cents
    item.promo_id = promo_id
    item.promo_snapshot = promo_snapshot
    item.tax_id = tax_id
    item.tax_rate_percent = tax_rate if effective_tax else None
    item.tax_amount_cents = line_tax_cents if effective_tax else None
    item.status = initial_order_item_status(status_product)
    item.status_updated_at = now
    item.prepared_by_user_id = None
    item.delivered_by_user_id = None
    item.course = course_n
    item.held = held_n
    item.modified_by_user_id = current_user.id
    item.modified_at = now
    session.add(item)

    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order_id)
    ).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    session.add(order)
    order_audit_svc.record_order_change(
        session,
        tenant_id=tenant_id,
        order_id=order.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_ITEM_REPLACE,
        summary=f"Replaced item #{item.id}: {previous_product_name} → {item.product_name}",
        payload={
            "item_id": item.id,
            "previous_product_id": previous_product_id,
            "new_product_id": item.product_id,
            "previous_product_name": previous_product_name,
            "new_product_name": item.product_name,
            "previous_price_cents": previous_price,
            "new_price_cents": item.price_cents,
            "previous_status": previous_status,
            "new_status": item.status.value if item.status else None,
        },
    )
    session.commit()

    active_items = [
        i for i in all_items if not i.removed_by_customer and i.removed_by_user_id is None
    ]
    new_total = sum(i.price_cents * i.quantity for i in active_items)
    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(
        current_user.tenant_id,
        {
            "type": "item_replaced",
            "order_id": order.id,
            "item_id": item.id,
            "product_name": item.product_name,
            "table_name": table.name if table else "Unknown",
            "new_total_cents": new_total,
            "order_status": order.status.value
            if hasattr(order.status, "value")
            else str(order.status),
        },
        table_id=order.table_id,
    )
    return {
        "status": "item_replaced",
        "order_id": order.id,
        "item_id": item.id,
        "product_id": item.product_id,
        "product_name": item.product_name,
        "price_cents": item.price_cents,
        "item_status": item.status.value if item.status else None,
        "order_status": order.status.value
        if hasattr(order.status, "value")
        else str(order.status),
        "new_total_cents": new_total,
    }


@app.delete("/orders/{order_id}/items/{item_id}")
def remove_order_item_staff(
    order_id: int,
    item_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_REMOVE_ITEM))],
    reason: str | None = Query(None, description="Required reason when removing ready items"),
    session: Session = Depends(get_session)
) -> dict:
    """Remove order item (restaurant staff). Reason required for ready/delivered items (audit/tax)."""
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == current_user.tenant_id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    assert_order_fiscally_mutable(session, current_user.tenant_id, order.id)

    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id
        )
    ).first()
    
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    
    # Validation: Reason required when removing ready or delivered items (audit/tax)
    if item.status in (models.OrderItemStatus.ready, models.OrderItemStatus.delivered):
        if not reason or not reason.strip():
            raise HTTPException(
                status_code=400,
                detail="Reason is required when removing ready or delivered items (for audit and tax reporting)"
            )
    
    previous_item_status = item.status.value if item.status else None
    # Soft delete
    item.removed_by_customer = False
    item.removed_by_user_id = current_user.id
    item.removed_at = datetime.now(timezone.utc)
    item.removed_reason = reason
    item.cancelled_reason = reason
    item.status = models.OrderItemStatus.cancelled
    
    session.add(item)
    
    # Recompute order status and total
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    
    session.add(order)
    order_audit_svc.record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=order.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_ITEM_REMOVE,
        summary=f"Removed item #{item.id}",
        payload={
            "item_id": item.id,
            "product_id": item.product_id,
            "previous_status": previous_item_status,
            "reason": (reason or "").strip()[:200] or None,
        },
    )
    session.commit()
    
    # Calculate new total
    active_items = [i for i in all_items if not i.removed_by_customer and i.removed_by_user_id is None]
    new_total = sum(i.price_cents * i.quantity for i in active_items)
    
    # Publish update
    table = session.exec(select(models.Table).where(models.Table.id == order.table_id)).first()
    publish_order_update(current_user.tenant_id, {
        "type": "item_removed",
        "order_id": order.id,
        "item_id": item.id,
        "removed_by": "staff",
        "table_name": table.name if table else "Unknown",
        "new_total_cents": new_total
    }, table_id=order.table_id)
    
    return {
        "status": "item_removed",
        "order_id": order.id,
        "removed_item_id": item.id,
        "new_total_cents": new_total
    }


# ============ ORDER MODIFICATION (Public - Customer) ============

@app.delete("/menu/{table_token}/order/{order_id}/items/{item_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def remove_order_item(
    request: Request,
    table_token: str,
    order_id: int,
    item_id: int,
    session_id: str | None = Query(None, description="Session identifier for order validation"),
    reason: str | None = Query(None, description="Optional reason for removal"),
    session: Session = Depends(get_session)
) -> dict:
    """Remove item from order (soft delete - customer)."""
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.table_id == table.id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Security: Validate that order belongs to this session
    # If order has a session_id, request must provide matching session_id
    if order.session_id and order.session_id != session_id:
        raise HTTPException(status_code=403, detail="Order does not belong to this session")
    
    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id
        )
    ).first()
    
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    
    # Validation: Cannot remove items that are already being prepared or delivered
    if item.status in [models.OrderItemStatus.delivered, models.OrderItemStatus.preparing, models.OrderItemStatus.ready]:
        status_label = {
            models.OrderItemStatus.delivered: "delivered",
            models.OrderItemStatus.preparing: "being prepared",
            models.OrderItemStatus.ready: "ready"
        }.get(item.status, "in progress")
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot remove items that are {status_label}. Only pending items can be removed."
        )
    
    # Soft delete: Mark as removed (NEVER actually delete)
    item.removed_by_customer = True
    item.removed_at = datetime.now(timezone.utc)
    item.removed_reason = reason
    item.status = models.OrderItemStatus.cancelled
    
    session.add(item)
    
    # Recompute order status and total
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    
    session.add(order)
    session.commit()
    
    # Calculate new total (exclude removed items)
    active_items = [i for i in all_items if not i.removed_by_customer]
    new_total = sum(i.price_cents * i.quantity for i in active_items)
    
    # Publish update
    publish_order_update(order.tenant_id, {
        "type": "item_removed",
        "order_id": order.id,
        "item_id": item.id,
        "table_name": table.name,
        "new_total_cents": new_total
    }, table_id=order.table_id)

    return JSONResponse(content={
        "status": "item_removed",
        "order_id": order.id,
        "removed_item_id": item.id,
        "new_total_cents": new_total,
        "items_remaining": len(active_items),
    })


@app.put("/menu/{table_token}/order/{order_id}/items/{item_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def update_order_item_quantity(
    request: Request,
    table_token: str,
    order_id: int,
    item_id: int,
    item_update: models.OrderItemUpdate,
    session_id: str | None = Query(None, description="Session identifier for order validation"),
    session: Session = Depends(get_session)
) -> dict:
    """Update order item quantity (customer)."""
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.table_id == table.id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Security: Validate that order belongs to this session
    # If order has a session_id, request must provide matching session_id
    if order.session_id and order.session_id != session_id:
        raise HTTPException(status_code=403, detail="Order does not belong to this session")
    
    item = session.exec(
        select(models.OrderItem).where(
            models.OrderItem.id == item_id,
            models.OrderItem.order_id == order_id
        )
    ).first()
    
    if not item:
        raise HTTPException(status_code=404, detail="Order item not found")
    
    # Validation: Cannot modify items that are already being prepared or delivered
    if item.status in [models.OrderItemStatus.delivered, models.OrderItemStatus.preparing, models.OrderItemStatus.ready]:
        status_label = {
            models.OrderItemStatus.delivered: "delivered",
            models.OrderItemStatus.preparing: "being prepared",
            models.OrderItemStatus.ready: "ready"
        }.get(item.status, "in progress")
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot modify items that are {status_label}. Only pending items can be modified."
        )
    
    # If quantity is 0, remove item (soft delete)
    if item_update.quantity <= 0:
        item.removed_by_customer = True
        item.removed_at = datetime.now(timezone.utc)
        item.status = models.OrderItemStatus.cancelled
    else:
        item.quantity = item_update.quantity
    
    session.add(item)
    
    # Recompute order status and total
    all_items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    recompute_order_status_preserving_payment(order, list(all_items))
    
    session.add(order)
    session.commit()
    
    # Calculate new total (exclude items removed by customer OR staff)
    active_items = [i for i in all_items if not i.removed_by_customer and i.removed_by_user_id is None]
    new_total = sum(i.price_cents * i.quantity for i in active_items)
    
    # Publish update
    publish_order_update(order.tenant_id, {
        "type": "item_updated",
        "order_id": order.id,
        "item_id": item.id,
        "new_quantity": item.quantity,
        "table_name": table.name,
        "new_total_cents": new_total
    }, table_id=order.table_id)

    return JSONResponse(content={
        "status": "item_updated",
        "order_id": order.id,
        "item_id": item.id,
        "new_quantity": item.quantity,
        "new_total_cents": new_total,
    })


@app.delete("/menu/{table_token}/order/{order_id}")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_public_menu_per_minute', 30)}/minute"
)
def cancel_order(
    request: Request,
    table_token: str,
    order_id: int,
    session_id: str | None = Query(None, description="Session identifier for order validation"),
    session: Session = Depends(get_session)
) -> dict:
    """Cancel entire order (soft delete - customer)."""
    table = session.exec(select(models.Table).where(models.Table.token == table_token)).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    order = session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.table_id == table.id
        )
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Security: Validate that order belongs to this session
    # If order has a session_id, request must provide matching session_id
    if order.session_id and order.session_id != session_id:
        raise HTTPException(status_code=403, detail="Order does not belong to this session")
    
    # Validation: Cannot cancel if any items are being prepared, ready, or delivered
    items = session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order_id)).all()
    active_items = [item for item in items if not item.removed_by_customer]
    in_progress_items = [
        item for item in active_items 
        if item.status in [models.OrderItemStatus.preparing, models.OrderItemStatus.ready, models.OrderItemStatus.delivered]
    ]
    if in_progress_items:
        statuses = [item.status.value for item in in_progress_items]
        if models.OrderItemStatus.delivered.value in statuses:
            raise HTTPException(status_code=400, detail="Cannot cancel order with delivered items")
        elif models.OrderItemStatus.ready.value in statuses:
            raise HTTPException(status_code=400, detail="Cannot cancel order with items that are ready. Only pending items can be cancelled.")
        else:
            raise HTTPException(status_code=400, detail="Cannot cancel order with items that are being prepared. Only pending items can be cancelled.")
    
    # Soft delete: Mark order and all items as cancelled
    order.status = models.OrderStatus.cancelled
    order.cancelled_at = datetime.now(timezone.utc)
    order.cancelled_by = "customer"
    order.session_id = None  # Prevent order reuse - new orders get new numbers
    
    for item in items:
        if not item.removed_by_customer:  # Only cancel items not already removed
            item.removed_by_customer = True
            item.removed_at = datetime.now(timezone.utc)
            item.status = models.OrderItemStatus.cancelled

    session.add(order)
    if table.active_order_id == order.id:
        table.active_order_id = None
        session.add(table)

    session.commit()

    # Publish update
    publish_order_update(order.tenant_id, {
        "type": "order_cancelled",
        "order_id": order.id,
        "table_name": table.name,
        "cancelled_items": len(items)
    }, table_id=order.table_id)

    return JSONResponse(content={
        "status": "order_cancelled",
        "order_id": order.id,
        "cancelled_items": len(items),
    })


# ============ REVOLUT MERCHANT API ============

REVOLUT_API_BASE = "https://merchant.revolut.com/api/1.0"
REVOLUT_API_VERSION = "2024-05-01"


def _revolut_create_order(
    *,
    secret: str,
    amount_cents: int,
    currency: str,
    merchant_order_ext_ref: str,
    redirect_url: str | None = None,
    cancel_url: str | None = None,
) -> dict:
    """Create a Revolut Merchant order. Returns dict with id, checkout_url, and optionally token/public_id."""
    url = f"{REVOLUT_API_BASE}/order"
    headers = {
        "Authorization": f"Bearer {secret}",
        "Revolut-Api-Version": REVOLUT_API_VERSION,
        "Content-Type": "application/json",
    }
    payload = {
        "amount": amount_cents,
        "currency": currency.upper(),
        "merchant_order_ext_ref": merchant_order_ext_ref,
    }
    if redirect_url:
        payload["redirect_url"] = redirect_url
    if cancel_url:
        payload["cancel_url"] = cancel_url
    resp = requests.post(url, json=payload, headers=headers, timeout=15)
    resp.raise_for_status()
    return resp.json()


def _revolut_retrieve_order(secret: str, revolut_order_id: str) -> dict:
    """Retrieve a Revolut order by id. Returns order dict with state."""
    url = f"{REVOLUT_API_BASE}/order/{revolut_order_id}"
    headers = {
        "Authorization": f"Bearer {secret}",
        "Revolut-Api-Version": REVOLUT_API_VERSION,
    }
    resp = requests.get(url, headers=headers, timeout=10)
    resp.raise_for_status()
    return resp.json()


# ============ PAYMENTS (Public - for customer checkout) ============


@app.post("/orders/{order_id}/create-payment-intent")
@limiter.limit(f"{getattr(settings, 'rate_limit_payment_per_minute', 10)}/minute")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_payment_per_order_per_hour', 3)}/hour",
    key_func=_rate_limit_key_payment_order,
)
def create_payment_intent(
    request: Request,
    order_id: int,
    table_token: str | None = None,
    public_order_token: str | None = None,
    method: str | None = None,
    body: models.GuestPaymentIntentCreate | None = None,
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Create a Stripe PaymentIntent for an order (table guest or public delivery).

    Pass ``method=crypto`` for Stripe stablecoin / Crypto payment method (#439).
    Optional body may request a **partial** intent by amount, lines, or guest session (#443 E).
    """
    order, table, display_name = _resolve_guest_payment_order(
        session,
        order_id,
        table_token=table_token,
        public_order_token=public_order_token,
    )

    if order.paid_at or order.status == models.OrderStatus.paid:
        raise HTTPException(status_code=400, detail="Order is already paid")

    recon = order_pay_svc.reconciliation_dict(session, order)
    remaining = int(recon.get("amount_remaining_cents") or 0)
    if remaining <= 0:
        # Fall back to legacy full-order total when no legs exist yet.
        remaining = _guest_order_payable_total_cents(session, order)
    if remaining <= 0:
        raise HTTPException(status_code=400, detail="Order has no remaining balance")

    payload = body or models.GuestPaymentIntentCreate()
    charge_cents = remaining
    line_ids: list[int] | None = None
    guest_sid = (payload.guest_session_id or "").strip() or None
    split_meta = "0"

    if guest_sid or (payload.order_item_ids and len(payload.order_item_ids) > 0):
        if guest_sid and payload.order_item_ids:
            raise HTTPException(
                status_code=400,
                detail="Provide either guest_session_id or order_item_ids, not both",
            )
        if guest_sid:
            line_ids = order_pay_svc.resolve_guest_session_item_ids(
                session, order=order, guest_session_id=guest_sid
            )
        else:
            line_ids = [int(x) for x in (payload.order_item_ids or [])]
        charge_cents, _items = order_pay_svc.resolve_line_payment_amount(
            session, order=order, order_item_ids=line_ids
        )
        split_meta = "1"
        if payload.amount_cents is not None and int(payload.amount_cents) != charge_cents:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"amount_cents {int(payload.amount_cents)} does not match "
                    f"selected lines total {charge_cents}"
                ),
            )
    elif payload.amount_cents is not None:
        charge_cents = int(payload.amount_cents)
        if charge_cents < 1:
            raise HTTPException(status_code=400, detail="amount_cents must be at least 1")
        if charge_cents > remaining:
            raise HTTPException(
                status_code=400,
                detail=f"amount_cents {charge_cents} exceeds remaining {remaining}",
            )
        if charge_cents < remaining:
            split_meta = "1"

    # Get tenant for description, currency, and Stripe keys
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == order.tenant_id)
    ).first()

    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    is_crypto = (method or "").strip().lower() == "crypto"
    if is_crypto and not getattr(tenant, "stripe_crypto_enabled", False):
        raise HTTPException(
            status_code=400,
            detail="Crypto payments are not enabled for this restaurant",
        )

    # Use tenant-specific Stripe keys, fallback to global config
    stripe_secret_key = tenant.stripe_secret_key or settings.stripe_secret_key
    if not stripe_secret_key:
        raise HTTPException(
            status_code=400, detail="Stripe not configured for this tenant"
        )

    # Resolve Stripe currency:
    # 1) tenant.currency_code (ISO 4217) if set
    # 2) legacy tenant.currency symbol mapping
    # 3) global default settings.stripe_currency
    tenant_currency_code = tenant.currency_code
    if tenant_currency_code and isinstance(tenant_currency_code, str):
        stripe_currency = tenant_currency_code.strip().lower()
    else:
        currency_symbol = tenant.currency if tenant.currency else None
        stripe_currency = (
            _get_stripe_currency_code(currency_symbol) or settings.stripe_currency
        ).lower()

    try:
        # Use tenant-specific Stripe key
        metadata = {
            "order_id": str(order.id),
            "tenant_id": str(order.tenant_id),
            "split_pay": split_meta,
            "charge_cents": str(charge_cents),
        }
        if guest_sid:
            metadata["guest_session_id"] = guest_sid[:128]
        if line_ids:
            metadata["order_item_ids"] = ",".join(str(i) for i in line_ids)[:500]
        if is_crypto:
            metadata["pay_kind"] = "crypto"
        if table is not None:
            metadata["table_id"] = str(table.id)
        else:
            metadata["order_channel"] = models.OrderChannel.satisfecho_delivery.value
        create_kwargs: dict[str, Any] = {
            "amount": charge_cents,
            "currency": stripe_currency,
            "api_key": stripe_secret_key,
            "metadata": metadata,
            "description": f"Order #{order.id} at {tenant.name} - {display_name}",
        }
        if is_crypto:
            create_kwargs["payment_method_types"] = ["crypto"]
        intent = stripe.PaymentIntent.create(**create_kwargs)

        # JSONResponse so slowapi can inject rate-limit headers (requires a Response instance)
        return JSONResponse(
            content={
                "client_secret": intent.client_secret,
                "payment_intent_id": intent.id,
                "amount": charge_cents,
                "amount_remaining_cents": remaining,
                "split_pay": split_meta == "1",
                "method": "crypto" if is_crypto else "card",
            }
        )
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/orders/{order_id}/confirm-payment")
@limiter.limit(f"{getattr(settings, 'rate_limit_payment_per_minute', 10)}/minute")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_payment_per_order_per_hour', 3)}/hour",
    key_func=_rate_limit_key_payment_order,
)
def confirm_payment(
    request: Request,
    order_id: int,
    payment_intent_id: str,
    table_token: str | None = None,
    public_order_token: str | None = None,
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Record a Stripe PaymentIntent as a payment leg; mark paid when balance is covered.

    Supports full settlement (legacy) and partial multi-intent legs (#443 E).
    """
    order, table, display_name = _resolve_guest_payment_order(
        session,
        order_id,
        table_token=table_token,
        public_order_token=public_order_token,
    )

    # Get tenant for Stripe keys
    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == order.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Use tenant-specific Stripe keys, fallback to global config
    stripe_secret_key = tenant.stripe_secret_key or settings.stripe_secret_key
    if not stripe_secret_key:
        raise HTTPException(
            status_code=400, detail="Stripe not configured for this tenant"
        )

    try:
        intent = stripe.PaymentIntent.retrieve(
            payment_intent_id, api_key=stripe_secret_key
        )
        result = apply_succeeded_stripe_intent(session, order=order, intent=intent)
        return JSONResponse(
            content={
                "status": result["status"],
                "order_id": result["order_id"],
                "amount_remaining_cents": result.get("amount_remaining_cents"),
                "payment": result.get("payment"),
            }
        )
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/orders/{order_id}/create-revolut-order")
@limiter.limit(f"{getattr(settings, 'rate_limit_payment_per_minute', 10)}/minute")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_payment_per_order_per_hour', 3)}/hour",
    key_func=_rate_limit_key_payment_order,
)
def create_revolut_order(
    request: Request,
    order_id: int,
    table_token: str | None = None,
    public_order_token: str | None = None,
    session: Session = Depends(get_session),
) -> dict:
    """Create a Revolut Merchant order and return checkout_url for redirect."""
    order, table, display_name = _resolve_guest_payment_order(
        session,
        order_id,
        table_token=table_token,
        public_order_token=public_order_token,
    )

    items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order_id)
    ).all()
    total_cents = _guest_order_payable_total_cents(session, order)
    if total_cents <= 0:
        raise HTTPException(status_code=400, detail="Order has no items")

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == order.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    revolut_secret = tenant.revolut_merchant_secret or settings.revolut_merchant_secret
    if not revolut_secret or not revolut_secret.strip():
        raise HTTPException(
            status_code=400, detail="Revolut is not configured for this tenant"
        )

    currency = "EUR"
    if tenant.currency_code and isinstance(tenant.currency_code, str):
        currency = tenant.currency_code.strip().upper()
    else:
        c = _get_stripe_currency_code(tenant.currency) or settings.stripe_currency
        if c:
            currency = c.upper()

    redirect_url = None
    cancel_url = None
    if settings.public_app_base_url:
        base = settings.public_app_base_url.rstrip("/")
        if table is not None and table_token:
            redirect_url = f"{base}/menu/{table_token}/payment-success?order_id={order_id}"
            cancel_url = f"{base}/menu/{table_token}"
        else:
            # Token must be query-param (may contain URL-unsafe chars after encoding)
            from urllib.parse import quote

            tok = quote(public_order_token or "", safe="")
            redirect_url = (
                f"{base}/delivery/{order.tenant_id}/payment-success"
                f"?order_id={order_id}&public_order_token={tok}"
            )
            cancel_url = f"{base}/delivery/{order.tenant_id}"

    try:
        rev_order = _revolut_create_order(
            secret=revolut_secret.strip(),
            amount_cents=total_cents,
            currency=currency,
            merchant_order_ext_ref=str(order.id),
            redirect_url=redirect_url,
            cancel_url=cancel_url,
        )
    except requests.RequestException as e:
        logger.exception("Revolut create order failed")
        detail = str(e)
        if getattr(e, "response", None) is not None and hasattr(e.response, "text"):
            try:
                detail = e.response.text or detail
            except Exception:
                pass
        raise HTTPException(status_code=502, detail=f"Revolut request failed: {detail}") from e

    revolut_id = rev_order.get("id") or rev_order.get("order_id")
    checkout_url = rev_order.get("checkout_url")
    if not revolut_id or not checkout_url:
        raise HTTPException(
            status_code=502,
            detail="Invalid response from Revolut (missing id or checkout_url)",
        )

    order.revolut_order_id = str(revolut_id)
    session.add(order)
    session.commit()

    return {
        "checkout_url": checkout_url,
        "revolut_order_id": str(revolut_id),
        "order_id": order.id,
    }


@app.post("/orders/{order_id}/confirm-revolut-payment")
@limiter.limit(f"{getattr(settings, 'rate_limit_payment_per_minute', 10)}/minute")
@limiter.limit(
    f"{getattr(settings, 'rate_limit_payment_per_order_per_hour', 3)}/hour",
    key_func=_rate_limit_key_payment_order,
)
def confirm_revolut_payment(
    request: Request,
    order_id: int,
    table_token: str | None = None,
    public_order_token: str | None = None,
    session: Session = Depends(get_session),
) -> dict:
    """Verify Revolut order is completed and mark our order as paid."""
    order, table, display_name = _resolve_guest_payment_order(
        session,
        order_id,
        table_token=table_token,
        public_order_token=public_order_token,
    )

    if not order.revolut_order_id:
        raise HTTPException(
            status_code=400,
            detail="No Revolut order linked; create a Revolut checkout first",
        )

    tenant = session.exec(
        select(models.Tenant).where(models.Tenant.id == order.tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    revolut_secret = tenant.revolut_merchant_secret or settings.revolut_merchant_secret
    if not revolut_secret or not revolut_secret.strip():
        raise HTTPException(
            status_code=400, detail="Revolut is not configured for this tenant"
        )

    try:
        rev_order = _revolut_retrieve_order(
            revolut_secret.strip(), order.revolut_order_id
        )
    except requests.RequestException as e:
        logger.exception("Revolut retrieve order failed")
        raise HTTPException(
            status_code=502,
            detail="Revolut request failed",
        ) from e

    result = apply_completed_revolut_order(
        session, order=order, tenant=tenant, rev_order=rev_order
    )
    return {"status": result["status"], "order_id": result["order_id"]}
