"""Regression: sensitive upload paths must not be served by the public /uploads StaticFiles mount."""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path
from urllib.parse import quote

from pg_client_mixin import PgClientTestCase

from app.main import UPLOADS_DIR, _resolved_under_uploads, _safe_uploads_filename
from fastapi import HTTPException


class TestUploadsSecurity(PgClientTestCase):
    def tearDown(self) -> None:
        shutil.rmtree(UPLOADS_DIR / "999001", ignore_errors=True)
        super().tearDown()

    def test_contracts_path_not_served_publicly(self) -> None:
        """Signed PDFs under uploads/{tid}/contracts/ must not be readable without auth."""
        tenant_dir = UPLOADS_DIR / "999001" / "contracts"
        tenant_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = tenant_dir / "secret.pdf"
        pdf_path.write_bytes(b"%PDF-1.4 fake contract content for security test")

        r = self.client.get("/uploads/999001/contracts/secret.pdf")
        self.assertEqual(r.status_code, 403, r.text)
        self.assertIn("not available", r.json().get("detail", "").lower())

    def test_logo_path_rejects_traversal_filename(self) -> None:
        """Logo serve must not follow ../ or absolute-looking filename parts (code-scanning:#7)."""
        logo_dir = UPLOADS_DIR / "999001" / "logo"
        logo_dir.mkdir(parents=True, exist_ok=True)
        (logo_dir / "ok.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        # Encoded ../ should not leave the logo directory
        r = self.client.get(
            "/uploads/999001/logo/" + quote("../contracts/secret.pdf", safe="")
        )
        self.assertIn(r.status_code, (404, 400), r.text)

        with self.assertRaises(HTTPException):
            _safe_uploads_filename("../etc/passwd")
        with self.assertRaises(HTTPException):
            _safe_uploads_filename(".hidden")
        with self.assertRaises(HTTPException):
            _safe_uploads_filename("a/b.png")

        ok = _safe_uploads_filename("ok.png")
        path = _resolved_under_uploads("999001", "logo", ok)
        self.assertTrue(path.is_file())
        self.assertTrue(path.is_relative_to(UPLOADS_DIR.resolve()))

    def test_header_path_rejects_traversal_filename(self) -> None:
        """Header serve must not follow ../ filename parts (code-scanning:#8)."""
        header_dir = UPLOADS_DIR / "999001" / "header"
        header_dir.mkdir(parents=True, exist_ok=True)
        (header_dir / "ok.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        r = self.client.get(
            "/uploads/999001/header/" + quote("../contracts/secret.pdf", safe="")
        )
        self.assertIn(r.status_code, (404, 400), r.text)

        ok = _safe_uploads_filename("ok.png")
        path = _resolved_under_uploads("999001", "header", ok)
        self.assertTrue(path.is_file())
        self.assertTrue(path.is_relative_to(UPLOADS_DIR.resolve()))

        r_ok = self.client.get("/uploads/999001/header/ok.png")
        self.assertEqual(r_ok.status_code, 200, r_ok.text)

    def test_provider_product_path_rejects_traversal(self) -> None:
        """Provider product serve must not follow ../ token/filename parts (py/path-injection)."""
        token = "11111111-1111-1111-1111-111111111111"
        product_dir = UPLOADS_DIR / "providers" / token / "products"
        product_dir.mkdir(parents=True, exist_ok=True)
        (product_dir / "ok.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        self.addCleanup(shutil.rmtree, UPLOADS_DIR / "providers" / token, ignore_errors=True)

        r = self.client.get(
            "/uploads/providers/"
            + quote("../etc", safe="")
            + "/products/"
            + quote("passwd", safe="")
        )
        self.assertIn(r.status_code, (404, 400), r.text)

        r2 = self.client.get(
            f"/uploads/providers/{token}/products/" + quote("../ok.png", safe="")
        )
        self.assertIn(r2.status_code, (404, 400), r2.text)

        ok = _safe_uploads_filename("ok.png")
        safe_token = _safe_uploads_filename(token)
        path = _resolved_under_uploads("providers", safe_token, "products", ok)
        self.assertTrue(path.is_file())
        self.assertTrue(path.is_relative_to(UPLOADS_DIR.resolve()))

        r_ok = self.client.get(f"/uploads/providers/{token}/products/ok.png")
        self.assertEqual(r_ok.status_code, 200, r_ok.text)

    def test_tenant_product_path_rejects_traversal(self) -> None:
        """Tenant product serve must not follow ../ filename parts (code-scanning:#11)."""
        product_dir = UPLOADS_DIR / "999001" / "products"
        product_dir.mkdir(parents=True, exist_ok=True)
        (product_dir / "ok.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        r = self.client.get(
            "/uploads/999001/products/" + quote("../contracts/secret.pdf", safe="")
        )
        self.assertIn(r.status_code, (404, 400), r.text)

        ok = _safe_uploads_filename("ok.png")
        path = _resolved_under_uploads("999001", "products", ok)
        self.assertTrue(path.is_file())
        self.assertTrue(path.is_relative_to(UPLOADS_DIR.resolve()))

        r_ok = self.client.get("/uploads/999001/products/ok.png")
        self.assertEqual(r_ok.status_code, 200, r_ok.text)


if __name__ == "__main__":
    unittest.main()
