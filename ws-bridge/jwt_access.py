"""Staff WebSocket JWT type check (#676). Keep free of FastAPI/redis imports."""
from __future__ import annotations


def payload_is_completed_staff_access(payload: dict) -> bool:
    """True for completed staff access JWTs. Legacy tokens omitted type."""
    return payload.get("type") in (None, "access")
