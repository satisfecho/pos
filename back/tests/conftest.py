"""Pytest bootstrap for backend tests.

Set RATE_LIMIT_ENABLED before any app import so SlowAPI's Limiter is created
disabled. PgClientTestCase also sets this for direct `python path/to/test.py`
runs; this file covers full-suite collection order.
"""

from __future__ import annotations

import os

os.environ["RATE_LIMIT_ENABLED"] = "false"
