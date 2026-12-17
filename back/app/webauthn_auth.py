"""WebAuthn / passkey helpers: RP config, challenge store, option builders (#517)."""

from __future__ import annotations

import json
import logging
import secrets
import threading
import time
from typing import Any
from urllib.parse import urlparse

import redis
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticatorAttachment,
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from .rate_limits import rate_limit_redis_url
from .settings import settings

logger = logging.getLogger(__name__)

_CHALLENGE_PREFIX = "webauthn:chal:"
_CHALLENGE_TTL = 300  # 5 minutes
_memory_lock = threading.Lock()
_memory: dict[str, tuple[str, float]] = {}


def challenge_ttl_seconds() -> int:
    return max(60, int(getattr(settings, "webauthn_challenge_ttl_seconds", _CHALLENGE_TTL) or _CHALLENGE_TTL))


def rp_name() -> str:
    name = (getattr(settings, "webauthn_rp_name", None) or "").strip()
    return name or "Satisfecho"


def allowed_origins() -> list[str]:
    raw = (getattr(settings, "webauthn_origins", None) or "").strip()
    if not raw:
        raw = (settings.cors_origins or "").strip()
    if raw == "*":
        # Dev-only wildcard CORS: fall back to localhost defaults for WebAuthn.
        # Include bare hosts (no port) for HAProxy on host :80.
        raw = (
            "http://localhost,http://127.0.0.1,"
            "http://localhost:4202,http://127.0.0.1:4202,"
            "http://localhost:4200,http://127.0.0.1:4200"
        )
    return [p.strip().rstrip("/") for p in raw.split(",") if p.strip() and p.strip() != "*"]


def resolve_origin(request_origin: str | None) -> str:
    """Return a allowed Origin (no trailing slash). Raise ValueError if rejected."""
    origin = (request_origin or "").strip().rstrip("/")
    if not origin:
        raise ValueError("missing_origin")
    allowed = allowed_origins()
    if origin not in allowed:
        # Case-insensitive host match for http://Localhost variants is uncommon; keep exact.
        raise ValueError("origin_not_allowed")
    return origin


def resolve_rp_id(origin: str) -> str:
    """RP ID from fixed settings or hostname of the verified origin."""
    fixed = (getattr(settings, "webauthn_rp_id", None) or "").strip()
    if fixed:
        return fixed
    host = urlparse(origin).hostname
    if not host:
        raise ValueError("invalid_origin")
    return host


def _redis() -> redis.Redis | None:
    try:
        r = redis.Redis.from_url(
            rate_limit_redis_url(),
            decode_responses=True,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
        )
        r.ping()
        return r
    except Exception as e:
        logger.warning("WebAuthn challenge Redis unavailable (using memory): %s", e)
        return None


def _mem_set(key: str, value: str, ttl: int) -> None:
    with _memory_lock:
        _memory[key] = (value, time.monotonic() + ttl)


def _mem_get(key: str) -> str | None:
    with _memory_lock:
        item = _memory.get(key)
        if not item:
            return None
        value, expires = item
        if time.monotonic() > expires:
            _memory.pop(key, None)
            return None
        return value


def _mem_delete(key: str) -> None:
    with _memory_lock:
        _memory.pop(key, None)


def store_challenge(payload: dict[str, Any]) -> str:
    """Persist ceremony state; return opaque challenge_id (not the WebAuthn challenge bytes)."""
    challenge_id = secrets.token_urlsafe(24)
    key = f"{_CHALLENGE_PREFIX}{challenge_id}"
    raw = json.dumps(payload)
    ttl = challenge_ttl_seconds()
    r = _redis()
    if r is not None:
        try:
            r.setex(key, ttl, raw)
            return challenge_id
        except Exception as e:
            logger.warning("WebAuthn challenge Redis set failed: %s", e)
    _mem_set(key, raw, ttl)
    return challenge_id


