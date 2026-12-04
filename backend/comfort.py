"""Steady-state comfort model: indoor temperature, insulation, ventilation.

Simplified teaching model (see ``docs/design.md`` §6): steady state, no thermal
mass, no latent load, no hourly weather. Absolute numbers are indicative; the
relative trends (better insulation, more ventilation) are self-consistent.

Nothing here writes to the database: results are derived on every request so
they can never drift from the parameters.
"""

from __future__ import annotations

import math
import sqlite3
from typing import Any, Mapping

from . import db

# --- tunable constants (tests may monkeypatch these) ----------------------

RHO_C = 0.335            # W/(K·m³·ACH) = rho * c / 3600, rho=1.2 kg/m³, c=1005 J/(kg·K)
INFILTRATION_ACH = 0.3   # unavoidable leakage, 1/h
K_NATURAL = 20.0         # natural-ventilation calibration constant
CROSS_VENT_FACTOR = 1.6  # bonus when air can cross the room
HEAT_RECOVERY_EFF = 0.8  # mechanical ventilation heat-recovery efficiency
TEMP_SIGMA_C = 6.0       # Gaussian width of the temperature score
UA_BEST = 0.5            # W/(K·m²) -> insulation score 100
UA_WORST = 3.0           # W/(K·m²) -> insulation score 0
WEIGHT_TEMP = 0.45
WEIGHT_INSULATION = 0.30
WEIGHT_VENTILATION = 0.25
CEILING_HEIGHT = 3.0     # metres, used for wall area and volume


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    """Clamp a value into a closed interval."""
    return max(low, min(high, value))


def temp_score(t_in: float, t_min: float, t_max: float) -> float:
    """Score how far the indoor temperature sits from the comfort band."""
    if t_in < t_min:
        deviation = t_min - t_in
    elif t_in > t_max:
        deviation = t_in - t_max
    else:
        deviation = 0.0
    return 100.0 * math.exp(-((deviation / TEMP_SIGMA_C) ** 2))


def insulation_score(ua_env: float, area: float) -> float:
    """Score the envelope: lower heat loss per floor area scores higher."""
    ua_per_area = ua_env / area
    return clamp(100.0 * (UA_WORST - ua_per_area) / (UA_WORST - UA_BEST))


def ventilation_score(ach_total: float, ach_min: float, ach_max: float) -> float:
    """Score the air-change rate against the seasonal target band."""
    if ach_total < ach_min:
        deviation = ach_min - ach_total
    elif ach_total > ach_max:
        deviation = ach_total - ach_max
    else:
        return 100.0
    width = (ach_max - ach_min) + 0.5
    return clamp(100.0 - 100.0 * deviation / width)


