"""End-user customer accounts: register, login, email verify, profile, order history (#340)."""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated
from urllib.parse import urljoin

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from . import email_service as email_svc
from . import models
from . import otp_recovery
from . import security
from .api_errors import api_error_payload
from .contact_validation import normalize_email_address, normalize_signup_email
from .db import get_session
from .language_service import normalize_language_code
from .messages import get_message
from .rate_limits import limiter
from .settings import settings

logger = logging.getLogger(__name__)

router = APIRouter()

_VERIFICATION_TOKEN_MAX_AGE = timedelta(hours=48)
_MIN_PASSWORD_LEN = 8


def _requested_language(
    request: Request,
    lang: str | None = Query(None, description="Language code (e.g. en, es)"),
) -> str:
    if lang:
        normalized = normalize_language_code(lang)
        if normalized:
            return normalized
    accept = request.headers.get("accept-language") or ""
    for part in accept.split(","):
        lang_part = part.strip().split(";")[0].strip()
        if not lang_part:
            continue
        normalized = normalize_language_code(lang_part)
        if normalized:
            return normalized
    return "en"


def _token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _customer_dict(c: models.Customer) -> dict:
    return {
        "id": c.id,
        "email": c.email,
        "full_name": c.full_name,
        "phone": c.phone,
        "business_name": c.business_name,
        "tax_id": c.tax_id,
        "address": c.address,
        "email_verified": bool(c.email_verified),
        "mfa_enabled": bool(c.otp_enabled),
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def _token_data_for_customer(c: models.Customer) -> dict:
    return {
        "sub": c.email,
        "customer_id": c.id,
        "token_version": c.token_version,
        "type": "customer",
    }


def _set_customer_cookie(response: Response, access_token: str) -> None:
    response.set_cookie(
        key=security.CUSTOMER_ACCESS_COOKIE,
        value=access_token,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
        max_age=settings.access_token_expire_minutes * 60,
    )


def _clear_customer_cookie(response: Response) -> None:
    response.delete_cookie(key=security.CUSTOMER_ACCESS_COOKIE, path="/")


def _verification_url(raw_token: str) -> str | None:
    base = (settings.public_app_base_url or "").strip().rstrip("/")
    if not base:
        return None
    return urljoin(base + "/", f"customer/verify-email?token={raw_token}")


async def _issue_and_send_verification(
    customer: models.Customer,
    session: Session,
    lang: str,
) -> bool:
    raw = secrets.token_urlsafe(32)
    customer.email_verification_token_hash = _token_hash(raw)
    customer.email_verification_sent_at = datetime.now(timezone.utc)
    customer.updated_at = datetime.now(timezone.utc)
    session.add(customer)
    session.commit()
    session.refresh(customer)

    verify_url = _verification_url(raw)
    if not verify_url:
        logger.warning(
            "customer verification email skipped: PUBLIC_APP_BASE_URL unset; customer_id=%s",
            customer.id,
        )
        return False
    if not email_svc.smtp_credentials_configured():
        logger.warning(
            "customer verification email skipped: SMTP not configured; customer_id=%s",
            customer.id,
        )
        return False
    return await email_svc.send_customer_verification_email(
        customer.email, verify_url, lang=lang
    )


@router.post("/register")
@limiter.limit(f"{getattr(settings, 'rate_limit_register_per_hour', 3)}/hour")
async def customer_register(
    request: Request,
    body: models.CustomerRegister,
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    try:
        email = normalize_signup_email(body.email)
    except ValueError as exc:
        code = (
            "email_domain_not_allowed"
            if str(exc) == "email_domain_not_allowed"
            else "invalid_email"
        )
        raise HTTPException(status_code=400, detail=api_error_payload(code, lang))
    if len(body.password) < _MIN_PASSWORD_LEN:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("customer_password_too_short", lang, min_length=_MIN_PASSWORD_LEN),
        )
    existing = session.exec(
        select(models.Customer).where(models.Customer.email == email)
    ).first()
    if existing:
        raise HTTPException(
            status_code=400, detail=api_error_payload("email_already_registered", lang)
        )

    customer = models.Customer(
        email=email,
        hashed_password=security.get_password_hash(body.password),
        full_name=(body.full_name.strip() if body.full_name else None) or None,
        email_verified=False,
    )
    session.add(customer)
    session.commit()
    session.refresh(customer)

    email_sent = await _issue_and_send_verification(customer, session, lang)
    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content={
            "status": "created",
            "id": customer.id,
            "email": customer.email,
            "email_verified": False,
            "verification_email_sent": email_sent,
        },
    )


