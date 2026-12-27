"""Platform signup congratulations mail (#658)."""

from __future__ import annotations

import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from pg_client_mixin import PgClientTestCase

from sqlmodel import select

from app import email_service
from app import models, security
from app import signup_congrats as congrats_svc
from app.language_service import SUPPORTED_LANGUAGES


def _platform_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": None,
        "provider_id": None,
        "token_version": user.token_version,
        "is_platform_operator": True,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestSignupCongratsHelpers(unittest.TestCase):
    def test_locale_fallback_english(self):
        self.assertEqual(congrats_svc.normalize_congrats_locale(None), "en")
        self.assertEqual(congrats_svc.normalize_congrats_locale(""), "en")
        self.assertEqual(congrats_svc.normalize_congrats_locale("xx"), "en")
        self.assertEqual(congrats_svc.normalize_congrats_locale("es-MX"), "es")
        self.assertEqual(congrats_svc.normalize_congrats_locale("zh"), "zh-CN")

    def test_defaults_cover_all_shipped_languages(self):
        for lang in SUPPORTED_LANGUAGES:
            tpl = congrats_svc.default_template(lang)
            self.assertTrue(tpl["subject"].strip(), lang)
            self.assertIn("{{restaurant_name}}", tpl["subject"] + tpl["body_html"], lang)
            self.assertIn("{{login_url}}", tpl["body_html"], lang)

    def test_demo_tenant_never_due(self):
        settings = models.PlatformSignupCongratsSettings(
            id=1,
            enabled=True,
            delay_days=2,
            eligible_from=datetime.now(timezone.utc) - timedelta(days=30),
        )
        tenant = models.Tenant(
            id=1,
            name="Demo",
            created_at=datetime.now(timezone.utc) - timedelta(days=10),
        )
        self.assertFalse(congrats_svc.tenant_is_due(tenant, settings_row=settings))

    def test_due_after_two_days(self):
        now = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
        settings = models.PlatformSignupCongratsSettings(
            id=1,
            enabled=True,
            delay_days=2,
            eligible_from=now - timedelta(days=10),
        )
        young = models.Tenant(
            id=42,
            name="Young",
            created_at=now - timedelta(days=1, hours=12),
        )
        ready = models.Tenant(
            id=43,
            name="Ready",
            created_at=now - timedelta(days=2, minutes=1),
        )
        self.assertFalse(congrats_svc.tenant_is_due(young, settings_row=settings, now=now))
        self.assertTrue(congrats_svc.tenant_is_due(ready, settings_row=settings, now=now))


