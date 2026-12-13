"""Tenant-scoped Idempotency-Key ledger for reservation creates (#572)."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from sqlmodel import Session, select

from app import models

# Same length band as offline cash orders (#319).
IDEMPOTENCY_KEY_MIN_LEN = 8
IDEMPOTENCY_KEY_MAX_LEN = 64
_KEY_RE = re.compile(r"^[A-Za-z0-9._\-]+$")


def normalize_idempotency_key(raw: str | None) -> str | None:
    """Return stripped key, empty string if invalid length/charset, None if absent."""
    if raw is None:
        return None
    key = str(raw).strip()
    if not key:
        return None
    if (
        len(key) < IDEMPOTENCY_KEY_MIN_LEN
        or len(key) > IDEMPOTENCY_KEY_MAX_LEN
        or not _KEY_RE.match(key)
    ):
        return ""
    return key


def reservation_create_request_hash(
    *,
    tenant_id: int,
    customer_name: str,
    customer_phone: str,
    customer_email: str | None,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    client_notes: str | None,
    customer_notes: str | None,
    service_type: str | None,
    seating_preference: str | None,
    allergies_has: bool | None,
    allergies_detail: str | None,
    preferred_floor_id: int | None,
    guest_birthday_month: int | None,
    guest_birthday_day: int | None,
    guest_birthday_marketing_consent: bool | None,
    sms_marketing_consent: bool | None = None,
) -> str:
    """Stable SHA-256 of material booking fields (excludes client fingerprint / UA)."""
    payload: dict[str, Any] = {
        "tenant_id": tenant_id,
        "customer_name": (customer_name or "").strip(),
        "customer_phone": (customer_phone or "").strip(),
        "customer_email": (customer_email or "").strip().lower() or None,
        "reservation_date": (reservation_date or "").strip(),
        "reservation_time": (reservation_time or "").strip()[:5],  # HH:MM
        "party_size": int(party_size),
        "client_notes": (client_notes or "").strip() or None,
        "customer_notes": (customer_notes or "").strip() or None,
        "service_type": (service_type or "").strip() or None,
        "seating_preference": (seating_preference or "").strip() or None,
        "allergies_has": allergies_has,
        "allergies_detail": (allergies_detail or "").strip() or None,
        "preferred_floor_id": preferred_floor_id,
        "guest_birthday_month": guest_birthday_month,
        "guest_birthday_day": guest_birthday_day,
        "guest_birthday_marketing_consent": bool(guest_birthday_marketing_consent)
        if guest_birthday_marketing_consent is not None
        else None,
        "sms_marketing_consent": bool(sms_marketing_consent)
        if sms_marketing_consent is not None
        else None,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def find_reservation_idempotency(
    session: Session,
    *,
    tenant_id: int,
    idempotency_key: str,
) -> models.ReservationCreateIdempotency | None:
    return session.exec(
        select(models.ReservationCreateIdempotency).where(
            models.ReservationCreateIdempotency.tenant_id == tenant_id,
            models.ReservationCreateIdempotency.idempotency_key == idempotency_key,
        )
    ).first()


def get_replay_reservation(
    session: Session,
    *,
    tenant_id: int,
    ledger: models.ReservationCreateIdempotency,
) -> models.Reservation | None:
    reservation = session.get(models.Reservation, ledger.reservation_id)
    if reservation is None or reservation.tenant_id != tenant_id:
        return None
    return reservation
