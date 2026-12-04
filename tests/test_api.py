"""API contract tests against the transport-agnostic handler (T17-T24, T28)."""

from __future__ import annotations

import json
import unittest

from backend import api, db


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conn = db.connect(":memory:")
        db.ensure_seeded(cls.conn)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    def call(self, method: str, path: str, query=None, body=None) -> tuple[int, dict]:
        try:
            return api.handle(method, path, query, body, self.conn)
        except api.ApiError as exc:
            return exc.status, {"error": exc.message}

    # --- T17 ---------------------------------------------------------------

    def test_t17_health(self) -> None:
        status, payload = self.call("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["rooms"], 6)
        self.assertEqual(payload["seasons"], 4)

    # --- T18 ---------------------------------------------------------------

    def test_t18_villa(self) -> None:
        status, payload = self.call("GET", "/api/villa")
        self.assertEqual(status, 200)
        for key in ("floors", "rooms", "balconies", "yards", "glazing_types", "model"):
            self.assertIn(key, payload)
        self.assertEqual(len(payload["floors"]), 3)
        self.assertEqual(len(payload["rooms"]), 6)
        self.assertEqual(len(payload["balconies"]), 3)
        self.assertEqual(len(payload["yards"]), 2)
        for room in payload["rooms"]:
            self.assertIsNotNone(room["ventilation"])
            self.assertGreaterEqual(len(room["furnishings"]), 1)
        for yard in payload["yards"]:
            self.assertGreaterEqual(len(yard["plants"]), 1)
        self.assertEqual(payload["model"]["weights"]["temp"], 0.45)

    # --- T19 ---------------------------------------------------------------

    def test_t19_seasons(self) -> None:
        status, payload = self.call("GET", "/api/seasons")
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["seasons"]), 4)
        self.assertEqual(
            {s["id"] for s in payload["seasons"]},
            {"spring", "summer", "autumn", "winter"},
        )

    # --- T20 / T21 ---------------------------------------------------------

    def test_t20_comfort(self) -> None:
        status, payload = self.call("GET", "/api/comfort", {"season": ["winter"]})
        self.assertEqual(status, 200)
        self.assertEqual(payload["season"]["id"], "winter")
        self.assertEqual(len(payload["rooms"]), 6)
        self.assertFalse(payload["simulated"])
        for key in ("avg_comfort", "worst_room", "best_room",
                    "total_heating_load_w", "total_cooling_load_w"):
            self.assertIn(key, payload["summary"])

    def test_t20_comfort_defaults_to_winter(self) -> None:
        status, payload = self.call("GET", "/api/comfort")
        self.assertEqual(status, 200)
        self.assertEqual(payload["season"]["id"], "winter")

    def test_t21_comfort_unknown_season(self) -> None:
        status, payload = self.call("GET", "/api/comfort", {"season": ["monsoon"]})
        self.assertEqual(status, 404)
        self.assertIn("error", payload)

    # --- T22 ---------------------------------------------------------------

    def test_t22_room_detail(self) -> None:
        status, payload = self.call("GET", "/api/rooms/living")
        self.assertEqual(status, 200)
        self.assertEqual(payload["id"], "living")
        self.assertIsNotNone(payload["ventilation"])
        self.assertGreaterEqual(len(payload["furnishings"]), 1)

        status, payload = self.call("GET", "/api/rooms/nope")
        self.assertEqual(status, 404)
        self.assertIn("error", payload)

    # --- T23 ---------------------------------------------------------------

    def test_t23_simulate(self) -> None:
        body = json.dumps({"season": "winter", "overrides": {"living": {"wall_u_scale": 0.6}}})
        status, payload = self.call("POST", "/api/comfort/simulate", None, body)
        self.assertEqual(status, 200)
        self.assertTrue(payload["simulated"])
        self.assertEqual(payload["overrides"]["living"]["wall_u_scale"], 0.6)
        self.assertEqual(len(payload["rooms"]), 6)
        for key in ("season", "rooms", "summary"):
            self.assertIn(key, payload)

    # --- T24 ---------------------------------------------------------------

    def test_t24_simulate_invalid_json(self) -> None:
        status, payload = self.call("POST", "/api/comfort/simulate", None, b"{not json")
        self.assertEqual(status, 400)
        self.assertIn("error", payload)

    def test_t24_simulate_rejects_bad_overrides(self) -> None:
        cases = [
            ({"season": "winter", "overrides": {"nope": {"wall_u_scale": 1}}}, 404),
            ({"season": "winter", "overrides": {"living": {"bogus": 1}}}, 400),
            ({"season": "winter", "overrides": {"living": {"wall_u_scale": 99}}}, 400),
            ({"season": "winter", "overrides": {"living": {"mech_ach": "x"}}}, 400),
            ({"season": "monsoon", "overrides": {}}, 404),
        ]
        for body, expected in cases:
            status, payload = self.call("POST", "/api/comfort/simulate", None, json.dumps(body))
            self.assertEqual(status, expected, body)
            self.assertIn("error", payload)

    # --- T28 + method handling --------------------------------------------

    def test_t28_unknown_api_path(self) -> None:
        status, payload = self.call("GET", "/api/does-not-exist")
        self.assertEqual(status, 404)
        self.assertIn("error", payload)

    def test_method_not_allowed(self) -> None:
        status, payload = self.call("POST", "/api/villa", None, b"{}")
        self.assertEqual(status, 405)
        self.assertIn("error", payload)


if __name__ == "__main__":
    unittest.main()