def compute_room(room: Mapping[str, Any], vent: Mapping[str, Any],
                 season: Mapping[str, Any], glazing: Mapping[str, Any],
                 overrides: Mapping[str, Any] | None = None) -> dict:
    """Compute temperature, the three sub-scores and the loads for one room.

    ``overrides`` may contain ``wall_u_scale`` (multiplies the wall U-value),
    ``window_open_ratio`` (replaces the seasonal opening ratio) and
    ``mech_ach`` (replaces the mechanical ventilation rate).
    """
    ov = dict(overrides or {})
    wall_u = float(room["wall_u"]) * float(ov.get("wall_u_scale", 1.0))
    window_open_ratio = float(ov.get("window_open_ratio", season["window_open_ratio"]))
    mech_ach = float(ov.get("mech_ach", vent["mech_ach"]))

    area = float(room["area"])
    w = float(room["w"])
    d = float(room["d"])
    volume = area * CEILING_HEIGHT

    # --- envelope ---
    a_wall_net = max(0.0, 2.0 * (w + d) * CEILING_HEIGHT - float(room["window_area"]))
    ua_wall = a_wall_net * wall_u
    ua_window = float(room["window_area"]) * float(glazing["u_value"])
    ua_roof = area * float(room["roof_u"]) if room["roof_exposed"] else 0.0
    ua_floor = area * float(room["floor_u"]) if room["ground_contact"] else 0.0
    ua_env = ua_wall + ua_window + ua_roof + ua_floor

    # --- ventilation ---
    ach_natural = (
        K_NATURAL
        * (float(vent["window_openable_area"]) * window_open_ratio / area)
        * (0.5 + 0.2 * float(season["wind_mps"]))
        * (CROSS_VENT_FACTOR if vent["cross_vent"] else 1.0)
    )
    ach_total = ach_natural + mech_ach + INFILTRATION_ACH
    recovery = HEAT_RECOVERY_EFF if vent["heat_recovery"] else 0.0
    h_vent = RHO_C * volume * (ach_natural + INFILTRATION_ACH + mech_ach * (1.0 - recovery))
    h_total = ua_env + h_vent

    # --- gains and indoor temperature ---
    q_internal = float(room["internal_gain_w"])
    q_solar = (
        float(room["window_area"])
        * float(season["solar_w_m2"])
        * float(glazing["shgc"])
        * float(season["solar_shading"])
    )
    t_out = float(season["outdoor_temp_c"])
    t_in = t_out + (q_internal + q_solar) / h_total

    # --- scores ---
    t_score = temp_score(t_in, float(season["comfort_min_c"]), float(season["comfort_max_c"]))
    i_score = insulation_score(ua_env, area)
    v_score = ventilation_score(ach_total, float(season["vent_ach_min"]),
                                float(season["vent_ach_max"]))
    comfort = (WEIGHT_TEMP * t_score + WEIGHT_INSULATION * i_score
               + WEIGHT_VENTILATION * v_score)

    heating = 0.0
    cooling = 0.0
    if t_in < float(season["comfort_min_c"]):
        heating = h_total * (float(season["comfort_min_c"]) - t_in)
    elif t_in > float(season["comfort_max_c"]):
        cooling = h_total * (t_in - float(season["comfort_max_c"]))

    return {
        "room_id": room["id"],
        "room_name": room["name"],
        "floor_id": room["floor_id"],
        "indoor_temp_c": round(t_in, 2),
        "outdoor_temp_c": round(t_out, 2),
        "temp_score": round(t_score, 1),
        "insulation_score": round(i_score, 1),
        "ventilation_score": round(v_score, 1),
        "comfort_score": round(comfort, 1),
        "ach_total": round(ach_total, 3),
        "ua_env": round(ua_env, 2),
        "h_total": round(h_total, 2),
        "heating_load_w": round(heating, 1),
        "cooling_load_w": round(cooling, 1),
        "breakdown": {
            "ua_wall": round(ua_wall, 2),
            "ua_window": round(ua_window, 2),
            "ua_roof": round(ua_roof, 2),
            "ua_floor": round(ua_floor, 2),
            "ach_natural": round(ach_natural, 3),
            "ach_mech": round(mech_ach, 3),
            "infiltration_ach": INFILTRATION_ACH,
            "h_vent": round(h_vent, 2),
            "q_internal_w": round(q_internal, 1),
            "q_solar_w": round(q_solar, 1),
            "wall_u": round(wall_u, 4),
            "window_open_ratio": round(window_open_ratio, 3),
        },
    }


def load_season(conn: sqlite3.Connection, season_id: str) -> dict | None:
    """Return one season row as a dictionary, or None."""
    return db.one(conn, "SELECT * FROM seasons WHERE id = ?", (season_id,))


def compute_all(conn: sqlite3.Connection, season_id: str,
                overrides: Mapping[str, Mapping[str, Any]] | None = None) -> dict:
    """Compute every room for a season and summarise the result.

    Raises ``KeyError`` when the season does not exist.
    """
    season = load_season(conn, season_id)
    if season is None:
        raise KeyError(season_id)

    glazing = {g["id"]: g for g in db.rows(conn, "SELECT * FROM glazing_types")}
    rooms = db.rows(conn, "SELECT * FROM rooms ORDER BY floor_id, x")
    vents = {v["room_id"]: v for v in db.rows(conn, "SELECT * FROM ventilation")}
    overrides = dict(overrides or {})

    results = []
    for room in rooms:
        results.append(
            compute_room(room, vents[room["id"]], season, glazing[room["glazing"]],
                         overrides.get(room["id"]))
        )

    count = len(results)
    summary = {
        "avg_comfort": round(sum(r["comfort_score"] for r in results) / count, 1),
        "avg_indoor_temp_c": round(sum(r["indoor_temp_c"] for r in results) / count, 2),
        "worst_room": min(results, key=lambda r: r["comfort_score"])["room_id"],
        "best_room": max(results, key=lambda r: r["comfort_score"])["room_id"],
        "total_heating_load_w": round(sum(r["heating_load_w"] for r in results), 1),
        "total_cooling_load_w": round(sum(r["cooling_load_w"] for r in results), 1),
    }

    return {
        "season": season,
        "rooms": results,
        "summary": summary,
        "overrides": overrides,
        "simulated": bool(overrides),
    }
