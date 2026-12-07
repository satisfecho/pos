"""Floor layout decorations (walls/plants) on Floor.decorations JSON (#524)."""

from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestFloorDecorations(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Decor Cafe", timezone="UTC")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="floor-decor-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)

        self.floor = models.Floor(
            tenant_id=self.tenant.id,
            name="Main",
            sort_order=1,
            decorations=[],
        )
        self.session.add(self.floor)
        self.session.commit()
        self.session.refresh(self.floor)

    def test_default_decorations_empty(self) -> None:
        r = self.client.get("/floors", headers=_bearer_headers(self.admin))
        self.assertEqual(r.status_code, 200)
        match = next(f for f in r.json() if f["id"] == self.floor.id)
        self.assertEqual(match.get("decorations") or [], [])

    def test_put_wall_and_plant_and_reload(self) -> None:
        payload = {
            "decorations": [
                {
                    "id": "wall-1",
                    "kind": "wall",
                    "x": 120,
                    "y": 40,
                    "width": 200,
                    "height": 16,
                    "rotation": 0,
                },
                {
                    "id": "plant-1",
                    "kind": "plant",
                    "x": 300,
                    "y": 180,
                    "width": 36,
                    "height": 36,
                    "rotation": 15,
                },
            ]
        }
        r = self.client.put(
            f"/floors/{self.floor.id}",
            headers=_bearer_headers(self.admin),
            json=payload,
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(len(body["decorations"]), 2)
        self.assertEqual(body["decorations"][0]["kind"], "wall")
        self.assertEqual(body["decorations"][1]["kind"], "plant")

        listed = self.client.get("/floors", headers=_bearer_headers(self.admin))
        self.assertEqual(listed.status_code, 200)
        match = next(f for f in listed.json() if f["id"] == self.floor.id)
        self.assertEqual(len(match["decorations"]), 2)
        ids = {d["id"] for d in match["decorations"]}
        self.assertEqual(ids, {"wall-1", "plant-1"})

    def test_reject_invalid_kind(self) -> None:
        r = self.client.put(
            f"/floors/{self.floor.id}",
            headers=_bearer_headers(self.admin),
            json={
                "decorations": [
                    {
                        "id": "x1",
                        "kind": "fountain",
                        "x": 1,
                        "y": 1,
                        "width": 40,
                        "height": 40,
                        "rotation": 0,
                    }
                ]
            },
        )
        self.assertEqual(r.status_code, 400)

    def test_clear_decorations(self) -> None:
        self.client.put(
            f"/floors/{self.floor.id}",
            headers=_bearer_headers(self.admin),
            json={
                "decorations": [
                    {
                        "id": "wall-1",
                        "kind": "wall",
                        "x": 10,
                        "y": 10,
                        "width": 100,
                        "height": 16,
                        "rotation": 0,
                    }
                ]
            },
        )
        r = self.client.put(
            f"/floors/{self.floor.id}",
            headers=_bearer_headers(self.admin),
            json={"decorations": []},
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json().get("decorations"), [])
