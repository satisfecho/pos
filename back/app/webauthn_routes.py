"""WebAuthn / passkey ceremony endpoints for staff owners (#517)."""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import desc
from sqlmodel import Session, select

from . import models
from . import owner_signup as owner_signup_svc
from . import security
from . import webauthn_auth as wa
from .api_errors import api_error_payload
from .contact_validation import normalize_email_address, normalize_phone_e164
from .db import get_session
from .language_service import normalize_language_code
from .onboarding import assign_maps_url
from .rate_limits import limiter
from .saas_billing import initial_status_for_new_tenant
from .settings import settings
from .tenant_ui_modules import new_tenant_ui_modules_stored

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webauthn", tags=["WebAuthn"])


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


def _origin_or_400(request: Request, lang: str) -> tuple[str, str]:
    try:
        origin = wa.resolve_origin(request.headers.get("origin") or request.headers.get("Origin"))
        rp_id = wa.resolve_rp_id(origin)
        return origin, rp_id
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=api_error_payload("webauthn_origin_invalid", lang),
        )


def _normalize_maps_url(raw: str | None) -> str | None:
    if not raw or not str(raw).strip():
        return None
    s = str(raw).strip()
    parsed = urlparse(s)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return s


def _token_data_for_user(user: models.User) -> dict:
    is_platform = user.role == models.UserRole.platform_operator
    return {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
        "is_platform_operator": is_platform,
    }


def _set_session_cookies(response: JSONResponse, user: models.User) -> None:
    token_data = _token_data_for_user(user)
    access_token = security.create_access_token(
        data=token_data,
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )
    refresh_token = security.create_refresh_token(
        data=token_data,
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
        max_age=settings.access_token_expire_minutes * 60,
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
    )


def _record_login(session: Session, user: models.User) -> None:
    """Mirror main._record_login_event without importing main (circular)."""
    from . import inactive_tenant_housekeeping as inactive_tenant_svc
    from . import tenant_activity as tenant_activity_svc

    now = datetime.now(timezone.utc)
    user.last_login_at = now
    session.add(user)
    event = models.LoginEvent(
        user_id=user.id,
        role=user.role,
        tenant_id=user.tenant_id,
        provider_id=user.provider_id,
        login_scope="tenant",
    )
    session.add(event)
    if user.tenant_id is not None:
        tenant_activity_svc.record_activity(
            session,
            tenant_id=user.tenant_id,
            actor_user_id=user.id,
            action=tenant_activity_svc.ACTION_LOGIN_OK,
            summary="Login OK (webauthn)",
            payload={
                "scope": "tenant",
                "role": user.role.value if user.role else None,
                "email_hint": tenant_activity_svc.mask_email(user.email),
                "method": "webauthn",
            },
        )
    session.commit()
    inactive_tenant_svc.clear_inactivity_warning_on_login(session, user)