def pop_challenge(challenge_id: str) -> dict[str, Any] | None:
    """Load and consume a one-time challenge payload."""
    if not challenge_id or not str(challenge_id).strip():
        return None
    key = f"{_CHALLENGE_PREFIX}{str(challenge_id).strip()}"
    r = _redis()
    raw: str | None = None
    if r is not None:
        try:
            raw = r.get(key)
            if raw is not None:
                r.delete(key)
        except Exception as e:
            logger.warning("WebAuthn challenge Redis get failed: %s", e)
            raw = None
    if raw is None:
        raw = _mem_get(key)
        if raw is not None:
            _mem_delete(key)
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def clear_memory_challenges() -> None:
    """Test helper."""
    with _memory_lock:
        _memory.clear()


def user_handle_bytes(user_id: int) -> bytes:
    return int(user_id).to_bytes(8, "big", signed=False)


def parse_user_handle(raw: bytes | None) -> int | None:
    if not raw:
        return None
    try:
        if len(raw) == 8:
            return int.from_bytes(raw, "big", signed=False)
        # Some authenticators may return UTF-8 digit strings
        text = raw.decode("utf-8")
        if text.isdigit():
            return int(text)
    except Exception:
        return None
    return None


def registration_options_json(
    *,
    rp_id: str,
    user_id: int,
    user_name: str,
    user_display_name: str,
    exclude_credential_ids: list[bytes] | None = None,
) -> tuple[str, bytes]:
    """Return (options_json, challenge_bytes)."""
    opts = generate_registration_options(
        rp_id=rp_id,
        rp_name=rp_name(),
        user_id=user_handle_bytes(user_id),
        user_name=user_name,
        user_display_name=user_display_name or user_name,
        attestation=AttestationConveyancePreference.NONE,
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=cid) for cid in (exclude_credential_ids or [])
        ]
        or None,
    )
    return options_to_json(opts), opts.challenge


def signup_registration_options_json(
    *,
    rp_id: str,
    provisional_user_id: bytes,
    user_name: str,
    user_display_name: str,
) -> tuple[str, bytes]:
    """Registration options before the user row exists (signup ceremony)."""
    opts = generate_registration_options(
        rp_id=rp_id,
        rp_name=rp_name(),
        user_id=provisional_user_id,
        user_name=user_name,
        user_display_name=user_display_name or user_name,
        attestation=AttestationConveyancePreference.NONE,
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
    )
    return options_to_json(opts), opts.challenge


def authentication_options_json(
    *,
    rp_id: str,
    allow_credential_ids: list[bytes],
) -> tuple[str, bytes]:
    opts = generate_authentication_options(
        rp_id=rp_id,
        allow_credentials=[
            PublicKeyCredentialDescriptor(id=cid) for cid in allow_credential_ids
        ]
        or None,
        user_verification=UserVerificationRequirement.PREFERRED,
    )
    return options_to_json(opts), opts.challenge


def verify_registration(
    *,
    credential: dict | str,
    expected_challenge: bytes,
    expected_rp_id: str,
    expected_origin: str,
):
    return verify_registration_response(
        credential=credential,
        expected_challenge=expected_challenge,
        expected_rp_id=expected_rp_id,
        expected_origin=expected_origin,
        require_user_verification=False,
    )


def verify_authentication(
    *,
    credential: dict | str,
    expected_challenge: bytes,
    expected_rp_id: str,
    expected_origin: str,
    credential_public_key: bytes,
    credential_current_sign_count: int,
):
    return verify_authentication_response(
        credential=credential,
        expected_challenge=expected_challenge,
        expected_rp_id=expected_rp_id,
        expected_origin=expected_origin,
        credential_public_key=credential_public_key,
        credential_current_sign_count=credential_current_sign_count,
        require_user_verification=False,
    )


def b64url(data: bytes) -> str:
    return bytes_to_base64url(data)


def from_b64url(data: str) -> bytes:
    return base64url_to_bytes(data)


def transports_json(transports: list[str] | None) -> str | None:
    if not transports:
        return None
    return json.dumps([str(t) for t in transports])


def transports_list(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [str(x) for x in data]
    except json.JSONDecodeError:
        pass
    return None
