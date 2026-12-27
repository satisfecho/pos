"""Redact credentials from access-log URIs and query strings (#680).

Keep this module free of FastAPI / redis imports so unit tests can run on the host.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

_TOKEN_QUERY = re.compile(r"(^|[&?])token=[^&]*", re.IGNORECASE)
_TABLE_PATH = re.compile(r"(/(?:ws/)?table/)[^/?#]+", re.IGNORECASE)
_SENSITIVE_HEADERS = frozenset({"authorization", "cookie", "x-api-key"})


def redact_query_string(query: str) -> str:
    """Replace token= values in a raw query string (with or without leading ?)."""
    if not query:
        return query
    return _TOKEN_QUERY.sub(r"\1token=REDACTED", query)


def redact_path(path: str) -> str:
    """Replace table capability tokens that appear in WebSocket paths."""
    if not path:
        return path
    return _TABLE_PATH.sub(r"\1REDACTED", path)


def redact_uri(path: str, query: str = "") -> str:
    """Return path plus optional query with credentials redacted."""
    safe_path = redact_path(path or "")
    safe_query = redact_query_string(query or "")
    if safe_query:
        return f"{safe_path}?{safe_query.lstrip('?')}"
    return safe_path


def redact_query_mapping(params: Mapping[str, Any]) -> dict[str, Any]:
    """Copy query params and replace token values."""
    out: dict[str, Any] = {}
    for key, value in params.items():
        if str(key).lower() == "token":
            out[key] = "REDACTED"
        else:
            out[key] = value
    return out


def safe_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Drop cookie / Authorization / API-key headers from log payloads."""
    return {k: v for k, v in headers.items() if k.lower() not in _SENSITIVE_HEADERS}
