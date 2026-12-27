from datetime import datetime, timedelta, timezone
from contextvars import ContextVar
from typing import Annotated
from uuid import uuid4

import bcrypt
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from fastapi.security.utils import get_authorization_scheme_param
from jose import JWTError, jwt
from sqlmodel import Session, select
from starlette.responses import Response

from .db import get_session
from .models import User, Tenant, UserRole, Provider, Customer, RefreshTokenFamily
from .settings import settings

# Context variable to store the current tenant_id for the request
_tenant_id_ctx = ContextVar("tenant_id", default=None)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)


def get_rate_limit_user_key(request: Request) -> str | None:
    """
    Return a stable per-user key from JWT (for rate limiting). No DB lookup.
    Returns None if no valid token; caller should fall back to IP key.
    """
    token = request.cookies.get("access_token")
    if not token and request.headers.get("authorization"):
        scheme, _, param = get_authorization_scheme_param(
            request.headers.get("authorization", "")
        )
        if scheme and scheme.lower() == "bearer":
            token = param
    if not token:
        return None
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
        sub = payload.get("sub") or ""
        tid = payload.get("tenant_id")
        pid = payload.get("provider_id")
        if payload.get("is_platform_operator"):
            return f"u:platform:{sub}"
        if tid is not None:
            return f"u:{tid}:{sub}"
        if pid is not None:
            return f"u:p{pid}:{sub}"
    except JWTError:
        pass
    return None


def get_tenant_id() -> int | None:
    return _tenant_id_ctx.get()


def set_tenant_id(tenant_id: int) -> None:
    _tenant_id_ctx.set(tenant_id)


# Passkey-only accounts (#517): stored hash never matches a typed password.
UNUSABLE_PASSWORD_PREFIX = "!webauthn!"


def make_unusable_password() -> str:
    """Return a sentinel hash for accounts that authenticate via passkey only."""
    import secrets

    return f"{UNUSABLE_PASSWORD_PREFIX}{secrets.token_hex(24)}"


def is_password_usable(hashed_password: str | None) -> bool:
    if not hashed_password:
        return False
    return not str(hashed_password).startswith(UNUSABLE_PASSWORD_PREFIX)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not is_password_usable(hashed_password):
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except (ValueError, TypeError):
        return False


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# Completed staff/platform/provider/courier sessions. Legacy cookies omitted type.
ACCESS_TOKEN_TYPE = "access"


def payload_is_completed_staff_access(payload: dict) -> bool:
    """True when the JWT is a completed staff access token, not a pending or other type."""
    token_type = payload.get("type")
    return token_type in (None, ACCESS_TOKEN_TYPE)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    # Keep caller-set types (e.g. customer). Staff sessions get an explicit access type.
    if "type" not in to_encode:
        to_encode["type"] = ACCESS_TOKEN_TYPE
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
    return encoded_jwt


def create_otp_pending_token(data: dict) -> str:
    """Create a short-lived token for OTP step (password already verified). Expires in 5 minutes."""
    to_encode = data.copy()
    to_encode.update({"exp": datetime.now(timezone.utc) + timedelta(minutes=5), "type": "otp_pending"})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


def create_customer_otp_pending_token(data: dict) -> str:
    """Short-lived JWT after customer password check; not a session cookie (#583)."""
    to_encode = data.copy()
    to_encode.update(
        {
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "type": "customer_otp_pending",
        }
    )
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


