"""Expected LAN print-agent version (keep in sync with scripts/print-agent/print_agent.py)."""

from __future__ import annotations

# Bump together with AGENT_VERSION in scripts/print-agent/print_agent.py.
EXPECTED_PRINT_AGENT_VERSION = "1.3.0"

PRINT_AGENT_UPDATE_URL = (
    "https://github.com/satisfecho/pos/blob/development/scripts/print-agent/print_agent.py"
)

PRINT_AGENT_DOCS_URL = (
    "https://github.com/satisfecho/pos/blob/development/docs/0070-hardware-printing.md"
)


def agent_version_info(reported: str | None = None) -> dict[str, object]:
    """Payload for staff UI / heartbeat: expected version and whether an update is needed."""
    current = (reported or "").strip()
    expected = EXPECTED_PRINT_AGENT_VERSION
    update_available = bool(current) and current != expected
    return {
        "expected_version": expected,
        "reported_version": current or None,
        "update_available": update_available,
        "update_url": PRINT_AGENT_UPDATE_URL,
        "docs_url": PRINT_AGENT_DOCS_URL,
    }
