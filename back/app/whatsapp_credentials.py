"""Encrypt Twilio WhatsApp auth tokens at rest (Fernet, key from SECRET_KEY)."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.settings import settings


def _whatsapp_fernet() -> Fernet:
    key = base64.urlsafe_b64encode(
        hashlib.sha256((settings.secret_key + ":whatsapp_twilio_fernet_v1").encode()).digest()
    )
    return Fernet(key)


def encrypt_whatsapp_auth_token(token: str | None) -> str | None:
    plain = (token or "").strip()
    if not plain:
        return None
    return _whatsapp_fernet().encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_whatsapp_auth_token(stored: str | None) -> str | None:
    if not stored or not stored.strip():
        return None
    try:
        return _whatsapp_fernet().decrypt(stored.strip().encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeError):
        return None