def _create_owner_tenant(
    session: Session,
    *,
    tenant_name: str,
    email: str,
    full_name: str | None,
    address: str | None,
    phone: str | None,
    maps_url: str | None,
    lang: str,
) -> models.User:
    tenant_count = session.exec(select(models.Tenant)).all()
    user_count = session.exec(select(models.User)).all()
    if len(user_count) == 0 and len(tenant_count) == 1:
        tenant = tenant_count[0]
    else:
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
    normalized_maps = _normalize_maps_url(maps_url)
    if normalized_maps:
        assign_maps_url(tenant, normalized_maps)
    session.add(tenant)
    session.commit()
    session.refresh(tenant)

    user = models.User(
        email=email,
        hashed_password=security.make_unusable_password(),
        full_name=full_name,
        tenant_id=tenant.id,
        role=models.UserRole.owner,
        email_verified=False,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _credential_row_dict(row: models.UserWebAuthnCredential) -> dict[str, Any]:
    return {
        "id": row.id,
        "friendly_name": row.friendly_name,
        "device_type": row.device_type,
        "backed_up": bool(row.backed_up),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
        "transports": wa.transports_list(row.transports),
    }


def _store_verified_credential(
    session: Session,
    *,
    user_id: int,
    verification,
    friendly_name: str | None = None,
    transports: list[str] | None = None,
    lang: str = "en",
) -> models.UserWebAuthnCredential:
    cred_id = wa.b64url(verification.credential_id)
    existing = session.exec(
        select(models.UserWebAuthnCredential).where(
            models.UserWebAuthnCredential.credential_id == cred_id
        )
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("webauthn_credential_exists", lang),
        )
    device_type = None
    try:
        device_type = str(getattr(verification.credential_device_type, "value", verification.credential_device_type))
    except Exception:
        device_type = None
    aaguid = str(verification.aaguid) if getattr(verification, "aaguid", None) else None
    row = models.UserWebAuthnCredential(
        user_id=user_id,
        credential_id=cred_id,
        public_key=wa.b64url(verification.credential_public_key),
        sign_count=int(verification.sign_count or 0),
        transports=wa.transports_json(transports),
        device_type=device_type,
        backed_up=bool(getattr(verification, "credential_backed_up", False)),
        friendly_name=(friendly_name or "").strip()[:128] or None,
        aaguid=aaguid,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def _client_transports(credential: dict | None) -> list[str] | None:
    if not credential or not isinstance(credential, dict):
        return None
    response = credential.get("response") or {}
    transports = response.get("transports") or credential.get("transports")
    if isinstance(transports, list) and transports:
        return [str(t) for t in transports]
    return None


# ---- Public config (feature detection for SPA) ----


@router.get("/config")
def webauthn_config() -> dict:
    """Whether passkeys are enabled and RP display name (no secrets)."""
    enabled = bool(getattr(settings, "webauthn_enabled", True))
    return {
        "enabled": enabled,
        "rp_name": wa.rp_name(),
    }


# ---- Owner signup with passkey ----


@router.post("/signup/options")
@limiter.limit(f"{getattr(settings, 'rate_limit_register_per_hour', 3)}/hour")
async def signup_options(
    request: Request,
    body: models.WebAuthnSignupOptionsBody,
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    if not getattr(settings, "webauthn_enabled", True):
        raise HTTPException(status_code=404, detail=api_error_payload("webauthn_disabled", lang))
    origin, rp_id = _origin_or_400(request, lang)
    try:
        email = normalize_email_address(body.email)
    except ValueError:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))
    tenant_name = (body.tenant_name or "").strip()
    if not tenant_name:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_name", lang))
    existing = session.exec(select(models.User).where(models.User.email == email)).first()
    if existing:
        raise HTTPException(
            status_code=400, detail=api_error_payload("email_already_registered", lang)
        )

    provisional_id = secrets.token_bytes(16)
    display = (body.full_name or "").strip() or email
    options_json, challenge = wa.signup_registration_options_json(
        rp_id=rp_id,
        provisional_user_id=provisional_id,
        user_name=email,
        user_display_name=display,
    )
    challenge_id = wa.store_challenge(
        {
            "type": "signup",
            "challenge_b64": wa.b64url(challenge),
            "rp_id": rp_id,
            "origin": origin,
            "email": email,
            "tenant_name": tenant_name,
            "full_name": (body.full_name or "").strip() or None,
            "address": (body.address or "").strip() or None,
            "phone": (body.phone or "").strip() or None,
            "maps_url": (body.maps_url or "").strip() or None,
            "provisional_user_id_b64": wa.b64url(provisional_id),
        }
    )
    import json as _json

    return JSONResponse(
        content={
            "challenge_id": challenge_id,
            "publicKey": _json.loads(options_json),
        }
    )


@router.post("/signup/verify")
@limiter.limit(f"{getattr(settings, 'rate_limit_register_per_hour', 3)}/hour")
async def signup_verify(
    request: Request,
    body: models.WebAuthnSignupVerifyBody,
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    if not getattr(settings, "webauthn_enabled", True):
        raise HTTPException(status_code=404, detail=api_error_payload("webauthn_disabled", lang))
    origin, rp_id = _origin_or_400(request, lang)
    stored = wa.pop_challenge(body.challenge_id)
    if not stored or stored.get("type") != "signup":
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_challenge_invalid", lang)
        )
    if stored.get("origin") != origin or stored.get("rp_id") != rp_id:
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_origin_invalid", lang)
        )
    email = stored["email"]
    existing = session.exec(select(models.User).where(models.User.email == email)).first()
    if existing:
        raise HTTPException(
            status_code=400, detail=api_error_payload("email_already_registered", lang)
        )
    try:
        verification = wa.verify_registration(
            credential=body.credential,
            expected_challenge=wa.from_b64url(stored["challenge_b64"]),
            expected_rp_id=rp_id,
            expected_origin=origin,
        )
    except Exception:
        logger.info("WebAuthn signup verification failed", exc_info=True)
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_verification_failed", lang)
        )

    user = _create_owner_tenant(
        session,
        tenant_name=stored["tenant_name"],
        email=email,
        full_name=stored.get("full_name"),
        address=stored.get("address"),
        phone=stored.get("phone"),
        maps_url=stored.get("maps_url"),
        lang=lang,
    )
    try:
        _store_verified_credential(
            session,
            user_id=user.id,
            verification=verification,
            transports=_client_transports(body.credential),
            lang=lang,
        )
    except HTTPException:
        # Roll back user if credential collide (extremely rare)
        session.delete(user)
        session.commit()
        raise

    email_sent = await owner_signup_svc.issue_and_send_owner_code(user, session, lang)
    return JSONResponse(
        content={
            "status": "created",
            "tenant_id": user.tenant_id,
            "email": email,
            "email_verified": False,
            "verification_required": True,
            "verification_email_sent": email_sent,
            "auth_method": "webauthn",
        },
        status_code=status.HTTP_201_CREATED,
    )


