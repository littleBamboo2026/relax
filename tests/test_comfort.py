"""Comfort-model tests: ranges, monotonicity and simulation (T08-T16)."""

from __future__ import annotations

import unittest

from backend import comfort, db

SEASON_IDS = ("spring", "summer", "autumn", "winter")
RESULT_FIELDS = (
    "room_id", "indoor_temp_c", "temp_score", "insulation_score",
    "ventilation_score", "comfort_score", "ach_total", "ua_env", "h_total",
    "heating_load_w", "cooling_load_w", "breakdown",
)


def make_room(**overrides) -> dict:
    room = {
        "id": "synthetic", "name": "测试房间", "floor_id": 1,
        "x": 0.0, "z": 0.0, "w": 5.0, "d": 8.0, "area": 40.0,
        "wall_u": 0.35, "glazing": "double", "window_area": 8.0,
        "roof_exposed": 0, "roof_u": 0.20, "ground_contact": 0, "floor_u": 0.25,
        "internal_gain_w": 300.0, "occupancy": 2,
    }
    room.update(overrides)
    return room


def make_vent(**overrides) -> dict:
    vent = {
        "room_id": "synthetic", "window_openable_area": 3.0, "door_area": 2.0,
        "mech_ach": 0.0, "cross_vent": 1, "heat_recovery": 0, "notes": "",
    }
    vent.update(overrides)
    return vent


def make_season(**overrides) -> dict:
    season = {
        "id": "winter", "name": "冬", "name_en": "Winter",
        "outdoor_temp_c": -2.0, "humidity": 50.0, "solar_w_m2": 150.0,
        "wind_mps": 3.5, "comfort_min_c": 18.0, "comfort_max_c": 22.0,
        "window_open_ratio": 0.1, "solar_shading": 0.90,
        "vent_ach_min": 0.3, "vent_ach_max": 1.0,
    }
    season.update(overrides)
    return season


def make_glazing(**overrides) -> dict:
    glazing = {"id": "double", "label": "双层中空玻璃", "u_value": 2.8, "shgc": 0.70}
    glazing.update(overrides)
    return glazing


class ComfortTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conn = db.connect(":memory:")
        db.ensure_seeded(cls.conn)
        cls.results = {s: comfort.compute_all(cls.conn, s) for s in SEASON_IDS}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    # --- T08 / T09 / T13 ---------------------------------------------------

    def test_t08_every_season_and_room_computes(self) -> None:
        for season_id, payload in self.results.items():
            self.assertEqual(len(payload["rooms"]), 6, season_id)
            for room in payload["rooms"]:
                for field in RESULT_FIELDS:
                    self.assertIn(field, room, f"{season_id}/{room['room_id']} missing {field}")

    def test_t09_indoor_temperature_is_physical(self) -> None:
        for season_id, payload in self.results.items():
            for room in payload["rooms"]:
                self.assertGreaterEqual(room["indoor_temp_c"], -20.0, season_id)
                self.assertLessEqual(room["indoor_temp_c"], 50.0, season_id)

    def test_t13_scores_within_bounds(self) -> None:
        for payload in self.results.values():
            for room in payload["rooms"]:
                for key in ("temp_score", "insulation_score", "ventilation_score",
                            "comfort_score"):
                    self.assertGreaterEqual(room[key], 0.0, key)
                    self.assertLessEqual(room[key], 100.0, key)

    def test_comfort_is_weighted_sum(self) -> None:
        for payload in self.results.values():
            for room in payload["rooms"]:
                expected = (
                    comfort.WEIGHT_TEMP * room["temp_score"]
                    + comfort.WEIGHT_INSULATION * room["insulation_score"]
                    + comfort.WEIGHT_VENTILATION * room["ventilation_score"]
                )
                self.assertAlmostEqual(room["comfort_score"], expected, places=0)

    # --- T10 ---------------------------------------------------------------

    def test_t10_temperature_inside_band_scores_full(self) -> None:
        self.assertEqual(comfort.temp_score(20.0, 18.0, 22.0), 100.0)
        self.assertEqual(comfort.temp_score(18.0, 18.0, 22.0), 100.0)
        self.assertLess(comfort.temp_score(30.0, 18.0, 22.0), 100.0)
        self.assertLess(comfort.temp_score(10.0, 18.0, 22.0), 100.0)

        # A room whose steady-state temperature sits inside the band scores 100:
        # probe the free-running temperature first, then centre the band on it.
        probe = comfort.compute_room(make_room(), make_vent(), make_season(), make_glazing())
        season = make_season(comfort_min_c=probe["indoor_temp_c"] - 1.0,
                             comfort_max_c=probe["indoor_temp_c"] + 1.0)
        result = comfort.compute_room(make_room(), make_vent(), season, make_glazing())
        self.assertGreaterEqual(result["indoor_temp_c"], season["comfort_min_c"])
        self.assertLessEqual(result["indoor_temp_c"], season["comfort_max_c"])
        self.assertEqual(result["temp_score"], 100.0)

    # --- T11 / T12 ---------------------------------------------------------

    def test_t11_lower_wall_u_scores_better_insulation(self) -> None:
        season, vent, glazing = make_season(), make_vent(), make_glazing()
        well = comfort.compute_room(make_room(wall_u=0.20), vent, season, glazing)
        poor = comfort.compute_room(make_room(wall_u=0.60), vent, season, glazing)
        self.assertGreater(well["insulation_score"], poor["insulation_score"])
        self.assertGreater(well["indoor_temp_c"], poor["indoor_temp_c"])

    def test_t12_more_openable_area_means_more_air(self) -> None:
        # A summer-like target band, so both cases sit below it and the
        # ordering of the score is visible.
        season = make_season(window_open_ratio=1.0, wind_mps=2.0,
                             vent_ach_min=2.0, vent_ach_max=6.0)
        room, glazing = make_room(), make_glazing()
        small = comfort.compute_room(room, make_vent(window_openable_area=1.0),
                                     season, glazing)
        large = comfort.compute_room(room, make_vent(window_openable_area=6.0),
                                     season, glazing)
        self.assertGreater(large["ach_total"], small["ach_total"])
        self.assertGreater(large["ventilation_score"], small["ventilation_score"])

    def test_ventilation_score_is_full_inside_band(self) -> None:
        self.assertEqual(comfort.ventilation_score(1.0, 0.3, 1.0), 100.0)
        self.assertLess(comfort.ventilation_score(0.05, 0.3, 1.0), 100.0)
        self.assertLess(comfort.ventilation_score(5.0, 0.3, 1.0), 100.0)

    def test_insulation_score_bounds(self) -> None:
        self.assertEqual(comfort.insulation_score(0.5 * 40.0, 40.0), 100.0)
        self.assertEqual(comfort.insulation_score(3.0 * 40.0, 40.0), 0.0)
        self.assertEqual(comfort.insulation_score(10.0 * 40.0, 40.0), 0.0)

    # --- T14 / T15 / T16 ---------------------------------------------------

    def test_t14_better_insulation_simulation(self) -> None:
        base = self.results["winter"]["rooms"]
        base_living = next(r for r in base if r["room_id"] == "living")
        sim = comfort.compute_all(self.conn, "winter",
                                  {"living": {"wall_u_scale": 0.6}})
        sim_living = next(r for r in sim["rooms"] if r["room_id"] == "living")
        self.assertTrue(sim["simulated"])
        self.assertGreater(sim_living["insulation_score"], base_living["insulation_score"])
        self.assertGreater(sim_living["indoor_temp_c"], base_living["indoor_temp_c"])
        self.assertLess(sim_living["heating_load_w"], base_living["heating_load_w"])
        # untouched rooms must be identical
        base_other = next(r for r in base if r["room_id"] == "kitchen")
        sim_other = next(r for r in sim["rooms"] if r["room_id"] == "kitchen")
        self.assertEqual(base_other, sim_other)

    def test_t15_more_mechanical_ventilation_simulation(self) -> None:
        base_living = next(r for r in self.results["winter"]["rooms"]
                           if r["room_id"] == "living")
        sim = comfort.compute_all(self.conn, "winter", {"living": {"mech_ach": 1.0}})
        sim_living = next(r for r in sim["rooms"] if r["room_id"] == "living")
        self.assertGreater(sim_living["ach_total"], base_living["ach_total"])
        self.assertLess(sim_living["indoor_temp_c"], base_living["indoor_temp_c"])
        # winter band tops out at 1.0 ACH, so extra cold air costs ventilation score
        self.assertLess(sim_living["ventilation_score"], base_living["ventilation_score"])

    def test_t16_loads_match_temperature_position(self) -> None:
        for season_id, payload in self.results.items():
            season = payload["season"]
            for room in payload["rooms"]:
                t_in = room["indoor_temp_c"]
                if t_in < season["comfort_min_c"]:
                    self.assertGreater(room["heating_load_w"], 0.0, season_id)
                    self.assertEqual(room["cooling_load_w"], 0.0, season_id)
                elif t_in > season["comfort_max_c"]:
                    self.assertGreater(room["cooling_load_w"], 0.0, season_id)
                    self.assertEqual(room["heating_load_w"], 0.0, season_id)
                else:
                    self.assertEqual(room["heating_load_w"], 0.0, season_id)
                    self.assertEqual(room["cooling_load_w"], 0.0, season_id)

    def test_unknown_season_raises(self) -> None:
        with self.assertRaises(KeyError):
            comfort.compute_all(self.conn, "monsoon")


if __name__ == "__main__":
    unittest.main()
