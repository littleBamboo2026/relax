"""HTTP API handlers.

``handle(method, path, query, body, conn)`` is transport-agnostic: it takes
plain values and returns ``(status, payload)``, so it can be unit-tested without
opening a socket. ``server.py`` adapts it to HTTP.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Mapping
from urllib.parse import parse_qs

from . import __version__, comfort, db


class ApiError(Exception):
    """An error that maps onto an HTTP status code."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


# override name -> (minimum, maximum)
_ALLOWED_OVERRIDES: dict[str, tuple[float, float]] = {
    "wall_u_scale": (0.2, 3.0),
    "window_open_ratio": (0.0, 1.0),
    "mech_ach": (0.0, 5.0),
}


def _first(query: Mapping[str, Any] | None, key: str, default: str | None = None) -> str | None:
    """Read the first value of a query parameter."""
    if not query:
        return default
    value = query.get(key)
    if value is None:
        return default
    if isinstance(value, (list, tuple)):
        return str(value[0]) if value else default
    return str(value)


def _json_body(body: Any) -> dict:
    """Parse a JSON request body into a dictionary."""
    if body is None:
        raise ApiError(400, "request body is required")
    if isinstance(body, dict):
        return body
    if isinstance(body, (bytes, bytearray)):
        try:
            text = bytes(body).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ApiError(400, "request body must be UTF-8") from exc
    else:
        text = str(body)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ApiError(400, f"invalid JSON body: {exc.msg}") from exc
    if not isinstance(payload, dict):
        raise ApiError(400, "request body must be a JSON object")
    return payload


def _validate_overrides(conn: sqlite3.Connection, overrides: Any) -> dict:
    """Check simulation overrides against known rooms and value ranges."""
    if not isinstance(overrides, dict):
        raise ApiError(400, "overrides must be an object")
    for room_id, params in overrides.items():
        if db.one(conn, "SELECT id FROM rooms WHERE id = ?", (room_id,)) is None:
            raise ApiError(404, f"unknown room: {room_id}")
        if not isinstance(params, dict):
            raise ApiError(400, f"overrides for {room_id} must be an object")
        for key, value in params.items():
            if key not in _ALLOWED_OVERRIDES:
                raise ApiError(400, f"unsupported override: {key}")
            low, high = _ALLOWED_OVERRIDES[key]
            try:
                number = float(value)
            except (TypeError, ValueError) as exc:
                raise ApiError(400, f"{key} must be a number") from exc
            if not low <= number <= high:
                raise ApiError(400, f"{key} must be between {low} and {high}")
    return overrides


def _villa(conn: sqlite3.Connection) -> dict:
    """Assemble the full scene description used by the frontend."""
    floors = db.rows(conn, "SELECT * FROM floors ORDER BY level")
    rooms = db.rows(conn, "SELECT * FROM rooms ORDER BY floor_id, x")
    vents = {v["room_id"]: v for v in db.rows(conn, "SELECT * FROM ventilation")}
    furnishings = db.rows(conn, "SELECT * FROM furnishings ORDER BY id")

    by_room: dict[str, list[dict]] = {}
    by_balcony: dict[str, list[dict]] = {}
    for item in furnishings:
        if item["room_id"]:
            by_room.setdefault(item["room_id"], []).append(item)
        else:
            by_balcony.setdefault(item["balcony_id"], []).append(item)

    for room in rooms:
        room["ventilation"] = vents.get(room["id"])
        room["furnishings"] = by_room.get(room["id"], [])

    balconies = db.rows(conn, "SELECT * FROM balconies ORDER BY floor_id, id")
    for balcony in balconies:
        balcony["furnishings"] = by_balcony.get(balcony["id"], [])

    yards = db.rows(conn, "SELECT * FROM yards ORDER BY id")
    plants = db.rows(conn, "SELECT * FROM plants ORDER BY id")
    for yard in yards:
        yard["plants"] = [p for p in plants if p["yard_id"] == yard["id"]]

    return {
        "floors": floors,
        "rooms": rooms,
        "balconies": balconies,
        "yards": yards,
        "glazing_types": db.rows(conn, "SELECT * FROM glazing_types"),
        "model": {
            "weights": {
                "temp": comfort.WEIGHT_TEMP,
                "insulation": comfort.WEIGHT_INSULATION,
                "ventilation": comfort.WEIGHT_VENTILATION,
            },
            "ua_best": comfort.UA_BEST,
            "ua_worst": comfort.UA_WORST,
            "infiltration_ach": comfort.INFILTRATION_ACH,
            "k_natural": comfort.K_NATURAL,
            "cross_vent_factor": comfort.CROSS_VENT_FACTOR,
            "heat_recovery_eff": comfort.HEAT_RECOVERY_EFF,
            "temp_sigma_c": comfort.TEMP_SIGMA_C,
            "ceiling_height": comfort.CEILING_HEIGHT,
        },
    }


def _room(conn: sqlite3.Connection, room_id: str) -> dict:
    room = db.one(conn, "SELECT * FROM rooms WHERE id = ?", (room_id,))
    if room is None:
        raise ApiError(404, f"unknown room: {room_id}")
    room["ventilation"] = db.one(
        conn, "SELECT * FROM ventilation WHERE room_id = ?", (room_id,)
    )
    room["furnishings"] = db.rows(
        conn, "SELECT * FROM furnishings WHERE room_id = ? ORDER BY id", (room_id,)
    )
    return room


def handle(method: str, path: str, query: Mapping[str, Any] | str | None = None,
           body: Any = None, conn: sqlite3.Connection | None = None) -> tuple[int, dict]:
    """Route one API request and return ``(status, payload)``.

    Raises :class:`ApiError` for unknown resources (404), malformed input (400)
    and unsupported methods on a known path (405).
    """
    if conn is None:
        raise ApiError(500, "no database connection")
    if isinstance(query, str):
        query = parse_qs(query)
    method = method.upper()

    if path == "/api/health":
        if method != "GET":
            raise ApiError(405, f"method not allowed: {method}")
        return 200, {
            "status": "ok",
            "version": __version__,
            "rooms": db.count(conn, "rooms"),
            "seasons": db.count(conn, "seasons"),
        }

    if path == "/api/villa":
        if method != "GET":
            raise ApiError(405, f"method not allowed: {method}")
        return 200, _villa(conn)

    if path == "/api/seasons":
        if method != "GET":
            raise ApiError(405, f"method not allowed: {method}")
        return 200, {"seasons": db.rows(conn, "SELECT * FROM seasons ORDER BY rowid")}

    if path == "/api/comfort":
        if method != "GET":
            raise ApiError(405, f"method not allowed: {method}")
        season_id = _first(query, "season", "winter") or "winter"
        try:
            return 200, comfort.compute_all(conn, season_id)
        except KeyError as exc:
            raise ApiError(404, f"unknown season: {season_id}") from exc

    if path.startswith("/api/rooms/"):
        if method != "GET":
            raise ApiError(405, f"method not allowed: {method}")
        return 200, _room(conn, path[len("/api/rooms/"):])

    if path == "/api/comfort/simulate":
        if method != "POST":
            raise ApiError(405, f"method not allowed: {method}")
        payload = _json_body(body)
        season_id = str(payload.get("season") or "winter")
        overrides = _validate_overrides(conn, payload.get("overrides") or {})
        try:
            return 200, comfort.compute_all(conn, season_id, overrides)
        except KeyError as exc:
            raise ApiError(404, f"unknown season: {season_id}") from exc

    raise ApiError(404, f"not found: {path}")