@router.post("/token")
@limiter.limit(f"{getattr(settings, 'rate_limit_login_per_15min', 5)}/15 minutes")
def customer_login(
    request: Request,
    body: models.CustomerLogin,
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    try:
        email = normalize_email_address(body.email)
    except ValueError:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))
    customer = session.exec(
        select(models.Customer).where(models.Customer.email == email)
    ).first()
    if not customer or not security.verify_password(body.password, customer.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("incorrect_username_or_password", lang),
        )

    if customer.otp_enabled and customer.otp_secret:
        temp_token = security.create_customer_otp_pending_token(
            _token_data_for_customer(customer)
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": api_error_payload("otp_required", lang),
                "require_otp": True,
                "temp_token": temp_token,
            },
        )

    access_token = security.create_access_token(
        data=_token_data_for_customer(customer),
        expires_delta=security.timedelta(minutes=settings.access_token_expire_minutes),
    )
    response = JSONResponse(
        content={
            "status": "success",
            "email_verified": bool(customer.email_verified),
            "mfa_enabled": bool(customer.otp_enabled),
        }
    )
    _set_customer_cookie(response, access_token)
    return response


@router.post("/logout")
def customer_logout() -> JSONResponse:
    response = JSONResponse(content={"status": "ok"})
    _clear_customer_cookie(response)
    return response


@router.get("/me")
def customer_me(
    current: Annotated[models.Customer, Depends(security.get_current_customer)],
) -> dict:
    return _customer_dict(current)


