"""Shared successful-login audit: LoginEvent, last_login_at, tenant activity, inactivity clear.

Used by password (/token, /token/otp) and WebAuthn login/verify so both paths stay aligned.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlmodel import Session

from . import inactive_tenant_housekeeping as inactive_tenant_svc
from . import models
from . import tenant_activity as tenant_activity_svc


def login_scope_label(user: models.User, scope: str | None) -> str:
    """Resolve login_scope for LoginEvent / activity payload."""
    if scope:
        return scope
    if user.role == models.UserRole.platform_operator:
        return "platform"
    if user.provider_id is not None:
        return "provider"
    if user.role == models.UserRole.courier:
        return "courier"
    return "tenant"


def record_login_success(
    session: Session,
    user: models.User,
    *,
    scope: str | None = None,
    method: str | None = None,
) -> None:
    """Record a successful login (password or passkey) and clear inactivity warning.

    Commits the session. Optional ``method`` (e.g. ``password``, ``webauthn``) is stored
    in the tenant activity payload only; side effects stay the same for every method.
    """
    now = datetime.now(timezone.utc)
    scope_label = login_scope_label(user, scope)
    user.last_login_at = now
    session.add(user)
    event = models.LoginEvent(
        user_id=user.id,
        role=user.role,
        tenant_id=user.tenant_id,
        provider_id=user.provider_id,
        login_scope=scope_label,
    )
    session.add(event)
    if user.tenant_id is not None:
        payload: dict = {
            "scope": scope_label,
            "role": user.role.value if user.role else None,
            "email_hint": tenant_activity_svc.mask_email(user.email),
        }
        if method:
            payload["method"] = method
        tenant_activity_svc.record_activity(
            session,
            tenant_id=user.tenant_id,
            actor_user_id=user.id,
            action=tenant_activity_svc.ACTION_LOGIN_OK,
            summary=f"Login OK ({scope_label})",
            payload=payload,
        )
    session.commit()
    inactive_tenant_svc.clear_inactivity_warning_on_login(session, user)
    if user.tenant_id is not None:
        from . import platform_activation as platform_activation_svc

        platform_activation_svc.claim_activation_event_best_effort(
            user.tenant_id, platform_activation_svc.EVENT_THREE_LOGIN_DAYS
        )
