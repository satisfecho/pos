"""SMS marketing consent, unsubscribe, and win-back eligibility (#592)."""

from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from typing import Optional

from sqlmodel import Session, select

from . import models
from .phone_utils import normalize_phone_to_e164
from .settings import settings

DEFAULT_WIN_BACK_DAYS = 60
MIN_WIN_BACK_DAYS = 14
MAX_WIN_BACK_DAYS = 365


def clamp_win_back_days(raw: int | None) -> int:
    try:
        n = int(raw) if raw is not None else DEFAULT_WIN_BACK_DAYS
    except (TypeError, ValueError):
        n = DEFAULT_WIN_BACK_DAYS
    return max(MIN_WIN_BACK_DAYS, min(MAX_WIN_BACK_DAYS, n))


def unsubscribe_url(token: str) -> str:
    base = (settings.public_app_base_url or "").strip().rstrip("/")
    rp = (settings.root_path or "").strip().rstrip("/")
    api_base = f"{base}{rp}" if rp else base
    path = f"/public/sms-marketing/unsubscribe/{token}"
    if not api_base:
        return path
    return f"{api_base}{path}"


def upsert_opt_in(
    session: Session,
    *,
    tenant_id: int,
    phone: str,
    display_name: str | None = None,
    default_country: str = "ES",
    commit: bool = False,
) -> models.SmsMarketingContact | None:
    """Create or re-opt-in a tenant-scoped SMS marketing contact. Returns None if phone invalid."""
    e164 = normalize_phone_to_e164(phone, default_country=default_country)
    if not e164:
        return None
    row = session.exec(
        select(models.SmsMarketingContact).where(
            models.SmsMarketingContact.tenant_id == tenant_id,
            models.SmsMarketingContact.phone_e164 == e164,
        )
    ).first()
    now = datetime.now(timezone.utc)
    name = (display_name or "").strip()[:200] or None
    if row is None:
        row = models.SmsMarketingContact(
            tenant_id=tenant_id,
            phone_e164=e164,
            display_name=name,
            opted_in=True,
            unsubscribe_token=secrets.token_urlsafe(24),
            created_at=now,
            updated_at=now,
        )
        session.add(row)
    else:
        row.opted_in = True
        if name:
            row.display_name = name
        if not (row.unsubscribe_token or "").strip():
            row.unsubscribe_token = secrets.token_urlsafe(24)
        row.updated_at = now
        session.add(row)
    if commit:
        session.commit()
        session.refresh(row)
    return row


def apply_unsubscribe(session: Session, token: str) -> bool:
    tok = (token or "").strip()
    if not tok:
        return False
    row = session.exec(
        select(models.SmsMarketingContact).where(
            models.SmsMarketingContact.unsubscribe_token == tok
        )
    ).first()
    if row is None:
        return False
    row.opted_in = False
    row.updated_at = datetime.now(timezone.utc)
    session.add(row)
    session.commit()
    return True


def _as_utc_date(value: datetime | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).date()
        return value.date()
    return value


def last_visit_on(
    session: Session, *, tenant_id: int, phone_e164: str
) -> date | None:
    """Latest finished reservation date or paid/completed order paid_at for this phone."""
    phone = (phone_e164 or "").strip()
    if not phone:
        return None
    latest: date | None = None

    reservations = session.exec(
        select(models.Reservation).where(
            models.Reservation.tenant_id == tenant_id,
            models.Reservation.customer_phone == phone,
            models.Reservation.status == models.ReservationStatus.finished,
        )
    ).all()
    for r in reservations:
        d = r.reservation_date
        if d is not None and (latest is None or d > latest):
            latest = d

    orders = session.exec(
        select(models.Order).where(
            models.Order.tenant_id == tenant_id,
            models.Order.customer_phone == phone,
            models.Order.status.in_(  # type: ignore[attr-defined]
                [models.OrderStatus.paid, models.OrderStatus.completed]
            ),
        )
    ).all()
    for o in orders:
        d = _as_utc_date(
            getattr(o, "paid_at", None) or getattr(o, "created_at", None)
        )
        if d is not None and (latest is None or d > latest):
            latest = d

    return latest


def already_sent_since_visit(
    contact: models.SmsMarketingContact, last_visit: date
) -> bool:
    sent = getattr(contact, "last_win_back_sent_at", None)
    if sent is None:
        return False
    sent_day = _as_utc_date(sent)
    if sent_day is None:
        return False
    return sent_day > last_visit


def is_due_for_win_back(
    *,
    last_visit: date | None,
    win_back_days: int,
    contact: models.SmsMarketingContact,
    today: date | None = None,
) -> bool:
    if last_visit is None:
        return False
    if not bool(getattr(contact, "opted_in", False)):
        return False
    if already_sent_since_visit(contact, last_visit):
        return False
    day = today or datetime.now(timezone.utc).date()
    idle = (day - last_visit).days
    return idle >= clamp_win_back_days(win_back_days)