@router.get("/verify-email")
@limiter.limit(f"{getattr(settings, 'rate_limit_password_reset_per_hour', 5)}/hour")
def customer_verify_email(
    request: Request,
    token: str = Query(..., min_length=8, max_length=128),
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    th = _token_hash(token)
    customer = session.exec(
        select(models.Customer).where(models.Customer.email_verification_token_hash == th)
    ).first()
    if not customer:
        raise HTTPException(
            status_code=400, detail=api_error_payload("customer_verification_invalid", lang)
        )
    sent_at = customer.email_verification_sent_at
    if sent_at is not None:
        if sent_at.tzinfo is None:
            sent_at = sent_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - sent_at > _VERIFICATION_TOKEN_MAX_AGE:
            raise HTTPException(
                status_code=400, detail=api_error_payload("customer_verification_expired", lang)
            )

    customer.email_verified = True
    customer.email_verification_token_hash = None
    customer.email_verification_sent_at = None
    customer.updated_at = datetime.now(timezone.utc)
    session.add(customer)
    session.commit()
    return {"status": "ok", "email": customer.email, "email_verified": True}


@router.post("/resend-verification")
@limiter.limit(f"{getattr(settings, 'rate_limit_password_reset_per_hour', 5)}/hour")
async def customer_resend_verification(
    request: Request,
    body: models.CustomerResendVerification,
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    """Always return ok to avoid email enumeration; send only when account is unverified."""
    msg = get_message("customer_verification_resent", lang)
    try:
        email = normalize_email_address(body.email)
    except ValueError:
        return {"status": "ok", "message": msg}

    customer = session.exec(
        select(models.Customer).where(models.Customer.email == email)
    ).first()
    if customer and not customer.email_verified:
        await _issue_and_send_verification(customer, session, lang)
    return {"status": "ok", "message": msg}


@router.get("/orders")
def customer_orders(
    current: Annotated[models.Customer, Depends(security.get_current_customer)],
    session: Session = Depends(get_session),
    limit: int = Query(50, ge=1, le=100),
) -> dict:
    """List orders linked to this end-user account (empty until public flows attach customer_id)."""
    rows = session.exec(
        select(models.Order)
        .where(
            models.Order.customer_id == current.id,
            models.Order.deleted_at.is_(None),
        )
        .order_by(models.Order.created_at.desc())  # type: ignore[union-attr]
        .limit(limit)
    ).all()
    orders = [
        {
            "id": o.id,
            "tenant_id": o.tenant_id,
            "status": o.status.value if hasattr(o.status, "value") else str(o.status),
            "order_channel": (
                o.order_channel.value
                if hasattr(o.order_channel, "value")
                else str(o.order_channel)
            ),
            "customer_name": o.customer_name,
            "created_at": o.created_at.isoformat() if o.created_at else None,
            "paid_at": o.paid_at.isoformat() if o.paid_at else None,
        }
        for o in rows
    ]
    return {"orders": orders, "count": len(orders)}


class CustomerMfaCodeBody(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)


class CustomerMfaPasswordBody(BaseModel):
    password: str = Field(..., min_length=1, max_length=256)


class CustomerMfaVerifyBody(BaseModel):
    temp_token: str = Field(..., min_length=8, max_length=4096)
    code: str = Field(..., min_length=1, max_length=32)


def _require_verified_customer(
    customer: models.Customer, lang: str
) -> None:
    if not customer.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=api_error_payload("customer_mfa_email_unverified", lang),
        )


def _customer_from_mfa_pending(session: Session, payload: dict) -> models.Customer | None:
    email = payload.get("sub")
    customer_id = payload.get("customer_id")
    token_version: int = payload.get("token_version", 0)
    if email is None or customer_id is None:
        return None
    customer = session.get(models.Customer, customer_id)
    if (
        customer is None
        or customer.email != email
        or customer.token_version != token_version
    ):
        return None
    return customer


@router.get("/mfa/status")
def customer_mfa_status(
    current: Annotated[models.Customer, Depends(security.get_current_customer)],
    session: Session = Depends(get_session),
) -> dict:
    remaining = 0
    if current.otp_enabled and current.id is not None:
        remaining = otp_recovery.unused_customer_recovery_code_count(session, current.id)
    return {
        "mfa_enabled": bool(current.otp_enabled),
        "email_verified": bool(current.email_verified),
        "recovery_codes_remaining": remaining,
    }


@router.post("/mfa/setup")
def customer_mfa_setup(
    current: Annotated[models.Customer, Depends(security.get_current_customer)],
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    """Generate a TOTP secret. MFA is not on until confirm with a valid code (#583)."""
    import pyotp

    _require_verified_customer(current, lang)
    customer = session.get(models.Customer, current.id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret)
    provisioning_uri = totp.provisioning_uri(
        name=customer.email or "customer",
        issuer_name="Satisfecho",
    )
    customer.otp_secret = secret
    customer.otp_enabled = False
    customer.updated_at = datetime.now(timezone.utc)
    otp_recovery.delete_recovery_codes_for_customer(session, customer.id)
    session.add(customer)
    session.commit()
    return {"secret": secret, "provisioning_uri": provisioning_uri}


@router.post("/mfa/confirm")
def customer_mfa_confirm(
    body: CustomerMfaCodeBody,
    current: Annotated[models.Customer, Depends(security.get_current_customer)],
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    import pyotp

    _require_verified_customer(current, lang)
    customer = session.get(models.Customer, current.id)
    if not customer or not customer.otp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("customer_mfa_setup_first", lang),
        )
    totp = pyotp.TOTP(customer.otp_secret)
    if not totp.verify(body.code.strip(), valid_window=1):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("invalid_otp_code", lang),
        )
    plain_codes = otp_recovery.generate_recovery_codes()
    otp_recovery.replace_customer_recovery_codes(session, customer.id, plain_codes)
    customer.otp_enabled = True
    customer.updated_at = datetime.now(timezone.utc)
    session.add(customer)
    session.commit()
    return {
        "status": "ok",
        "mfa_enabled": True,
        "recovery_codes": plain_codes,
    }


@router.post("/mfa/verify")
@limiter.limit(f"{getattr(settings, 'rate_limit_login_per_15min', 5)}/15 minutes")
def customer_mfa_verify(
    request: Request,
    body: CustomerMfaVerifyBody,
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    """After password login returned require_otp, submit TOTP or unused recovery code."""
    try:
        payload = security.decode_customer_otp_pending_token(body.temp_token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("otp_session_expired", lang),
        )
    customer = _customer_from_mfa_pending(session, payload)
    if (
        not customer
        or not customer.otp_secret
        or not customer.otp_enabled
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("otp_session_invalid", lang),
        )
    raw_code = (body.code or "").strip()
    import pyotp

    if otp_recovery.looks_like_totp_code(raw_code):
        totp = pyotp.TOTP(customer.otp_secret)
        code_ok = bool(totp.verify(raw_code, valid_window=1))
    else:
        code_ok = otp_recovery.try_consume_customer_recovery_code(
            session, customer.id, raw_code
        )
        if code_ok:
            session.commit()
    if not code_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("invalid_otp_code", lang),
        )
    access_token = security.create_access_token(
        data=_token_data_for_customer(customer),
        expires_delta=security.timedelta(minutes=settings.access_token_expire_minutes),
    )
    response = JSONResponse(
        content={
            "status": "success",
            "email_verified": bool(customer.email_verified),
            "mfa_enabled": True,
        }
    )
    _set_customer_cookie(response, access_token)
    return response


@router.post("/mfa/disable")
def customer_mfa_disable(
    body: CustomerMfaPasswordBody,
    current: Annotated[models.Customer, Depends(security.get_current_customer)],
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    customer = session.get(models.Customer, current.id)
    if not customer or not customer.otp_secret:
        return {"status": "ok", "mfa_enabled": False}
    if not security.verify_password(body.password.strip(), customer.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("incorrect_actor_password", lang),
        )
    otp_recovery.delete_recovery_codes_for_customer(session, customer.id)
    customer.otp_secret = None
    customer.otp_enabled = False
    customer.updated_at = datetime.now(timezone.utc)
    session.add(customer)
    session.commit()
    return {"status": "ok", "mfa_enabled": False}


@router.post("/mfa/backup-codes")
def customer_mfa_backup_codes(
    body: CustomerMfaPasswordBody,
    current: Annotated[models.Customer, Depends(security.get_current_customer)],
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> dict:
    customer = session.get(models.Customer, current.id)
    if not customer or not customer.otp_enabled or not customer.otp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("customer_mfa_not_enabled", lang),
        )
    if not security.verify_password(body.password.strip(), customer.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("incorrect_actor_password", lang),
        )
    plain_codes = otp_recovery.generate_recovery_codes()
    otp_recovery.replace_customer_recovery_codes(session, customer.id, plain_codes)
    session.commit()
    return {
        "status": "ok",
        "recovery_codes": plain_codes,
        "recovery_codes_remaining": len(plain_codes),
    }
