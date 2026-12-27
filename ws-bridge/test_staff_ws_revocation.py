"""Staff WebSocket handshake rejects revoked sessions (#681).

Run inside the ws-bridge container (needs FastAPI / SECRET_KEY):
  docker compose exec -T ws-bridge python3 - < ws-bridge/test_staff_ws_revocation.py
"""
from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

from jose import jwt
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

_APP = Path(__file__).resolve().parent
for _p in (_APP, Path("/app"), Path.cwd()):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import main as bridge  # noqa: E402


def _staff_token(*, token_type: str | None = "access", tenant_id: int = 1) -> str:
    payload = {
        "sub": "ws-revocation-check@amvara.de",
        "tenant_id": tenant_id,
        "token_version": 0,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    if token_type is not None:
        payload["type"] = token_type
    return jwt.encode(payload, bridge.SECRET_KEY, algorithm=bridge.ALGORITHM)


class StaffWsRevocationHandshakeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(bridge.app)

    def tearDown(self) -> None:
        self.client.close()

    def test_current_session_opens_tenant_socket(self) -> None:
        token = _staff_token()
        self.client.cookies.set("access_token", token)
        with patch.object(
            bridge, "backend_confirms_staff_session", new=AsyncMock(return_value=True)
        ):
            with self.client.websocket_connect("/tenant/1") as ws:
                self.assertIsNotNone(ws)

    def test_revoked_session_cannot_open_tenant_socket(self) -> None:
        token = _staff_token()
        self.client.cookies.set("access_token", token)
        with patch.object(
            bridge, "backend_confirms_staff_session", new=AsyncMock(return_value=False)
        ):
            with self.assertRaises(WebSocketDisconnect) as ctx:
                with self.client.websocket_connect("/tenant/1") as ws:
                    ws.receive_text()
            self.assertEqual(ctx.exception.code, 1008)

    def test_otp_pending_still_rejected_without_backend_ok(self) -> None:
        token = _staff_token(token_type="otp_pending")
        self.client.cookies.set("access_token", token)
        confirm = AsyncMock(return_value=True)
        with patch.object(bridge, "backend_confirms_staff_session", new=confirm):
            with self.assertRaises(WebSocketDisconnect) as ctx:
                with self.client.websocket_connect("/tenant/1") as ws:
                    ws.receive_text()
            self.assertEqual(ctx.exception.code, 1008)
        confirm.assert_not_called()


if __name__ == "__main__":
    if not os.getenv("SECRET_KEY") and not Path("/app/config.env").exists():
        print("SECRET_KEY or config.env required", file=sys.stderr)
        sys.exit(2)
    unittest.main()
