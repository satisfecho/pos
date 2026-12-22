"""Platform signup congratulations settings + templates API (#658)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import models
from app import signup_congrats as congrats_svc
from app.db import get_session
from app.platform_routes import _require_platform_operator

router = APIRouter()


class SignupCongratsSettingsPublic(BaseModel):
    enabled: bool = True
    delay_days: int = 2
    cc_email: str | None = None
    eligible_from: str | None = None
    updated_at: str | None = None
    supported_locales: list[str] = Field(default_factory=list)


class SignupCongratsSettingsUpdate(BaseModel):
    enabled: bool | None = None
    delay_days: int | None = Field(default=None, ge=0, le=30)
    cc_email: str | None = None


class SignupCongratsTemplatePublic(BaseModel):
    locale: str
    subject: str
    body_html: str
    is_default: bool = False


class SignupCongratsTemplateUpdate(BaseModel):
    subject: str = Field(max_length=200)
    body_html: str = Field(max_length=100_000)


class SignupCongratsLogPublic(BaseModel):
    id: int | None = None
    tenant_id: int
    locale: str
    status: str
    error_message: str | None = None
    sent_at: str | None = None
    created_at: str | None = None


@router.get(
    "/signup-congrats/settings",
    response_model=SignupCongratsSettingsPublic,
)
def get_signup_congrats_settings(
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[models.User, Depends(_require_platform_operator)],
) -> SignupCongratsSettingsPublic:
    row = congrats_svc.get_or_create_settings(session)
    return SignupCongratsSettingsPublic(**congrats_svc.settings_public(row))


@router.put(
    "/signup-congrats/settings",
    response_model=SignupCongratsSettingsPublic,
)
def put_signup_congrats_settings(
    body: SignupCongratsSettingsUpdate,
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[models.User, Depends(_require_platform_operator)],
) -> SignupCongratsSettingsPublic:
    row = congrats_svc.get_or_create_settings(session)
    if body.enabled is not None:
        row.enabled = bool(body.enabled)
    if body.delay_days is not None:
        row.delay_days = int(body.delay_days)
    if body.cc_email is not None:
        cleaned = (body.cc_email or "").strip()
        if cleaned:
            parsed = congrats_svc.parse_cc_email(cleaned)
            if not parsed:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid CC email",
                )
            row.cc_email = parsed
        else:
            row.cc_email = None
    row.updated_at = datetime.now(timezone.utc)
    session.add(row)
    session.commit()
    session.refresh(row)
    return SignupCongratsSettingsPublic(**congrats_svc.settings_public(row))


@router.get(
    "/signup-congrats/templates",
    response_model=list[SignupCongratsTemplatePublic],
)
def get_signup_congrats_templates(
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[models.User, Depends(_require_platform_operator)],
) -> list[SignupCongratsTemplatePublic]:
    return [
        SignupCongratsTemplatePublic(**row) for row in congrats_svc.list_templates(session)
    ]


@router.put(
    "/signup-congrats/templates/{locale}",
    response_model=SignupCongratsTemplatePublic,
)
def put_signup_congrats_template(
    locale: str,
    body: SignupCongratsTemplateUpdate,
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[models.User, Depends(_require_platform_operator)],
) -> SignupCongratsTemplatePublic:
    try:
        saved = congrats_svc.save_template(session, locale, body.subject, body.body_html)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Subject and body are required",
        ) from None
    return SignupCongratsTemplatePublic(**saved)


@router.post(
    "/signup-congrats/templates/{locale}/reset",
    response_model=SignupCongratsTemplatePublic,
)
def reset_signup_congrats_template(
    locale: str,
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[models.User, Depends(_require_platform_operator)],
) -> SignupCongratsTemplatePublic:
    saved = congrats_svc.reset_template(session, locale)
    return SignupCongratsTemplatePublic(**saved)


@router.get(
    "/signup-congrats/log",
    response_model=list[SignupCongratsLogPublic],
)
def get_signup_congrats_log(
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[models.User, Depends(_require_platform_operator)],
    limit: int = Query(20, ge=1, le=100),
) -> list[SignupCongratsLogPublic]:
    rows: list[dict[str, Any]] = congrats_svc.recent_log(session, limit=limit)
    return [SignupCongratsLogPublic(**row) for row in rows]
