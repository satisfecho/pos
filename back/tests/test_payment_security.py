import hashlib
import hmac
import json
import time
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from pg_client_mixin import PgClientTestCase
from stripe import StripeObject
import stripe

from app import models
from app.guest_payment_webhooks import verify_revolut_webhook_signature
from app.main import _stripe_metadata_get


def _stripe_metadata(**kwargs) -> StripeObject:
    """Real StripeObject metadata (no .get) — regression guard for #427."""
    return StripeObject.construct_from(kwargs, key=None)


class TestPaymentSecurity(PgClientTestCase):
    def setUp(self):
        super().setUp()
        self.setup_data()

    def setup_data(self):
        self.tenant = models.Tenant(name="Test Restaurant", stripe_secret_key="sk_test_123")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.floor = models.Floor(name="Main", tenant_id=self.tenant.id)
        self.session.add(self.floor)
        self.session.commit()

        self.table = models.Table(
            name="Take Away",
            tenant_id=self.tenant.id,
            floor_id=self.floor.id,
            is_active=True,
            order_pin="1234",
        )
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

        self.product = models.Product(
            name="Expensive Wine",
            price_cents=10000,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.product)
        self.session.commit()
        self.session.refresh(self.product)

    def test_stripe_metadata_get_handles_stripeobject_without_dict_get(self):
        """stripe-python 16 StripeObject has no .get; helper must not 500 (#427)."""
        meta = _stripe_metadata(order_id="42", tenant_id="1")
        with self.assertRaises(AttributeError):
            meta.get("order_id")  # type: ignore[attr-defined]
        self.assertEqual(_stripe_metadata_get(meta, "order_id"), "42")
        self.assertIsNone(_stripe_metadata_get(meta, "missing"))
        self.assertEqual(_stripe_metadata_get({"order_id": "7"}, "order_id"), "7")
        self.assertIsNone(_stripe_metadata_get(None, "order_id"))

    @patch("stripe.PaymentIntent.retrieve")
    def test_prevent_payment_bypass_amount_mismatch(self, mock_retrieve):
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "notes": "Expensive Order",
            },
        )
        self.assertEqual(response.status_code, 200)
        order_data = response.json()
        order_id = order_data["order_id"]

        mock_intent = MagicMock()
        mock_intent.status = "succeeded"
        mock_intent.amount = 100
        mock_intent.id = "pi_cheap_123"
        mock_intent.metadata = _stripe_metadata(order_id=str(order_id))
        mock_retrieve.return_value = mock_intent

        response = self.client.post(
            f"/orders/{order_id}/confirm-payment",
            params={
                "table_token": self.table.token,
                "payment_intent_id": "pi_cheap_123",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Payment mismatch: Amount", response.json()["detail"])

    @patch("stripe.PaymentIntent.retrieve")
    def test_prevent_payment_bypass_order_mismatch(self, mock_retrieve):
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "notes": "Expensive Order",
            },
        )
        self.assertEqual(response.status_code, 200)
        order_data = response.json()
        order_id = order_data["order_id"]

        mock_intent = MagicMock()
        mock_intent.status = "succeeded"
        mock_intent.amount = 10000
        mock_intent.id = "pi_wrong_order"
        mock_intent.metadata = _stripe_metadata(order_id="9999")
        mock_retrieve.return_value = mock_intent

        response = self.client.post(
            f"/orders/{order_id}/confirm-payment",
            params={
                "table_token": self.table.token,
                "payment_intent_id": "pi_wrong_order",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Payment mismatch: Payment does not belong to this order", response.json()["detail"])

    @patch("stripe.PaymentIntent.retrieve")
    def test_confirm_payment_missing_metadata_order_id_is_400(self, mock_retrieve):
        """Missing order_id on StripeObject metadata → controlled 400, not 500 (#427)."""
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "notes": "Missing meta",
            },
        )
        self.assertEqual(response.status_code, 200)
        order_id = response.json()["order_id"]

        mock_intent = MagicMock()
        mock_intent.status = "succeeded"
        mock_intent.amount = 10000
        mock_intent.id = "pi_no_meta_order"
        mock_intent.metadata = _stripe_metadata(tenant_id="1")
        mock_retrieve.return_value = mock_intent

        response = self.client.post(
            f"/orders/{order_id}/confirm-payment",
            params={
                "table_token": self.table.token,
                "payment_intent_id": "pi_no_meta_order",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Payment mismatch: Payment does not belong to this order", response.json()["detail"])

    @patch("stripe.PaymentIntent.retrieve")
    def test_payment_success(self, mock_retrieve):
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "notes": "Expensive Order",
            },
        )
        self.assertEqual(response.status_code, 200)
        order_data = response.json()
        order_id = order_data["order_id"]

        mock_intent = MagicMock()
        mock_intent.status = "succeeded"
        mock_intent.amount = 10000
        mock_intent.id = "pi_correct"
        mock_intent.metadata = _stripe_metadata(order_id=str(order_id))
        mock_retrieve.return_value = mock_intent

        response = self.client.post(
            f"/orders/{order_id}/confirm-payment",
            params={
                "table_token": self.table.token,
                "payment_intent_id": "pi_correct",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "paid")

    @patch("stripe.PaymentIntent.create")
    def test_create_payment_intent_body_contract(self, mock_create):
        """Success body still exposes client_secret, payment_intent_id, amount (#425)."""
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "notes": "Create intent body",
            },
        )
        self.assertEqual(response.status_code, 200)
        order_id = response.json()["order_id"]

        mock_intent = MagicMock()
        mock_intent.client_secret = "cs_test_body"
        mock_intent.id = "pi_body_contract"
        mock_create.return_value = mock_intent

        response = self.client.post(
            f"/orders/{order_id}/create-payment-intent",
            params={"table_token": self.table.token},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["client_secret"], "cs_test_body")
        self.assertEqual(body["payment_intent_id"], "pi_body_contract")
        self.assertEqual(body["amount"], 10000)
        self.assertEqual(body["method"], "card")

    def test_create_crypto_payment_intent_requires_toggle(self):
        """method=crypto without stripe_crypto_enabled → 400 (#439)."""
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "notes": "Crypto off",
            },
        )
        self.assertEqual(response.status_code, 200)
        order_id = response.json()["order_id"]

        response = self.client.post(
            f"/orders/{order_id}/create-payment-intent",
            params={"table_token": self.table.token, "method": "crypto"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("not enabled", response.json()["detail"].lower())

    @patch("stripe.PaymentIntent.create")
    def test_create_crypto_payment_intent_uses_crypto_pm_types(self, mock_create):
        """method=crypto creates PaymentIntent with payment_method_types=crypto (#439)."""
        self.tenant.stripe_crypto_enabled = True
        self.tenant.stripe_publishable_key = "pk_test_crypto"
        self.session.add(self.tenant)
        self.session.commit()

        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "notes": "Crypto on",
            },
        )
        self.assertEqual(response.status_code, 200)
        order_id = response.json()["order_id"]

        mock_intent = MagicMock()
        mock_intent.client_secret = "cs_test_crypto"
        mock_intent.id = "pi_crypto"
        mock_create.return_value = mock_intent

        response = self.client.post(
            f"/orders/{order_id}/create-payment-intent",
            params={"table_token": self.table.token, "method": "crypto"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["method"], "crypto")
        self.assertEqual(body["payment_intent_id"], "pi_crypto")
        kwargs = mock_create.call_args.kwargs
        self.assertEqual(kwargs.get("payment_method_types"), ["crypto"])
        self.assertEqual(kwargs["metadata"].get("pay_kind"), "crypto")

    @patch("stripe.PaymentIntent.retrieve")
    def test_confirm_crypto_payment_sets_payment_method_crypto(self, mock_retrieve):
        """Confirm with pay_kind=crypto marks order payment_method=crypto (#439)."""
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "notes": "Crypto confirm",
            },
        )
        self.assertEqual(response.status_code, 200)
        order_id = response.json()["order_id"]

        mock_intent = MagicMock()
        mock_intent.status = "succeeded"
        mock_intent.amount = 10000
        mock_intent.id = "pi_crypto_ok"
        mock_intent.metadata = _stripe_metadata(order_id=str(order_id), pay_kind="crypto")
        mock_retrieve.return_value = mock_intent

        response = self.client.post(
            f"/orders/{order_id}/confirm-payment",
            params={
                "table_token": self.table.token,
                "payment_intent_id": "pi_crypto_ok",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "paid")

        order = self.session.get(models.Order, order_id)
        self.session.refresh(order)
        self.assertEqual(order.payment_method, "crypto")

    def test_guest_order_rejects_negative_quantity(self):
        """OrderItemCreate requires quantity >= 1 so totals cannot be shrunk (#440)."""
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [
                    {"product_id": self.product.id, "quantity": 1},
                    {"product_id": self.product.id, "quantity": -1},
                ],
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_guest_order_rejects_zero_quantity(self):
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 0}],
            },
        )
        self.assertEqual(response.status_code, 422)

    @patch("stripe.PaymentIntent.create")
    def test_guest_payment_intent_amount_matches_server_quantity(self, mock_create):
        """PaymentIntent amount must follow server-side line quantities (#440)."""
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 2}],
            },
        )
        self.assertEqual(response.status_code, 200)
        order_id = response.json()["order_id"]

        mock_intent = MagicMock()
        mock_intent.client_secret = "cs_test_qty"
        mock_intent.id = "pi_qty"
        mock_create.return_value = mock_intent

        response = self.client.post(
            f"/orders/{order_id}/create-payment-intent",
            params={"table_token": self.table.token},
        )
        self.assertEqual(response.status_code, 200, response.text)
        kwargs = mock_create.call_args.kwargs
        self.assertEqual(kwargs["amount"], 20000)

    def _stripe_signed_headers(self, secret: str, payload: bytes) -> dict[str, str]:
        timestamp = int(time.time())
        signed = stripe.WebhookSignature._compute_signature(  # noqa: SLF001
            f"{timestamp}.{payload.decode('utf-8')}", secret
        )
        return {"Stripe-Signature": f"t={timestamp},v1={signed}"}

    def _revolut_signed_headers(self, secret: str, payload: bytes) -> dict[str, str]:
        timestamp = str(int(time.time() * 1000))
        to_sign = f"v1.{timestamp}.{payload.decode('utf-8')}"
        digest = hmac.new(
            secret.encode("utf-8"),
            to_sign.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "Revolut-Request-Timestamp": timestamp,
            "Revolut-Signature": f"v1={digest}",
        }

    def test_guest_stripe_webhook_rejects_unsigned(self):
        self.tenant.stripe_webhook_secret = "whsec_guest_test_secret"
        self.session.add(self.tenant)
        self.session.commit()
        response = self.client.post(
            f"/public/webhooks/stripe/{self.tenant.id}",
            content=b'{"type":"payment_intent.succeeded"}',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "missing_signature")

    def test_guest_stripe_webhook_rejects_bad_signature(self):
        self.tenant.stripe_webhook_secret = "whsec_guest_test_secret"
        self.session.add(self.tenant)
        self.session.commit()
        response = self.client.post(
            f"/public/webhooks/stripe/{self.tenant.id}",
            content=b'{"type":"payment_intent.succeeded"}',
            headers={"Stripe-Signature": "t=1,v1=bad"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "invalid_signature")

    def test_guest_stripe_webhook_marks_order_paid_and_is_idempotent(self):
        secret = "whsec_guest_test_secret"
        self.tenant.stripe_webhook_secret = secret
        self.session.add(self.tenant)
        self.session.commit()

        created = self.client.post(
            f"/menu/{self.table.token}/order",
            json={"items": [{"product_id": self.product.id, "quantity": 1}]},
        )
        self.assertEqual(created.status_code, 200)
        order_id = created.json()["order_id"]

        event = {
            "id": "evt_guest_pi",
            "object": "event",
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "pi_webhook_ok",
                    "object": "payment_intent",
                    "status": "succeeded",
                    "amount": 10000,
                    "metadata": {
                        "order_id": str(order_id),
                        "tenant_id": str(self.tenant.id),
                    },
                }
            },
        }
        payload = json.dumps(event, separators=(",", ":")).encode("utf-8")
        headers = self._stripe_signed_headers(secret, payload)

        response = self.client.post(
            f"/public/webhooks/stripe/{self.tenant.id}",
            content=payload,
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body["received"])
        self.assertTrue(body["handled"])
        self.assertEqual(body["status"], "paid")
        self.assertFalse(body.get("duplicate"))

        order = self.session.get(models.Order, order_id)
        self.session.refresh(order)
        self.assertIsNotNone(order.paid_at)

        dup = self.client.post(
            f"/public/webhooks/stripe/{self.tenant.id}",
            content=payload,
            headers=headers,
        )
        self.assertEqual(dup.status_code, 200, dup.text)
        self.assertTrue(dup.json()["handled"])
        self.assertTrue(dup.json()["duplicate"])

    def test_guest_stripe_webhook_amount_mismatch_does_not_pay(self):
        secret = "whsec_guest_test_secret"
        self.tenant.stripe_webhook_secret = secret
        self.session.add(self.tenant)
        self.session.commit()

        created = self.client.post(
            f"/menu/{self.table.token}/order",
            json={"items": [{"product_id": self.product.id, "quantity": 1}]},
        )
        order_id = created.json()["order_id"]
        event = {
            "id": "evt_guest_cheap",
            "object": "event",
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "pi_webhook_cheap",
                    "object": "payment_intent",
                    "status": "succeeded",
                    "amount": 100,
                    "metadata": {
                        "order_id": str(order_id),
                        "tenant_id": str(self.tenant.id),
                    },
                }
            },
        }
        payload = json.dumps(event, separators=(",", ":")).encode("utf-8")
        response = self.client.post(
            f"/public/webhooks/stripe/{self.tenant.id}",
            content=payload,
            headers=self._stripe_signed_headers(secret, payload),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["handled"])
        self.assertEqual(response.json()["reason"], "settle_rejected")
        order = self.session.get(models.Order, order_id)
        self.session.refresh(order)
        self.assertIsNone(order.paid_at)

    def test_guest_stripe_webhook_wrong_tenant_metadata_not_paid(self):
        secret = "whsec_guest_test_secret"
        self.tenant.stripe_webhook_secret = secret
        self.session.add(self.tenant)
        self.session.commit()

        created = self.client.post(
            f"/menu/{self.table.token}/order",
            json={"items": [{"product_id": self.product.id, "quantity": 1}]},
        )
        order_id = created.json()["order_id"]
        event = {
            "id": "evt_guest_wrong_tid",
            "object": "event",
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "pi_wrong_tid",
                    "object": "payment_intent",
                    "status": "succeeded",
                    "amount": 10000,
                    "metadata": {
                        "order_id": str(order_id),
                        "tenant_id": "999999",
                    },
                }
            },
        }
        payload = json.dumps(event, separators=(",", ":")).encode("utf-8")
        response = self.client.post(
            f"/public/webhooks/stripe/{self.tenant.id}",
            content=payload,
            headers=self._stripe_signed_headers(secret, payload),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["handled"])
        self.assertEqual(response.json()["reason"], "tenant_mismatch")
        order = self.session.get(models.Order, order_id)
        self.session.refresh(order)
        self.assertIsNone(order.paid_at)

    def test_guest_revolut_webhook_rejects_unsigned(self):
        self.tenant.revolut_webhook_secret = "wsk_test_secret"
        self.session.add(self.tenant)
        self.session.commit()
        response = self.client.post(
            f"/public/webhooks/revolut/{self.tenant.id}",
            content=b'{"event":"ORDER_COMPLETED"}',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "missing_signature")

    @patch("app.guest_payment_webhooks.revolut_retrieve_order")
    def test_guest_revolut_webhook_marks_order_paid(self, mock_retrieve):
        secret = "wsk_test_secret"
        self.tenant.revolut_webhook_secret = secret
        self.tenant.revolut_merchant_secret = "sk_rev_test"
        self.session.add(self.tenant)
        self.session.commit()

        created = self.client.post(
            f"/menu/{self.table.token}/order",
            json={"items": [{"product_id": self.product.id, "quantity": 1}]},
        )
        self.assertEqual(created.status_code, 200)
        order_id = created.json()["order_id"]
        order = self.session.get(models.Order, order_id)
        order.revolut_order_id = "rev_order_webhook"
        self.session.add(order)
        self.session.commit()

        mock_retrieve.return_value = {
            "id": "rev_order_webhook",
            "state": "COMPLETED",
            "amount": 10000,
            "merchant_order_ext_ref": str(order_id),
        }
        payload = json.dumps(
            {
                "event": "ORDER_COMPLETED",
                "order_id": "rev_order_webhook",
                "merchant_order_ext_ref": str(order_id),
            },
            separators=(",", ":"),
        ).encode("utf-8")
        response = self.client.post(
            f"/public/webhooks/revolut/{self.tenant.id}",
            content=payload,
            headers=self._revolut_signed_headers(secret, payload),
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body["handled"])
        self.assertEqual(body["status"], "paid")
        order = self.session.get(models.Order, order_id)
        self.session.refresh(order)
        self.assertEqual(order.payment_method, "revolut")
        self.assertIsNotNone(order.paid_at)

        dup = self.client.post(
            f"/public/webhooks/revolut/{self.tenant.id}",
            content=payload,
            headers=self._revolut_signed_headers(secret, payload),
        )
        self.assertEqual(dup.status_code, 200)
        self.assertTrue(dup.json()["duplicate"])

    def test_verify_revolut_signature_roundtrip(self):
        secret = "wsk_roundtrip"
        payload = b'{"event":"ORDER_COMPLETED","order_id":"abc"}'
        headers = self._revolut_signed_headers(secret, payload)
        verify_revolut_webhook_signature(
            payload,
            headers["Revolut-Request-Timestamp"],
            headers["Revolut-Signature"],
            secret,
        )
        try:
            verify_revolut_webhook_signature(
                payload,
                headers["Revolut-Request-Timestamp"],
                "v1=deadbeef",
                secret,
            )
            self.fail("expected HTTPException")
        except HTTPException as exc:
            self.assertEqual(exc.status_code, 400)
            self.assertEqual(exc.detail["code"], "invalid_signature")


if __name__ == "__main__":
    unittest.main()
