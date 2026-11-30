"""Owner onboarding checklist API (#463)."""

from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestOnboardingChecklist(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Checklist Cafe 463")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("secret-463")
        self.owner = models.User(
            email="checklist-owner-463@amvara.de",
            hashed_password=pwd,
            full_name="Owner",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
        )
        self.waiter = models.User(
            email="checklist-waiter-463@amvara.de",
            hashed_password=pwd,
            full_name="Waiter",
            role=models.UserRole.waiter,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.owner)
        self.session.add(self.waiter)
        self.session.commit()
        self.session.refresh(self.owner)
        self.session.refresh(self.waiter)

    def test_waiter_forbidden(self) -> None:
        r = self.client.get(
            "/tenant/onboarding-checklist",
            headers=_bearer_headers(self.waiter),
        )
        self.assertEqual(r.status_code, 403, r.text)

    def test_checklist_reflects_tenant_state(self) -> None:
        r = self.client.get(
            "/tenant/onboarding-checklist",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertFalse(body["dismissed"])
        self.assertTrue(body["show_on_home"])
        by_id = {i["id"]: i for i in body["items"]}
        self.assertIn("smtp", by_id)
        self.assertIn("products", by_id)
        self.assertIn("payments", by_id)
        self.assertFalse(by_id["products"]["done"])
        self.assertFalse(by_id["payments"]["done"])
        self.assertTrue(by_id["products"]["critical"])
        self.assertFalse(by_id["google_review"]["critical"])

        self.session.add(
            models.Product(
                tenant_id=self.tenant.id,
                name="Espresso",
                price_cents=250,
                category="Beverages",
            )
        )
        self.tenant.cash_only_payments_ack = True
        self.tenant.public_slug = "checklist-cafe-463"
        self.tenant.public_google_review_url = "https://g.page/r/test-463"
        self.session.add(self.tenant)
        self.session.commit()

        r = self.client.get(
            "/tenant/onboarding-checklist",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(r.status_code, 200, r.text)
        by_id = {i["id"]: i for i in r.json()["items"]}
        self.assertTrue(by_id["products"]["done"])
        self.assertTrue(by_id["payments"]["done"])
        self.assertTrue(by_id["payments"]["meta"]["cash_only_ack"])
        self.assertTrue(by_id["google_review"]["done"])
        self.assertTrue(by_id["public_slug"]["done"])

    def test_dismiss_and_undismiss(self) -> None:
        r = self.client.post(
            "/users/me/onboarding-checklist/dismiss",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["dismissed"])

        r = self.client.get(
            "/tenant/onboarding-checklist",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["dismissed"])
        self.assertFalse(r.json()["show_on_home"])

        r = self.client.post(
            "/users/me/onboarding-checklist/undismiss",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()["dismissed"])

        r = self.client.get(
            "/tenant/onboarding-checklist",
            headers=_bearer_headers(self.owner),
        )
        self.assertFalse(r.json()["dismissed"])

    def test_cash_only_ack_via_settings(self) -> None:
        r = self.client.put(
            "/tenant/settings",
            headers=_bearer_headers(self.owner),
            json={"cash_only_payments_ack": True},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json().get("cash_only_payments_ack"))
        self.session.refresh(self.tenant)
        self.assertTrue(self.tenant.cash_only_payments_ack)

        r = self.client.get(
            "/tenant/onboarding-checklist",
            headers=_bearer_headers(self.owner),
        )
        payments = next(i for i in r.json()["items"] if i["id"] == "payments")
        self.assertTrue(payments["done"])
