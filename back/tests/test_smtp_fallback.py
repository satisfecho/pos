"""Global SMTP primary + optional SMTP_FALLBACK_* retry."""

import asyncio
from unittest.mock import AsyncMock, patch

from app import email_service
from app.settings import settings


def test_send_email_uses_fallback_when_primary_fails(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.primary.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "primary@test")
    monkeypatch.setattr(settings, "smtp_password", "primary-secret")
    monkeypatch.setattr(settings, "smtp_use_tls", True)
    monkeypatch.setattr(settings, "email_from", "primary@test")
    monkeypatch.setattr(settings, "email_from_name", "POS")
    monkeypatch.setattr(settings, "smtp_fallback_host", "mail.fallback.test")
    monkeypatch.setattr(settings, "smtp_fallback_port", 587)
    monkeypatch.setattr(settings, "smtp_fallback_user", "hello@fallback.test")
    monkeypatch.setattr(settings, "smtp_fallback_password", "fallback-secret")
    monkeypatch.setattr(settings, "smtp_fallback_use_tls", True)
    monkeypatch.setattr(settings, "email_fallback_from", "hello@fallback.test")

    calls: list[str] = []

    async def fake_send(message, cfg):
        calls.append(cfg["host"])
        if cfg["host"] == "smtp.primary.test":
            raise RuntimeError("primary down")

    async def _run():
        with patch.object(email_service, "_aiosmtp_send", side_effect=fake_send):
            return await email_service.send_email(
                to_email="ralf.roeber@amvara.de",
                subject="t",
                html_content="<p>x</p>",
                text_content="x",
            )

    ok = asyncio.run(_run())
    assert ok is True
    assert calls == ["smtp.primary.test", "mail.fallback.test"]


def test_send_email_skips_fallback_for_tenant_smtp(monkeypatch):
    monkeypatch.setattr(settings, "smtp_fallback_host", "mail.fallback.test")
    monkeypatch.setattr(settings, "smtp_fallback_user", "hello@fallback.test")
    monkeypatch.setattr(settings, "smtp_fallback_password", "fallback-secret")

    tenant = type(
        "T",
        (),
        {
            "smtp_host": "smtp.tenant.test",
            "smtp_port": 587,
            "smtp_use_tls": True,
            "smtp_user": "tenant@test",
            "smtp_password": "tenant-secret",
            "email_from": "tenant@test",
            "email_from_name": "Tenant",
            "name": "Tenant Co",
        },
    )()

    async def _run():
        with patch.object(
            email_service,
            "_aiosmtp_send",
            new_callable=AsyncMock,
            side_effect=RuntimeError("tenant fail"),
        ) as mock_send:
            ok = await email_service.send_email(
                to_email="ralf.roeber@amvara.de",
                subject="t",
                html_content="<p>x</p>",
                tenant=tenant,
            )
            return ok, mock_send.await_count

    ok, count = asyncio.run(_run())
    assert ok is False
    assert count == 1


def test_test_smtp_connection_reports_fallback_success(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.primary.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "primary@test")
    monkeypatch.setattr(settings, "smtp_password", "primary-secret")
    monkeypatch.setattr(settings, "email_from", "primary@test")
    monkeypatch.setattr(settings, "smtp_fallback_host", "mail.fallback.test")
    monkeypatch.setattr(settings, "smtp_fallback_port", 587)
    monkeypatch.setattr(settings, "smtp_fallback_user", "hello@fallback.test")
    monkeypatch.setattr(settings, "smtp_fallback_password", "fallback-secret")
    monkeypatch.setattr(settings, "email_fallback_from", "")

    async def fake_send(message, cfg):
        if cfg["host"] == "smtp.primary.test":
            raise RuntimeError("primary down")

    async def _run():
        with patch.object(email_service, "_aiosmtp_send", side_effect=fake_send):
            return await email_service.test_smtp_connection()

    result = asyncio.run(_run())
    assert result["success"] is True
    assert result.get("via") == "fallback"
    assert "Primary failed" in result["message"]


def test_platform_smtp_cfg_falls_back_to_global_primary(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "mail.global.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "hello@global.test")
    monkeypatch.setattr(settings, "smtp_password", "global-secret")
    monkeypatch.setattr(settings, "smtp_use_tls", True)
    monkeypatch.setattr(settings, "email_from", "hello@global.test")
    monkeypatch.setattr(settings, "email_from_name", "POS")
    monkeypatch.setattr(settings, "smtp_fallback_host", "smtp.fallback.test")
    monkeypatch.setattr(settings, "smtp_fallback_port", 587)
    monkeypatch.setattr(settings, "smtp_fallback_user", "fallback@test")
    monkeypatch.setattr(settings, "smtp_fallback_password", "fallback-secret")
    monkeypatch.setattr(settings, "smtp_fallback_use_tls", True)
    monkeypatch.setattr(settings, "email_fallback_from", "fallback@test")

    calls: list[str] = []

    async def fake_send(message, cfg):
        calls.append(cfg["host"])
        if cfg["host"] == "smtp.platform.test":
            raise RuntimeError("platform down")

    async def _run():
        with patch.object(email_service, "_aiosmtp_send", side_effect=fake_send):
            return await email_service.send_email(
                to_email="ralf.roeber@amvara.de",
                subject="t",
                html_content="<p>x</p>",
                text_content="x",
                smtp_cfg={
                    "host": "smtp.platform.test",
                    "port": 587,
                    "use_tls": True,
                    "user": "platform@test",
                    "password": "platform-secret",
                    "from_email": "platform@test",
                    "from_name": "Satisfecho",
                },
                platform_fallback=True,
            )

    ok = asyncio.run(_run())
    assert ok is True
    assert calls == ["smtp.platform.test", "mail.global.test"]


def test_explicit_smtp_cfg_skips_fallback_without_platform_flag(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "mail.global.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "hello@global.test")
    monkeypatch.setattr(settings, "smtp_password", "global-secret")
    monkeypatch.setattr(settings, "smtp_fallback_host", "smtp.fallback.test")
    monkeypatch.setattr(settings, "smtp_fallback_user", "fallback@test")
    monkeypatch.setattr(settings, "smtp_fallback_password", "fallback-secret")

    calls: list[str] = []

    async def fake_send(message, cfg):
        calls.append(cfg["host"])
        raise RuntimeError("down")

    async def _run():
        with patch.object(email_service, "_aiosmtp_send", side_effect=fake_send):
            return await email_service.send_email(
                to_email="ralf.roeber@amvara.de",
                subject="t",
                html_content="<p>x</p>",
                smtp_cfg={
                    "host": "smtp.tenant.test",
                    "port": 587,
                    "use_tls": True,
                    "user": "tenant@test",
                    "password": "tenant-secret",
                    "from_email": "tenant@test",
                    "from_name": "Tenant",
                },
            )

    ok = asyncio.run(_run())
    assert ok is False
    assert calls == ["smtp.tenant.test"]
