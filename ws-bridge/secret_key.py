"""SECRET_KEY resolution for ws-bridge (#532).

Keep this module free of FastAPI/redis imports so host unit tests can import it
without the bridge image deps.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

_PLACEHOLDER_SECRET_PREFIX = "CHANGE_THIS"
_CONFIG_ENV_CANDIDATES = (
    Path("/app/config.env"),
    Path(__file__).resolve().parent.parent / "config.env",
)


def is_placeholder_secret(value: str) -> bool:
    """True when value still uses the documented CHANGE_THIS… placeholder prefix."""
    return (value or "").strip().upper().startswith(_PLACEHOLDER_SECRET_PREFIX)


def is_production() -> bool:
    return os.getenv("PRODUCTION", "").strip().lower() in {"1", "true", "yes", "on"}


def read_secret_key_from_config_env(
    candidates: tuple[Path, ...] | None = None,
) -> Optional[str]:
    """Read SECRET_KEY from mounted/shared config.env (same file as back)."""
    paths = candidates if candidates is not None else _CONFIG_ENV_CANDIDATES
    for path in paths:
        try:
            if not path.is_file():
                continue
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                raw = line.strip()
                if not raw or raw.startswith("#") or "=" not in raw:
                    continue
                key, _, val = raw.partition("=")
                if key.strip() != "SECRET_KEY":
                    continue
                val = val.strip().strip("'").strip('"')
                return val or None
        except OSError as exc:
            logger.warning("Could not read %s for SECRET_KEY: %s", path, exc)
    return None


def resolve_secret_key(
    env_value: Optional[str] = None,
    file_value: Optional[str] = None,
) -> str:
    """
    Resolve JWT SECRET_KEY so the bridge matches back when possible (#532).

    Prefer a non-placeholder env value (Compose --env-file). If env is missing or
    still a CHANGE_THIS… placeholder, prefer a non-placeholder value from mounted
    config.env so a recreate without --env-file does not silently verify with the
    wrong key. Fall back to env, then file, then the Settings-style default.
    """
    env_val = (env_value if env_value is not None else os.getenv("SECRET_KEY", "")).strip()
    file_val = (
        file_value if file_value is not None else (read_secret_key_from_config_env() or "")
    ).strip()

    if env_val and not is_placeholder_secret(env_val):
        return env_val
    if file_val and not is_placeholder_secret(file_val):
        if env_val and env_val != file_val:
            logger.warning(
                "SECRET_KEY env is a CHANGE_THIS… placeholder (or differs); "
                "using non-placeholder value from config.env so JWT matches pos-back"
            )
        return file_val
    if env_val:
        return env_val
    if file_val:
        return file_val
    return "CHANGE_THIS_IN_PRODUCTION"


def assert_secret_key_allowed(secret_key: str) -> None:
    """Refuse to boot in production with a CHANGE_THIS… JWT secret (#532 / #423)."""
    if is_production() and is_placeholder_secret(secret_key):
        logger.error(
            "PRODUCTION refuses placeholder SECRET_KEY on ws-bridge. "
            "Set the same strong SECRET_KEY as pos-back (shared --env-file config.env; "
            "deploy-amvara9.sh generates keys on virgin deploy)."
        )
        raise SystemExit(
            "Production refuses placeholder SECRET_KEY on ws-bridge. "
            "Use the same SECRET_KEY as pos-back (see config.env.example)."
        )
