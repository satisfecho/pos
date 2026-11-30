"""Post-visit thank-you email (#462): content, review CTA, skip paths."""
import asyncio
import os
import sys
import unittest
from datetime import date, time, datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

_back_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _back_dir not in sys.path:
    sys.path.insert(0, _back_dir)
_repo_root = os.path.dirname(_back_dir)
if _repo_root and os.path.basename(_back_dir) == "back" and _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

try:
    from back.app import email_service, models
    from back.app import main as app_main
except ImportError:
    from app import email_service, models
    from app import main as app_main


class TestPostVisitThankYouEmail(unittest.TestCase):
    def test_thank_you_includes_feedback_and_optional_review(self):
        tenant = models.Tenant(
            id=1,
            name="Demo Bistro",
            public_google_review_url="https://search.google.com/local/writereview?placeid=abc",
        )
        feedback = "https://app.test/feedback/1?token=tok123"

        async def _run():
            with patch.object(email_service, "send_email", new_callable=AsyncMock) as m:
                m.return_value = True
                await email_service.send_post_visit_thank_you(
                    to_email="guest@test.local",
                    customer_name="Pat",
                    tenant=tenant,
                    feedback_url=feedback,
                    google_review_url=tenant.public_google_review_url,
                    smtp_tenant=None,
                )
            return m

        m = asyncio.run(_run())
        self.assertTrue(m.called)
        _args, _kwargs = m.call_args
        html_content = _args[2]
        text_content = _args[3]
        self.assertIn(feedback, html_content)
        self.assertIn(feedback, text_content)
        self.assertIn("Share your feedback", html_content)
        self.assertIn(tenant.public_google_review_url, html_content)
        self.assertIn("Leave a Google review", html_content)
        self.assertIn("Thank you for visiting Demo Bistro", _args[1])

    def test_thank_you_omits_review_when_url_empty(self):
        tenant = models.Tenant(id=1, name="Demo Bistro", public_google_review_url=None)
        feedback = "https://app.test/feedback/1"

        async def _run():
            with patch.object(email_service, "send_email", new_callable=AsyncMock) as m:
                m.return_value = True
                await email_service.send_post_visit_thank_you(
                    to_email="guest@test.local",
                    customer_name="Pat",
                    tenant=tenant,
                    feedback_url=feedback,
                    google_review_url=None,
                )
            return m

        m = asyncio.run(_run())
        _args, _kwargs = m.call_args
        html_content = _args[2]
        self.assertIn(feedback, html_content)
        self.assertNotIn("Leave a Google review", html_content)
        self.assertNotIn("writereview", html_content)

    def test_background_skips_when_setting_off(self):
        tenant = models.Tenant(id=7, name="Off", post_visit_thank_you_email_enabled=False)
        reservation = models.Reservation(
            id=42,
            tenant_id=7,
            customer_name="Pat",
            customer_phone="+34600000000",
            customer_email="guest@test.local",
            reservation_date=date(2026, 11, 30),
            reservation_time=time(20, 0),
            party_size=2,
            status=models.ReservationStatus.finished,
        )
        session = MagicMock()
        session.__enter__ = MagicMock(return_value=session)
        session.__exit__ = MagicMock(return_value=False)
        session.get = MagicMock(side_effect=lambda model, pk: tenant if model is models.Tenant else reservation)

        with (
            patch.object(app_main, "Session", return_value=session),
            patch.object(app_main, "engine"),
            patch.object(email_service, "send_post_visit_thank_you", new_callable=AsyncMock) as send_mock,
        ):
            app_main._send_post_visit_thank_you_background(7, 42)
            send_mock.assert_not_called()

    def test_background_skips_when_already_sent(self):
        tenant = models.Tenant(id=7, name="On", post_visit_thank_you_email_enabled=True)
        reservation = models.Reservation(
            id=42,
            tenant_id=7,
            customer_name="Pat",
            customer_phone="+34600000000",
            customer_email="guest@test.local",
            reservation_date=date(2026, 11, 30),
            reservation_time=time(20, 0),
            party_size=2,
            status=models.ReservationStatus.finished,
            thank_you_email_sent_at=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
        )
        session = MagicMock()
        session.__enter__ = MagicMock(return_value=session)
        session.__exit__ = MagicMock(return_value=False)
        session.get = MagicMock(side_effect=lambda model, pk: tenant if model is models.Tenant else reservation)

        with (
            patch.object(app_main, "Session", return_value=session),
            patch.object(app_main, "engine"),
            patch.object(email_service, "send_post_visit_thank_you", new_callable=AsyncMock) as send_mock,
        ):
            app_main._send_post_visit_thank_you_background(7, 42)
            send_mock.assert_not_called()

    def test_background_skips_without_smtp(self):
        tenant = models.Tenant(
            id=7,
            name="NoSmtp",
            post_visit_thank_you_email_enabled=True,
            smtp_user=None,
            smtp_password=None,
        )
        reservation = models.Reservation(
            id=42,
            tenant_id=7,
            customer_name="Pat",
            customer_phone="+34600000000",
            customer_email="guest@test.local",
            reservation_date=date(2026, 11, 30),
            reservation_time=time(20, 0),
            party_size=2,
            status=models.ReservationStatus.finished,
            token="abc",
        )
        session = MagicMock()
        session.__enter__ = MagicMock(return_value=session)
        session.__exit__ = MagicMock(return_value=False)
        session.get = MagicMock(side_effect=lambda model, pk: tenant if model is models.Tenant else reservation)

        with (
            patch.object(app_main, "Session", return_value=session),
            patch.object(app_main, "engine"),
            patch.object(app_main.settings, "smtp_user", None),
            patch.object(app_main.settings, "smtp_password", None),
            patch.object(email_service, "send_post_visit_thank_you", new_callable=AsyncMock) as send_mock,
        ):
            app_main._send_post_visit_thank_you_background(7, 42)
            send_mock.assert_not_called()

    def test_background_sets_sent_at_after_success(self):
        tenant = models.Tenant(
            id=7,
            name="Ok",
            post_visit_thank_you_email_enabled=True,
            smtp_user="smtp@test.local",
            smtp_password="secret",
            public_google_review_url="https://g.page/r/demo/review",
        )
        reservation = models.Reservation(
            id=42,
            tenant_id=7,
            customer_name="Pat",
            customer_phone="+34600000000",
            customer_email="guest@test.local",
            reservation_date=date(2026, 11, 30),
            reservation_time=time(20, 0),
            party_size=2,
            status=models.ReservationStatus.finished,
            token="tok",
        )
        session = MagicMock()
        session.__enter__ = MagicMock(return_value=session)
        session.__exit__ = MagicMock(return_value=False)
        session.get = MagicMock(side_effect=lambda model, pk: tenant if model is models.Tenant else reservation)

        with (
            patch.object(app_main, "Session", return_value=session),
            patch.object(app_main, "engine"),
            patch.object(app_main.settings, "public_app_base_url", "https://app.test"),
            patch.object(email_service, "send_post_visit_thank_you", new_callable=AsyncMock) as send_mock,
        ):
            send_mock.return_value = True
            app_main._send_post_visit_thank_you_background(7, 42)
            send_mock.assert_called_once()
            kwargs = send_mock.call_args.kwargs
            self.assertEqual(kwargs["feedback_url"], "https://app.test/feedback/7?token=tok")
            self.assertEqual(kwargs["google_review_url"], "https://g.page/r/demo/review")
            self.assertIsNotNone(reservation.thank_you_email_sent_at)
            session.commit.assert_called()


if __name__ == "__main__":
    unittest.main()
