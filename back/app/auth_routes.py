"""Auth / register / token / OTP / password-reset / refresh / onboarding HTTP (#648 / docs/0124 slice 14).

Paths and auth behaviour match the previous handlers in ``main.py``. Cookie and
security-sensitive: no URL or behaviour change.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel as _BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from . import feature_digest as feature_digest_svc
from . import login_captcha
from . import models, security
from . import otp_recovery
from . import owner_signup as owner_signup_svc
from . import staff_otp_policy as staff_otp_policy_svc
from . import tenant_activity as tenant_activity_svc
from . import email_service as email_svc
from .api_errors import api_error_payload
from .contact_validation import (
    normalize_email_address,
    normalize_phone_e164,
    normalize_signup_email,
)
from .db import engine, get_session, release_db_session
from .language_service import get_requested_language as _get_requested_language
from .messages import get_message
from .permissions import Permission, require_permission, require_role
from .public_tenant_helpers import _normalize_public_http_url
from .rate_limits import _rate_limit_key_user, limiter
from .settings import settings
from .tenant_ui_modules import new_tenant_ui_modules_stored

logger = logging.getLogger(__name__)

router = APIRouter()

# ============ AUTH ============


class OnboardingStarterProductItem(_BaseModel):
    name: str
    price_cents: int | None = None
    enabled: bool = True


class OnboardingStarterProductsBody(_BaseModel):
    products: list[OnboardingStarterProductItem]


@router.post("/register")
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
    referrer: str | None = None,
    referrer_host: str | None = None,
    utm_source: str | None = None,
    utm_medium: str | None = None,
    utm_campaign: str | None = None,
    landing_path: str | None = None,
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

    # Validate phone before any tenant insert so a 400 cannot leave an ownerless restaurant (#655).
    try:
        norm_phone = owner_signup_svc.normalize_optional_signup_phone(phone)
    except ValueError:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_phone", lang))

    # Virgin deployment: if exactly one tenant exists and has no users, first registrant becomes its owner
    from .saas_billing import initial_status_for_new_tenant
    from .signup_attribution import apply_attribution_to_tenant, attribution_dict_from_params

    tenant = owner_signup_svc.get_virgin_bootstrap_tenant(session)
    if tenant is None:
        tenant = models.Tenant(
            name=tenant_name,
            ui_modules=new_tenant_ui_modules_stored(),
            saas_subscription_status=initial_status_for_new_tenant(),
        )
        session.add(tenant)
        session.flush()

    if address and str(address).strip():
        tenant.address = str(address).strip()
    if norm_phone:
        tenant.phone = norm_phone
    if maps_url and str(maps_url).strip():
        from .onboarding import assign_maps_url

        normalized_maps = _normalize_public_http_url(str(maps_url).strip())
        if normalized_maps:
            assign_maps_url(tenant, normalized_maps)
    apply_attribution_to_tenant(
        tenant,
        attribution_dict_from_params(
            referrer=referrer,
            referrer_host=referrer_host,
            utm_source=utm_source,
            utm_medium=utm_medium,
            utm_campaign=utm_campaign,
            landing_path=landing_path,
        ),
    )
    session.add(tenant)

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
    try:
        session.commit()
    except IntegrityError:
        # Concurrent signup with the same mailbox: unique user.email. Roll back the
        # tenant insert from this request so a retry cannot leave a second restaurant.
        session.rollback()
        raise HTTPException(
            status_code=400, detail=api_error_payload("email_already_registered", lang)
        )
    session.refresh(tenant)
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


@router.post("/register/verify-email")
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


@router.post("/register/resend-verification")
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


@router.post("/onboarding/starter-products")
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


@router.get("/tenant/onboarding-checklist")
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


@router.post("/users/me/onboarding-checklist/dismiss")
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


@router.post("/users/me/onboarding-checklist/undismiss")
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


@router.post("/register/provider")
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


@router.get("/captcha/challenge")
@limiter.limit("30/minute")
def get_login_captcha_challenge(request: Request, response: Response) -> dict:
    """Self-hosted SVG CAPTCHA challenge for login (#452). No third-party provider."""
    if not login_captcha.is_enabled():
        raise HTTPException(status_code=404, detail="CAPTCHA disabled")
    return login_captcha.create_challenge()


@router.post("/token")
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


@router.post("/token/otp")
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


@router.post("/logout")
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


@router.post("/password-reset/request")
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


@router.post("/password-reset/confirm")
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


@router.post("/refresh")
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


@router.get("/ws-token")
def get_ws_token(
    request: Request,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
) -> dict:
    """Return the current access token for non-browser WebSocket clients.

    Staff browsers authenticate the tenant socket with the HttpOnly session cookie
    on the same-origin upgrade (#680). Query credentials, when used, must be
    redacted from access logs. Requires a completed staff access token.
    """
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No access token")
    return {"access_token": token}


@router.get("/users/me", response_model=models.UserResponse | None)
def read_users_me(
    current_user: Annotated[models.User | None, Depends(security.get_current_user_optional)],
) -> models.UserResponse | None:
    """Current user when a valid session cookie is present; **200 with JSON `null`** when anonymous (no 401 noise for SPA bootstrap)."""
    if current_user is None:
        return None
    return models.UserResponse.from_user(current_user)


# ============ USER OTP (optional two-factor) ============


@router.get("/users/me/otp/status")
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


@router.post("/users/me/otp/setup")
def otp_setup(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
    lang: str = Depends(_get_requested_language),
) -> dict:
    """Generate a new OTP secret for first-time enrollment (#654).

    OTP is not enabled until confirm. When OTP is already on, setup is rejected
    so the live secret, enabled flag, and recovery codes stay intact. Use
    password-gated reset or disable to replace or turn off an enrolled factor.
    """
    import pyotp

    user = session.get(models.User, current_user.id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    if getattr(user, "otp_enabled", False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("otp_already_enabled", lang),
        )
    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret)
    issuer = "POS"
    label = user.email or "user"
    provisioning_uri = totp.provisioning_uri(name=label, issuer_name=issuer)
    # Store secret but do not enable OTP until user confirms with a code
    user.otp_secret = secret
    user.otp_enabled = False
    otp_recovery.delete_recovery_codes_for_user(session, user.id)
    session.add(user)
    session.commit()
    return {"secret": secret, "provisioning_uri": provisioning_uri}


@router.post("/users/me/otp/confirm")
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


@router.post("/users/me/otp/recovery-codes/regenerate")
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


@router.post("/users/me/otp/disable")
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


@router.post("/users/me/otp/reset")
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