def create_refresh_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """
    Create a refresh token with longer expiry and 'refresh' type.
    Uses separate secret key for additional security.
    Callers that persist a family should pass family_id and jti (see issue_refresh_token).
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(
        to_encode, settings.refresh_secret_key, algorithm=settings.algorithm
    )
    return encoded_jwt


def set_access_cookie(response: Response, access_token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
        max_age=settings.access_token_expire_minutes * 60,
    )


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
    )


def _refresh_credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid refresh token",
    )


def _refresh_expires_delta() -> timedelta:
    return timedelta(days=settings.refresh_token_expire_days)


def issue_refresh_token(session: Session, user: User, token_data: dict) -> str:
    """Mint a new refresh family for this login and return the JWT (do not log it)."""
    family_id = str(uuid4())
    jti = str(uuid4())
    expires_delta = _refresh_expires_delta()
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {
        "sub": token_data.get("sub", user.email),
        "tenant_id": token_data.get("tenant_id", user.tenant_id),
        "provider_id": token_data.get("provider_id", getattr(user, "provider_id", None)),
        "token_version": token_data.get("token_version", user.token_version),
        "is_platform_operator": token_data.get(
            "is_platform_operator", user.role == UserRole.platform_operator
        ),
        "family_id": family_id,
        "jti": jti,
    }
    raw = create_refresh_token(payload, expires_delta=expires_delta)
    now = datetime.now(timezone.utc)
    session.add(
        RefreshTokenFamily(
            id=family_id,
            user_id=user.id,
            current_jti=jti,
            expires_at=expire,
            created_at=now,
            updated_at=now,
        )
    )
    session.commit()
    return raw


def revoke_all_refresh_families(session: Session, user_id: int | None) -> None:
    """Mark every live family for the user as revoked (password change / global kill)."""
    if user_id is None:
        return
    now = datetime.now(timezone.utc)
    rows = session.exec(
        select(RefreshTokenFamily).where(
            RefreshTokenFamily.user_id == user_id,
            RefreshTokenFamily.revoked_at.is_(None),
        )
    ).all()
    for row in rows:
        row.revoked_at = now
        row.updated_at = now
        session.add(row)


def revoke_refresh_family_from_raw(session: Session, refresh_token: str | None) -> None:
    """Logout: revoke the family in the cookie. Ignores invalid JWT. Does not log the token."""
    if not refresh_token:
        return
    try:
        payload = jwt.decode(
            refresh_token, settings.refresh_secret_key, algorithms=[settings.algorithm]
        )
    except JWTError:
        return
    family_id = payload.get("family_id")
    if not family_id:
        return
    family = session.get(RefreshTokenFamily, family_id)
    if family is None or family.revoked_at is not None:
        return
    now = datetime.now(timezone.utc)
    family.revoked_at = now
    family.updated_at = now
    session.add(family)
    session.commit()


def _revoke_family(session: Session, family: RefreshTokenFamily) -> None:
    now = datetime.now(timezone.utc)
    family.revoked_at = now
    family.updated_at = now
    session.add(family)
    session.commit()


def rotate_refresh_token(session: Session, refresh_token: str) -> tuple[User, str]:
    """
    Validate the presented refresh JWT, rotate to a new jti in the same family,
    and return (user, new_raw_jwt). Reuse of a spent jti revokes the family.
    """
    credentials_exception = _refresh_credentials_exception()
    if not refresh_token:
        raise credentials_exception
    try:
        payload = jwt.decode(
            refresh_token, settings.refresh_secret_key, algorithms=[settings.algorithm]
        )
    except JWTError:
        raise credentials_exception
    if payload.get("type") != "refresh":
        raise credentials_exception
    user = _user_from_payload(session, payload)
    if user is None:
        raise credentials_exception

    family_id = payload.get("family_id")
    jti = payload.get("jti")
    token_data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
        "is_platform_operator": user.role == UserRole.platform_operator,
    }
    if not family_id or not jti:
        return user, issue_refresh_token(session, user, token_data)

    family = session.get(RefreshTokenFamily, family_id)
    now = datetime.now(timezone.utc)
    if family is None or family.user_id != user.id:
        raise credentials_exception
    if family.revoked_at is not None:
        raise credentials_exception
    expires_at = family.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        _revoke_family(session, family)
        raise credentials_exception
    if family.current_jti != jti:
        _revoke_family(session, family)
        raise credentials_exception

    new_jti = str(uuid4())
    expires_delta = _refresh_expires_delta()
    expire = now + expires_delta
    family.current_jti = new_jti
    family.expires_at = expire
    family.updated_at = now
    session.add(family)
    session.commit()
    raw = create_refresh_token(
        {**token_data, "family_id": family_id, "jti": new_jti},
        expires_delta=expires_delta,
    )
    return user, raw


async def get_token_from_cookie(
    request: Request,
    token: Annotated[str | None, Depends(oauth2_scheme)]
) -> str:
    """
    Get token from cookie (primary) or Authorization header (fallback).
    """
    # Try getting from cookie first
    cookie_token = request.cookies.get("access_token")
    if cookie_token:
        return cookie_token
        
    # Fallback to Authorization header (Bearer token)
    if token:
        return token
        
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
    )


async def get_optional_token(
    request: Request,
    token: Annotated[str | None, Depends(oauth2_scheme)]
) -> str | None:
    """Return access token from cookie or header, or None if not present."""
    cookie_token = request.cookies.get("access_token")
    if cookie_token:
        return cookie_token
    return token


def _user_from_payload(session: Session, payload: dict) -> User | None:
    """Look up user from JWT payload (tenant_id or provider_id). Returns None if invalid."""
    email: str = payload.get("sub")
    tenant_id = payload.get("tenant_id")  # None for provider users
    provider_id = payload.get("provider_id")
    token_version: int = payload.get("token_version", 0)
    if email is None:
        return None
    if tenant_id is not None:
        set_tenant_id(tenant_id)
        statement = select(User).where(User.email == email).where(User.tenant_id == tenant_id)
    elif provider_id is not None:
        statement = select(User).where(User.email == email).where(User.provider_id == provider_id)
    elif payload.get("is_platform_operator"):
        statement = (
            select(User)
            .where(User.email == email)
            .where(User.role == UserRole.platform_operator)
            .where(User.tenant_id.is_(None))
            .where(User.provider_id.is_(None))
        )
    else:
        return None
    user = session.exec(statement).first()
    if user is None or user.token_version != token_version:
        return None
    return user


def staff_user_for_tenant_websocket(session: Session, token: str) -> User | None:
    """Return the staff user if this JWT may open `/ws/tenant/{id}` (#681).

    Same completed-access type and `token_version` checks as HTTP `get_current_user`.
    Missing users and version-mismatched tokens are rejected. Tenant id is required.
    """
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError:
        return None
    if not payload_is_completed_staff_access(payload):
        return None
    tenant_id = payload.get("tenant_id")
    if tenant_id is None:
        return None
    user = _user_from_payload(session, payload)
    if user is None or user.tenant_id != tenant_id:
        return None
    return user


async def get_current_user_optional(
    token: Annotated[str | None, Depends(get_optional_token)],
    session: Annotated[Session, Depends(get_session)],
) -> User | None:
    """Return current user if authenticated, else None. Use for endpoints that support both auth and anonymous."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        if not payload_is_completed_staff_access(payload):
            return None
        return _user_from_payload(session, payload)
    except JWTError:
        return None


async def get_current_user(
    request: Request,
    token: Annotated[str, Depends(get_token_from_cookie)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        if not payload_is_completed_staff_access(payload):
            raise credentials_exception
        user = _user_from_payload(session, payload)
        if user is None:
            raise credentials_exception
        # Tenant enforce 2FA (#481): block non-OTP paths until enrolled
        from . import staff_otp_policy as staff_otp_policy_svc
        from .api_errors import api_error_payload

        tenant = (
            session.get(Tenant, user.tenant_id) if user.tenant_id is not None else None
        )
        if staff_otp_policy_svc.request_needs_otp_enrollment_block(
            request, user, tenant
        ):
            lang = (request.headers.get("accept-language") or "en").split(",")[0][:5] or "en"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=api_error_payload("otp_enrollment_required", lang),
            )
        return user
    except JWTError:
        raise credentials_exception


def decode_otp_pending_token(token: str) -> dict:
    """Decode and validate OTP-pending token; return payload. Raises JWTError if invalid or not type otp_pending."""
    payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    if payload.get("type") != "otp_pending":
        raise JWTError("Invalid token type")
    return payload


def decode_customer_otp_pending_token(token: str) -> dict:
    """Decode customer MFA pending token. Distinct from staff otp_pending (#583)."""
    payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    if payload.get("type") != "customer_otp_pending":
        raise JWTError("Invalid token type")
    return payload


def validate_refresh_token(refresh_token: str, session: Session) -> User:
    """
    Validate a refresh token and return the associated user.
    Raises HTTPException if token is invalid, expired, or revoked.
    Does not rotate; POST /refresh uses rotate_refresh_token.
    """
    credentials_exception = _refresh_credentials_exception()
    if not refresh_token:
        raise credentials_exception
    try:
        payload = jwt.decode(
            refresh_token, settings.refresh_secret_key, algorithms=[settings.algorithm]
        )
        if payload.get("type") != "refresh":
            raise credentials_exception
        user = _user_from_payload(session, payload)
        if user is None:
            raise credentials_exception
        family_id = payload.get("family_id")
        jti = payload.get("jti")
        if family_id and jti:
            family = session.get(RefreshTokenFamily, family_id)
            if (
                family is None
                or family.user_id != user.id
                or family.revoked_at is not None
                or family.current_jti != jti
            ):
                raise credentials_exception
        return user
    except JWTError:
        raise credentials_exception


async def get_current_provider_user(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> tuple[User, Provider]:
    """Require that the current user is a provider; return (user, provider)."""
    if current_user.provider_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Provider account required",
        )
    provider = session.get(Provider, current_user.provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    return (current_user, provider)


async def get_current_courier_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Require that the current user is a tenant-scoped courier."""
    if current_user.role != UserRole.courier or current_user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Courier account required",
        )
    return current_user


async def get_current_platform_operator(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Require that the current user is a platform operator (no tenant or provider)."""
    if (
        current_user.role != UserRole.platform_operator
        or current_user.tenant_id is not None
        or current_user.provider_id is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform operator account required",
        )
    return current_user


CUSTOMER_ACCESS_COOKIE = "customer_access_token"


async def get_customer_token(
    request: Request,
    token: Annotated[str | None, Depends(oauth2_scheme)],
) -> str:
    """Customer JWT from dedicated cookie (primary) or Bearer header (fallback)."""
    cookie_token = request.cookies.get(CUSTOMER_ACCESS_COOKIE)
    if cookie_token:
        return cookie_token
    if token:
        return token
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
    )


async def get_optional_customer_token(
    request: Request,
    token: Annotated[str | None, Depends(oauth2_scheme)],
) -> str | None:
    cookie_token = request.cookies.get(CUSTOMER_ACCESS_COOKIE)
    if cookie_token:
        return cookie_token
    return token


def _customer_from_payload(session: Session, payload: dict) -> Customer | None:
    if payload.get("type") != "customer":
        return None
    email = payload.get("sub")
    customer_id = payload.get("customer_id")
    token_version: int = payload.get("token_version", 0)
    if email is None or customer_id is None:
        return None
    customer = session.get(Customer, customer_id)
    if (
        customer is None
        or customer.email != email
        or customer.token_version != token_version
    ):
        return None
    return customer


async def get_current_customer(
    token: Annotated[str, Depends(get_customer_token)],
    session: Annotated[Session, Depends(get_session)],
) -> Customer:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        customer = _customer_from_payload(session, payload)
        if customer is None:
            raise credentials_exception
        return customer
    except JWTError:
        raise credentials_exception


async def get_current_customer_optional(
    token: Annotated[str | None, Depends(get_optional_customer_token)],
    session: Annotated[Session, Depends(get_session)],
) -> Customer | None:
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        return _customer_from_payload(session, payload)
    except JWTError:
        return None