# ---- Login with passkey ----


@router.post("/login/options")
@limiter.limit(f"{getattr(settings, 'rate_limit_webauthn_per_15min', 20)}/15 minutes")
def login_options(
    request: Request,
    body: models.WebAuthnLoginOptionsBody,
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    if not getattr(settings, "webauthn_enabled", True):
        raise HTTPException(status_code=404, detail=api_error_payload("webauthn_disabled", lang))
    origin, rp_id = _origin_or_400(request, lang)
    try:
        email = normalize_email_address(body.email)
    except ValueError:
        raise HTTPException(status_code=400, detail=api_error_payload("invalid_email", lang))

    statement = select(models.User).where(models.User.email == email)
    if body.tenant_id is not None:
        statement = statement.where(models.User.tenant_id == body.tenant_id)
    user = session.exec(statement).first()
    # Always return options shape; empty allowCredentials if no keys (avoid enumeration timing slightly)
    creds: list[models.UserWebAuthnCredential] = []
    if user and user.tenant_id is not None and user.provider_id is None:
        creds = list(
            session.exec(
                select(models.UserWebAuthnCredential).where(
                    models.UserWebAuthnCredential.user_id == user.id
                )
            ).all()
        )
    allow_ids = [wa.from_b64url(c.credential_id) for c in creds]
    import json as _json

    options_json, challenge = wa.authentication_options_json(
        rp_id=rp_id, allow_credential_ids=allow_ids
    )
    challenge_id = wa.store_challenge(
        {
            "type": "login",
            "challenge_b64": wa.b64url(challenge),
            "rp_id": rp_id,
            "origin": origin,
            "email": email,
            "user_id": user.id if user and creds else None,
            "tenant_id": body.tenant_id,
        }
    )
    return JSONResponse(
        content={
            "challenge_id": challenge_id,
            "publicKey": _json.loads(options_json),
            "has_credentials": bool(creds),
        }
    )


@router.post("/login/verify")
@limiter.limit(f"{getattr(settings, 'rate_limit_webauthn_per_15min', 20)}/15 minutes")
def login_verify(
    request: Request,
    body: models.WebAuthnLoginVerifyBody,
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    if not getattr(settings, "webauthn_enabled", True):
        raise HTTPException(status_code=404, detail=api_error_payload("webauthn_disabled", lang))
    origin, rp_id = _origin_or_400(request, lang)
    stored = wa.pop_challenge(body.challenge_id)
    if not stored or stored.get("type") != "login":
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_challenge_invalid", lang)
        )
    if stored.get("origin") != origin or stored.get("rp_id") != rp_id:
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_origin_invalid", lang)
        )

    # Resolve credential id from client response
    raw_cred = body.credential or {}
    raw_id = raw_cred.get("rawId") or raw_cred.get("id")
    if not raw_id:
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_verification_failed", lang)
        )
    if isinstance(raw_id, str) and "-" not in raw_id[:8]:
        cred_id_b64 = raw_id.replace("+", "-").replace("/", "_").rstrip("=")
        # id is often already base64url
        try:
            wa.from_b64url(cred_id_b64)
        except Exception:
            cred_id_b64 = wa.b64url(bytes(raw_id) if not isinstance(raw_id, str) else raw_id.encode())
    else:
        try:
            cred_id_b64 = raw_id if isinstance(raw_id, str) else wa.b64url(bytes(raw_id))
        except Exception:
            raise HTTPException(
                status_code=400, detail=api_error_payload("webauthn_verification_failed", lang)
            )

    row = session.exec(
        select(models.UserWebAuthnCredential).where(
            models.UserWebAuthnCredential.credential_id == cred_id_b64
        )
    ).first()
    if not row:
        # Try alternate padding-normalized forms
        try:
            alt = wa.b64url(wa.from_b64url(str(raw_id)))
            row = session.exec(
                select(models.UserWebAuthnCredential).where(
                    models.UserWebAuthnCredential.credential_id == alt
                )
            ).first()
            if row:
                cred_id_b64 = alt
        except Exception:
            row = None
    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("webauthn_login_failed", lang),
        )

    user = session.get(models.User, row.user_id)
    if not user or user.email != stored.get("email"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("webauthn_login_failed", lang),
        )
    if body.tenant_id is not None and user.tenant_id != body.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("webauthn_login_failed", lang),
        )

    gate = owner_signup_svc.owner_email_gate_blocks_login(session, user)
    if gate:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=api_error_payload(gate, lang),
        )

    try:
        verification = wa.verify_authentication(
            credential=body.credential,
            expected_challenge=wa.from_b64url(stored["challenge_b64"]),
            expected_rp_id=rp_id,
            expected_origin=origin,
            credential_public_key=wa.from_b64url(row.public_key),
            credential_current_sign_count=int(row.sign_count or 0),
        )
    except Exception:
        logger.info("WebAuthn login verification failed", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=api_error_payload("webauthn_login_failed", lang),
        )

    row.sign_count = int(verification.new_sign_count or row.sign_count or 0)
    row.last_used_at = datetime.now(timezone.utc)
    session.add(row)
    session.commit()

    # Passkey is phishing-resistant; skip TOTP second factor for this path.
    _record_login(session, user)
    response = JSONResponse(content={"status": "success", "message": "Logged in", "auth_method": "webauthn"})
    _set_session_cookies(response, user)
    return response


