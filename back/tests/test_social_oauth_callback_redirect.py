"""Meta OAuth callback must not put provider error text into Location (code-scanning:#6)."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.settings import settings
from app.social_routes import meta_oauth_callback


def test_meta_oauth_error_redirect_omits_provider_description() -> None:
    prev = settings.public_app_base_url
    settings.public_app_base_url = "https://app.test"
    try:
        resp = meta_oauth_callback(
            code=None,
            state=None,
            error="access_denied",
            error_description="https://evil.example/phish?x=1",
            session=MagicMock(),
        )
        assert resp.status_code == 302
        loc = resp.headers.get("location") or ""
        assert loc.startswith("https://app.test/settings?")
        assert "socialOAuth=error" in loc
        assert "evil.example" not in loc
        assert "reason=" not in loc
        assert "phish" not in loc
    finally:
        settings.public_app_base_url = prev
