"""Staff WebSocket handshake + access-log redaction (#680).

Run inside the ws-bridge container (needs FastAPI / SECRET_KEY):
  docker compose exec ws-bridge python3 /app/test_handshake_logs.py

The image copies only runtime modules. From the repo, mount or copy this file,
or run:
  docker compose exec -T ws-bridge python3 - < ws-bridge/test_handshake_logs.py
"""
from __future__ import annotations

import logging
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path

from unittest.mock import AsyncMock, patch

from jose import jwt

_APP = Path(__file__).resolve().parent
for _p in (_APP, Path("/app"), Path.cwd()):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

# Import after path setup. SECRET_KEY comes from the container environment.
import main as bridge  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402


def _staff_access_token(tenant_id: int = 1) -> str:
    payload = {
        "sub": "ws-log-redact@example.invalid",
        "tenant_id": tenant_id,
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    return jwt.encode(payload, bridge.SECRET_KEY, algorithm=bridge.ALGORITHM)


class HandshakeLogRedactTests(unittest.TestCase):
    def setUp(self) -> None:
        self.stream = StringIO()
        self.handler = logging.StreamHandler(self.stream)
        self.handler.setLevel(logging.INFO)
        logging.getLogger().addHandler(self.handler)
        logging.getLogger("uvicorn.access").addHandler(self.handler)
        logging.getLogger("uvicorn.error").addHandler(self.handler)
        self.client = TestClient(bridge.app)
        # Handshake log tests use a synthetic JWT; revocation lookup is covered elsewhere (#681).
        self._session_patch = patch.object(
            bridge,
            "backend_confirms_staff_session",
            new=AsyncMock(return_value=True),
        )
        self._session_patch.start()

    def tearDown(self) -> None:
        self._session_patch.stop()
        logging.getLogger().removeHandler(self.handler)
        logging.getLogger("uvicorn.access").removeHandler(self.handler)
        logging.getLogger("uvicorn.error").removeHandler(self.handler)
        self.client.close()

    def _assert_token_absent(self, token: str) -> None:
        logged = self.stream.getvalue()
        self.assertNotIn(token, logged)
        self.assertNotIn(f"token={token}", logged)

    def test_cookie_handshake_authenticates_without_logging_token(self) -> None:
        token = _staff_access_token()
        self.client.cookies.set("access_token", token)
        with self.client.websocket_connect("/tenant/1") as ws:
            self.assertIsNotNone(ws)
        self._assert_token_absent(token)
        self.assertIn("Successfully authenticated", self.stream.getvalue())

    def test_query_handshake_authenticates_without_logging_token(self) -> None:
        token = _staff_access_token()
        with self.client.websocket_connect(f"/tenant/1?token={token}") as ws:
            self.assertIsNotNone(ws)
        logged = self.stream.getvalue()
        self._assert_token_absent(token)
        self.assertIn("token=REDACTED", logged)
        self.assertIn("Successfully authenticated", logged)


if __name__ == "__main__":
    if not os.getenv("SECRET_KEY") and not Path("/app/config.env").exists():
        print("SECRET_KEY or config.env required", file=sys.stderr)
        sys.exit(2)
    unittest.main()