# ---- Authenticated manage ----


@router.get("/credentials")
def list_credentials(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> list[dict]:
    rows = session.exec(
        select(models.UserWebAuthnCredential)
        .where(models.UserWebAuthnCredential.user_id == current_user.id)
        .order_by(desc(models.UserWebAuthnCredential.created_at))
    ).all()
    return [_credential_row_dict(r) for r in rows]


@router.post("/register/options")
@limiter.limit(f"{getattr(settings, 'rate_limit_webauthn_per_15min', 20)}/15 minutes")
def register_options(
    request: Request,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    if not getattr(settings, "webauthn_enabled", True):
        raise HTTPException(status_code=404, detail=api_error_payload("webauthn_disabled", lang))
    origin, rp_id = _origin_or_400(request, lang)
    existing = session.exec(
        select(models.UserWebAuthnCredential).where(
            models.UserWebAuthnCredential.user_id == current_user.id
        )
    ).all()
    exclude = [wa.from_b64url(c.credential_id) for c in existing]
    import json as _json

    options_json, challenge = wa.registration_options_json(
        rp_id=rp_id,
        user_id=int(current_user.id),
        user_name=current_user.email,
        user_display_name=(current_user.full_name or current_user.email),
        exclude_credential_ids=exclude,
    )
    challenge_id = wa.store_challenge(
        {
            "type": "register",
            "challenge_b64": wa.b64url(challenge),
            "rp_id": rp_id,
            "origin": origin,
            "user_id": current_user.id,
        }
    )
    return JSONResponse(
        content={"challenge_id": challenge_id, "publicKey": _json.loads(options_json)}
    )


@router.post("/register/verify")
@limiter.limit(f"{getattr(settings, 'rate_limit_webauthn_per_15min', 20)}/15 minutes")
def register_verify(
    request: Request,
    body: models.WebAuthnRegisterVerifyBody,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    if not getattr(settings, "webauthn_enabled", True):
        raise HTTPException(status_code=404, detail=api_error_payload("webauthn_disabled", lang))
    origin, rp_id = _origin_or_400(request, lang)
    stored = wa.pop_challenge(body.challenge_id)
    if (
        not stored
        or stored.get("type") != "register"
        or stored.get("user_id") != current_user.id
    ):
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_challenge_invalid", lang)
        )
    if stored.get("origin") != origin or stored.get("rp_id") != rp_id:
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_origin_invalid", lang)
        )
    try:
        verification = wa.verify_registration(
            credential=body.credential,
            expected_challenge=wa.from_b64url(stored["challenge_b64"]),
            expected_rp_id=rp_id,
            expected_origin=origin,
        )
    except Exception:
        logger.info("WebAuthn register verification failed", exc_info=True)
        raise HTTPException(
            status_code=400, detail=api_error_payload("webauthn_verification_failed", lang)
        )
    row = _store_verified_credential(
        session,
        user_id=int(current_user.id),
        verification=verification,
        friendly_name=body.friendly_name,
        transports=_client_transports(body.credential),
        lang=lang,
    )
    return JSONResponse(content={"status": "ok", "credential": _credential_row_dict(row)})


@router.delete("/credentials/{credential_id}")
def delete_credential(
    credential_id: int,
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    lang: str = Depends(_requested_language),
    session: Session = Depends(get_session),
) -> JSONResponse:
    row = session.get(models.UserWebAuthnCredential, credential_id)
    if not row or row.user_id != current_user.id:
        raise HTTPException(
            status_code=404, detail=api_error_payload("webauthn_credential_not_found", lang)
        )
    # Refuse removing the last passkey when password is unusable
    remaining = session.exec(
        select(models.UserWebAuthnCredential).where(
            models.UserWebAuthnCredential.user_id == current_user.id
        )
    ).all()
    if len(remaining) <= 1 and not security.is_password_usable(current_user.hashed_password):
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("webauthn_last_credential", lang),
        )
    session.delete(row)
    session.commit()
    return JSONResponse(content={"status": "ok"})
