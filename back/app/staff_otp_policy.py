"""Tenant enforce-staff-2FA policy (#481 / #401 follow-up)."""

from __future__ import annotations

from fastapi import Request

from . import models

def normalize_request_path(path: str) -> str:
    p = (path or "").split("?")[0]
    if p.startswith("/api/"):
        p = p[4:]
    elif p == "/api":
        p = "/"
    if not p.startswith("/"):
        p = "/" + p
    return p.rstrip("/") or "/"


def path_allowed_during_otp_enrollment(path: str) -> bool:
    """Only identity + OTP setup while enrollment is required."""
    p = normalize_request_path(path)
    if p in (
        "/users/me",
        "/logout",
        "/refresh",
        "/token",
        "/health",
        "/openapi.json",
        "/docs",
        "/redoc",
    ):
        return True
    if p.startswith("/users/me/otp"):
        return True
    if p.startswith("/webauthn/"):
        return True
    if p.startswith("/token/"):
        return True
    if p.startswith("/docs/") or p.startswith("/redoc/"):
        return True
    if p.startswith("/internal/"):
        return True
    return False


def tenant_requires_staff_otp(tenant: models.Tenant | None) -> bool:
    if tenant is None:
        return False
    return bool(getattr(tenant, "require_staff_otp", False))


def user_needs_otp_enrollment(user: models.User, tenant: models.Tenant | None) -> bool:
    """True when tenant enforces 2FA and this staff user has not enabled OTP."""
    if not tenant_requires_staff_otp(tenant):
        return False
    if getattr(user, "tenant_id", None) is None:
        return False
    if getattr(user, "provider_id", None) is not None:
        return False
    if user.role == models.UserRole.platform_operator:
        return False
    return not bool(getattr(user, "otp_enabled", False) and getattr(user, "otp_secret", None))


def request_needs_otp_enrollment_block(request: Request, user: models.User, tenant: models.Tenant | None) -> bool:
    if not user_needs_otp_enrollment(user, tenant):
        return False
    return not path_allowed_during_otp_enrollment(request.url.path)