class TestSignupCongratsDb(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.operator = models.User(
            email="platform-congrats-ops@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Ops",
            role=models.UserRole.platform_operator,
            tenant_id=None,
            provider_id=None,
            email_verified=True,
        )
        self.session.add(self.operator)

        settings = congrats_svc.get_or_create_settings(self.session)
        settings.enabled = True
        settings.delay_days = 2
        settings.cc_email = "ralf.roeber@amvara.de"
        settings.eligible_from = datetime.now(timezone.utc) - timedelta(days=20)
        self.session.add(settings)
        self.session.commit()
        self.session.refresh(self.operator)

    def _make_tenant(
        self,
        *,
        name: str,
        age_days: float,
        language: str | None = "es",
        verified: bool = True,
        owner_email: str = "congrats-owner@amvara.de",
        soft_deleted: bool = False,
    ) -> tuple[models.Tenant, models.User]:
        tenant = models.Tenant(
            name=name,
            default_language=language,
            created_at=datetime.now(timezone.utc) - timedelta(days=age_days),
        )
        if soft_deleted:
            tenant.soft_deleted_at = datetime.now(timezone.utc)
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        owner = models.User(
            email=owner_email,
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner Name",
            tenant_id=tenant.id,
            role=models.UserRole.owner,
            email_verified=verified,
        )
        self.session.add(owner)
        self.session.commit()
        self.session.refresh(owner)
        return tenant, owner

    def test_settings_api_defaults(self):
        h = _platform_headers(self.operator)
        r = self.client.get("/platform/signup-congrats/settings", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["enabled"])
        self.assertEqual(body["delay_days"], 2)
        self.assertEqual(body["cc_email"], "ralf.roeber@amvara.de")
        self.assertIn("en", body["supported_locales"])

        r = self.client.get("/platform/signup-congrats/templates", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        locales = {row["locale"] for row in r.json()}
        self.assertEqual(locales, set(SUPPORTED_LANGUAGES))

    def test_due_skip_unverified_and_young(self):
        ready, _ = self._make_tenant(
            name="Ready Congrats Cafe",
            age_days=3,
            owner_email="ready-congrats@amvara.de",
        )
        young, _ = self._make_tenant(
            name="Young Congrats Cafe",
            age_days=1,
            owner_email="young-congrats@amvara.de",
        )
        unverified, _ = self._make_tenant(
            name="Unverified Congrats Cafe",
            age_days=3,
            verified=False,
            owner_email="unverified-congrats@amvara.de",
        )
        due = set(congrats_svc.list_due_tenant_ids(self.session, limit=200))
        self.assertIn(int(ready.id), due)
        self.assertNotIn(int(young.id), due)
        self.assertNotIn(int(unverified.id), due)
        self.assertNotIn(1, due)

    def _mark_sent(self, tenant_id: int) -> None:
        claimed = congrats_svc.claim_log_row(self.session, tenant_id, "en")
        self.assertIsNotNone(claimed)
        congrats_svc.mark_log_result(self.session, tenant_id, ok=True)

    def test_default_limit_still_selects_later_due_after_oldest_sent(self):
        sent_ids: list[int] = []
        for i in range(40):
            tenant, _ = self._make_tenant(
                name=f"Sent Congrats {i}",
                age_days=15 - (i * 0.01),
                owner_email=f"sent-congrats-{i}@amvara.de",
            )
            tid = int(tenant.id)
            self._mark_sent(tid)
            sent_ids.append(tid)
        later, _ = self._make_tenant(
            name="Later Due Congrats Cafe",
            age_days=3,
            owner_email="later-due-congrats@amvara.de",
        )
        due = congrats_svc.list_due_tenant_ids(self.session)
        self.assertIn(int(later.id), due)
        for tid in sent_ids:
            self.assertNotIn(tid, due)

    def test_default_limit_still_selects_later_due_after_oldest_unverified(self):
        skipped_ids: list[int] = []
        for i in range(40):
            tenant, _ = self._make_tenant(
                name=f"Unverified Window {i}",
                age_days=15 - (i * 0.01),
                verified=False,
                owner_email=f"unverified-window-{i}@amvara.de",
            )
            skipped_ids.append(int(tenant.id))
        later, _ = self._make_tenant(
            name="Later Verified Congrats Cafe",
            age_days=3,
            owner_email="later-verified-congrats@amvara.de",
        )
        due = congrats_svc.list_due_tenant_ids(self.session)
        self.assertIn(int(later.id), due)
        for tid in skipped_ids:
            self.assertNotIn(tid, due)

    def test_default_limit_still_selects_later_due_after_oldest_backoff(self):
        skipped_ids: list[int] = []
        for i in range(40):
            tenant, _ = self._make_tenant(
                name=f"Backoff Congrats {i}",
                age_days=15 - (i * 0.01),
                owner_email=f"backoff-congrats-{i}@amvara.de",
            )
            tid = int(tenant.id)
            claimed = congrats_svc.claim_log_row(self.session, tid, "en")
            self.assertIsNotNone(claimed)
            congrats_svc.mark_log_result(
                self.session, tid, ok=False, error_message="SMTP send failed"
            )
            skipped_ids.append(tid)
        later, _ = self._make_tenant(
            name="Later After Backoff Congrats Cafe",
            age_days=3,
            owner_email="later-backoff-congrats@amvara.de",
        )
        due = congrats_svc.list_due_tenant_ids(self.session)
        self.assertIn(int(later.id), due)
        for tid in skipped_ids:
            self.assertNotIn(tid, due)

    def test_locale_fallback_and_cc_in_payload(self):
        tenant, _ = self._make_tenant(
            name="Locale Congrats Cafe",
            age_days=3,
            language="not-a-lang",
            owner_email="locale-congrats@amvara.de",
        )
        payload = congrats_svc.prepare_send_payload(self.session, int(tenant.id))
        self.assertIsNotNone(payload)
        assert payload is not None
        self.assertEqual(payload["locale"], "en")
        self.assertEqual(payload["cc_email"], "ralf.roeber@amvara.de")
        self.assertIn("Locale Congrats Cafe", payload["subject"] + payload["html"])

    def test_spanish_locale_when_supported(self):
        tenant, _ = self._make_tenant(
            name="Casa Congrats",
            age_days=3,
            language="es",
            owner_email="es-congrats@amvara.de",
        )
        payload = congrats_svc.prepare_send_payload(self.session, int(tenant.id))
        self.assertIsNotNone(payload)
        assert payload is not None
        self.assertEqual(payload["locale"], "es")
        self.assertIn("Bienvenido", payload["subject"])

    def test_no_second_send_after_success(self):
        tenant, _ = self._make_tenant(
            name="Once Congrats Cafe",
            age_days=3,
            owner_email="once-congrats@amvara.de",
        )
        tid = int(tenant.id)
        claimed = congrats_svc.claim_log_row(self.session, tid, "en")
        self.assertIsNotNone(claimed)
        congrats_svc.mark_log_result(self.session, tid, ok=True)
        self.assertTrue(congrats_svc.already_sent(self.session, tid))
        self.assertIsNone(congrats_svc.prepare_send_payload(self.session, tid))
        due = set(congrats_svc.list_due_tenant_ids(self.session, limit=200))
        self.assertNotIn(tid, due)
        again = congrats_svc.claim_log_row(self.session, tid, "en")
        self.assertIsNone(again)

    def test_failed_smtp_is_not_due_on_every_tick(self):
        tenant, _ = self._make_tenant(
            name="Retry Congrats Cafe",
            age_days=3,
            owner_email="retry-congrats@amvara.de",
        )
        tid = int(tenant.id)
        congrats_svc.claim_log_row(self.session, tid, "en")
        congrats_svc.mark_log_result(
            self.session, tid, ok=False, error_message="SMTP send failed"
        )
        self.assertFalse(congrats_svc.already_sent(self.session, tid))
        self.assertIsNone(congrats_svc.prepare_send_payload(self.session, tid))
        due = set(congrats_svc.list_due_tenant_ids(self.session, limit=200))
        self.assertNotIn(tid, due)

        row = self.session.exec(
            select(models.PlatformSignupCongratsLog).where(
                models.PlatformSignupCongratsLog.tenant_id == tid
            )
        ).first()
        self.assertIsNotNone(row)
        assert row is not None
        row.updated_at = datetime.now(timezone.utc) - congrats_svc.FAILED_RETRY_AFTER - timedelta(
            minutes=1
        )
        self.session.add(row)
        self.session.commit()
        payload = congrats_svc.prepare_send_payload(self.session, tid)
        self.assertIsNotNone(payload)
        due_later = set(congrats_svc.list_due_tenant_ids(self.session, limit=200))
        self.assertIn(tid, due_later)


class TestSignupCongratsSendEmailCc(unittest.TestCase):
    def test_cc_header_on_mime_message(self):
        captured: dict[str, str] = {}

        async def fake_send(message, cfg):
            captured["to"] = message["To"]
            captured["cc"] = message.get("Cc") or ""

        async def _run():
            with patch.object(email_service, "_aiosmtp_send", side_effect=fake_send):
                return await email_service.send_email(
                    to_email="owner-cc@amvara.de",
                    subject="Welcome",
                    html_content="<p>Hi</p>",
                    text_content="Hi",
                    cc_emails="ralf.roeber@amvara.de",
                    smtp_cfg={
                        "host": "smtp.test.local",
                        "port": 587,
                        "use_tls": True,
                        "user": "platform@amvara.de",
                        "password": "secret",
                        "from_email": "platform@amvara.de",
                        "from_name": "Satisfecho",
                    },
                )

        ok = asyncio.run(_run())
        self.assertTrue(ok)
        self.assertEqual(captured.get("to"), "owner-cc@amvara.de")
        self.assertEqual(captured.get("cc"), "ralf.roeber@amvara.de")
