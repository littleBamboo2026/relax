"""Data-layer tests: seed completeness and geometric sanity (T01-T07)."""

from __future__ import annotations

import unittest

from backend import db

CEILING_HEIGHT = 3.0
FOOTPRINT = {"x_min": -5.0, "x_max": 5.0, "z_min": -4.0, "z_max": 4.0}
EPS = 1e-6


class SeedTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conn = db.connect(":memory:")
        db.ensure_seeded(cls.conn)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    # --- T01 ---------------------------------------------------------------

    def test_t01_structure_counts(self) -> None:
        self.assertEqual(db.count(self.conn, "floors"), 3)
        self.assertEqual(db.count(self.conn, "rooms"), 6)
        self.assertEqual(db.count(self.conn, "balconies"), 3)
        self.assertEqual(db.count(self.conn, "yards"), 2)
        self.assertEqual(db.count(self.conn, "seasons"), 4)
        self.assertEqual(db.count(self.conn, "glazing_types"), 3)

        rooms = db.rows(self.conn, "SELECT id FROM rooms")
        for room in rooms:
            n = db.one(
                self.conn,
                "SELECT COUNT(*) AS n FROM furnishings WHERE room_id = ?",
                (room["id"],),
            )["n"]
            self.assertGreaterEqual(n, 1, f"room {room['id']} has no furnishings")

        yards = db.rows(self.conn, "SELECT id FROM yards")
        for yard in yards:
            n = db.one(
                self.conn,
                "SELECT COUNT(*) AS n FROM plants WHERE yard_id = ?",
                (yard["id"],),
            )["n"]
            self.assertGreaterEqual(n, 1, f"yard {yard['id']} has no plants")

        kinds = {r["kind"] for r in db.rows(self.conn, "SELECT DISTINCT kind FROM plants")}
        self.assertTrue({"tree", "shrub", "flower"} <= kinds)

    # --- T02 ---------------------------------------------------------------

    def test_t02_area_matches_dimensions(self) -> None:
        for room in db.rows(self.conn, "SELECT id, w, d, area FROM rooms"):
            self.assertAlmostEqual(room["area"], room["w"] * room["d"], places=6)

    # --- T03 ---------------------------------------------------------------

    def test_t03_furnishings_inside_owner(self) -> None:
        owners: dict[str, tuple[float, float]] = {}
        for room in db.rows(self.conn, "SELECT id, w, d FROM rooms"):
            owners[room["id"]] = (room["w"], room["d"])
        for balcony in db.rows(self.conn, "SELECT id, w, d FROM balconies"):
            owners[balcony["id"]] = (balcony["w"], balcony["d"])

        items = db.rows(
            self.conn,
            "SELECT name, room_id, balcony_id, x, y, z, w, h, d FROM furnishings",
        )
        self.assertGreater(len(items), 30)
        for item in items:
            owner_id = item["room_id"] or item["balcony_id"]
            self.assertIsNotNone(owner_id)
            owner_w, owner_d = owners[owner_id]
            label = f"{item['name']} in {owner_id}"
            self.assertGreaterEqual(item["x"], -EPS, label)
            self.assertLessEqual(item["x"] + item["w"], owner_w + EPS, label)
            self.assertGreaterEqual(item["z"], -EPS, label)
            self.assertLessEqual(item["z"] + item["d"], owner_d + EPS, label)
            self.assertGreaterEqual(item["y"], -EPS, label)
            self.assertLessEqual(item["y"] + item["h"], CEILING_HEIGHT + EPS, label)

    # --- T04 ---------------------------------------------------------------

    def test_t04_plants_inside_yard(self) -> None:
        yards = {y["id"]: y for y in db.rows(self.conn, "SELECT * FROM yards")}
        plants = db.rows(self.conn, "SELECT * FROM plants")
        self.assertGreater(len(plants), 10)
        for plant in plants:
            yard = yards[plant["yard_id"]]
            label = f"plant {plant['name']} at ({plant['x']}, {plant['z']})"
            radius = plant["canopy_radius"]
            self.assertGreaterEqual(plant["x"] - radius, yard["x"] - EPS, label)
            self.assertLessEqual(plant["x"] + radius, yard["x"] + yard["w"] + EPS, label)
            self.assertGreaterEqual(plant["z"] - radius, yard["z"] - EPS, label)
            self.assertLessEqual(plant["z"] + radius, yard["z"] + yard["d"] + EPS, label)
            self.assertGreater(plant["height"], 0.0, label)

    # --- T05 ---------------------------------------------------------------

    def test_t05_seasons_complete(self) -> None:
        seasons = db.rows(self.conn, "SELECT * FROM seasons")
        self.assertEqual({s["id"] for s in seasons}, {"spring", "summer", "autumn", "winter"})
        for season in seasons:
            label = season["id"]
            self.assertLess(season["comfort_min_c"], season["comfort_max_c"], label)
            self.assertLess(season["vent_ach_min"], season["vent_ach_max"], label)
            self.assertTrue(0.0 <= season["window_open_ratio"] <= 1.0, label)
            self.assertTrue(0.0 < season["solar_shading"] <= 1.0, label)
            self.assertGreater(season["wind_mps"], 0.0, label)

    # --- T06 ---------------------------------------------------------------

    def test_t06_ventilation_row_per_room(self) -> None:
        rows = db.rows(self.conn, "SELECT * FROM ventilation")
        self.assertEqual(len(rows), 6)
        self.assertEqual(
            {r["room_id"] for r in rows},
            {r["id"] for r in db.rows(self.conn, "SELECT id FROM rooms")},
        )
        for row in rows:
            self.assertGreater(row["window_openable_area"], 0.0)
            self.assertGreaterEqual(row["mech_ach"], 0.0)
            self.assertIn(row["cross_vent"], (0, 1))
            self.assertIn(row["heat_recovery"], (0, 1))

    # --- T07 ---------------------------------------------------------------

    def test_t07_balconies_outside_footprint(self) -> None:
        for balcony in db.rows(self.conn, "SELECT * FROM balconies"):
            z_min = balcony["z"]
            z_max = balcony["z"] + balcony["d"]
            outside = z_min >= FOOTPRINT["z_max"] - EPS or z_max <= FOOTPRINT["z_min"] + EPS
            self.assertTrue(outside, f"{balcony['id']} overlaps the villa footprint")
            self.assertIn(balcony["orientation"], ("south", "north"))


if __name__ == "__main__":
    unittest.main()
