"""Platform activation notification settings API (#600)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import models
from app import platform_activation as act_svc
from app.db import get_session
from app.platform_routes import _require_platform_operator

router = APIRouter()


class PlatformActivationSettingsPublic(BaseModel):
    enabled: bool = False
    notify_emails: str | None = None
    event_first_menu_item: bool = True
    event_first_table: bool = True
    event_first_qr_menu: bool = True
    event_first_order: bool = True
    event_first_staff: bool = True
    event_three_login_days: bool = True
    daily_summary_enabled: bool = False
    daily_summary_send_time: str = "08:00"
    daily_summary_last_sent_on: str | None = None
    primary_recipient: str | None = None
    updated_at: str | None = None


class PlatformActivationSettingsUpdate(BaseModel):
    enabled: bool | None = None
    notify_emails: str | None = None
    event_first_menu_item: bool | None = None
    event_first_table: bool | None = None
    event_first_qr_menu: bool | None = None
    event_first_order: bool | None = None
    event_first_staff: bool | None = None
    event_three_login_days: bool | None = None
    daily_summary_enabled: bool | None = None
    daily_summary_send_time: str | None = Field(default=None, max_length=5)


@router.get(
    "/activation-notifications/settings",
    response_model=PlatformActivationSettingsPublic,
)
def get_activation_settings(
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[models.User, Depends(_require_platform_operator)],
) -> PlatformActivationSettingsPublic:
    row = act_svc.get_or_create_settings(session)
    return PlatformActivationSettingsPublic(**act_svc.settings_public(row))


@router.put(
    "/activation-notifications/settings",
    response_model=PlatformActivationSettingsPublic,
)
def put_activation_settings(
    body: PlatformActivationSettingsUpdate,
    session: Annotated[Session, Depends(get_session)],
    _: Annotated[models.User, Depends(_require_platform_operator)],
) -> PlatformActivationSettingsPublic:
    row = act_svc.get_or_create_settings(session)
    if body.enabled is not None:
        row.enabled = bool(body.enabled)
    if body.notify_emails is not None:
        cleaned = ",".join(act_svc.parse_notify_emails(body.notify_emails))
        row.notify_emails = cleaned[:2000] if cleaned else None
    if body.event_first_menu_item is not None:
        row.event_first_menu_item = bool(body.event_first_menu_item)
    if body.event_first_table is not None:
        row.event_first_table = bool(body.event_first_table)
    if body.event_first_qr_menu is not None:
        row.event_first_qr_menu = bool(body.event_first_qr_menu)
    if body.event_first_order is not None:
        row.event_first_order = bool(body.event_first_order)
    if body.event_first_staff is not None:
        row.event_first_staff = bool(body.event_first_staff)
    if body.event_three_login_days is not None:
        row.event_three_login_days = bool(body.event_three_login_days)
    if body.daily_summary_enabled is not None:
        row.daily_summary_enabled = bool(body.daily_summary_enabled)
    if body.daily_summary_send_time is not None:
        row.daily_summary_send_time = act_svc.normalize_send_time(
            body.daily_summary_send_time
        )
    row.updated_at = datetime.now(timezone.utc)
    session.add(row)
    session.commit()
    session.refresh(row)
    return PlatformActivationSettingsPublic(**act_svc.settings_public(row))
