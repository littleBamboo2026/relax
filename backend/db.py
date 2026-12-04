"""SQLite connection, schema and seeding entry points.

Only the standard library is used, so the project runs with a bare
``python3 -m backend.server`` and no dependency installation.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = REPO_ROOT / "data" / "relax.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS glazing_types (
    id      TEXT PRIMARY KEY,
    label   TEXT NOT NULL,
    u_value REAL NOT NULL,
    shgc    REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS floors (
    id     INTEGER PRIMARY KEY,
    level  INTEGER NOT NULL UNIQUE,
    name   TEXT NOT NULL,
    base_y REAL NOT NULL,
    height REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS rooms (
    id              TEXT PRIMARY KEY,
    floor_id        INTEGER NOT NULL REFERENCES floors(id),
    name            TEXT NOT NULL,
    name_en         TEXT NOT NULL,
    room_type       TEXT NOT NULL,
    x               REAL NOT NULL,
    z               REAL NOT NULL,
    w               REAL NOT NULL,
    d               REAL NOT NULL,
    area            REAL NOT NULL,
    wall_u          REAL NOT NULL,
    glazing         TEXT NOT NULL REFERENCES glazing_types(id),
    window_area     REAL NOT NULL,
    roof_exposed    INTEGER NOT NULL DEFAULT 0,
    roof_u          REAL NOT NULL DEFAULT 0,
    ground_contact  INTEGER NOT NULL DEFAULT 0,
    floor_u         REAL NOT NULL DEFAULT 0,
    internal_gain_w REAL NOT NULL DEFAULT 0,
    occupancy       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ventilation (
    room_id              TEXT PRIMARY KEY REFERENCES rooms(id),
    window_openable_area REAL NOT NULL,
    door_area            REAL NOT NULL,
    mech_ach             REAL NOT NULL DEFAULT 0,
    cross_vent           INTEGER NOT NULL DEFAULT 0,
    heat_recovery        INTEGER NOT NULL DEFAULT 0,
    notes                TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS balconies (
    id          TEXT PRIMARY KEY,
    floor_id    INTEGER NOT NULL REFERENCES floors(id),
    name        TEXT NOT NULL,
    orientation TEXT NOT NULL,
    x           REAL NOT NULL,
    z           REAL NOT NULL,
    w           REAL NOT NULL,
    d           REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS yards (
    id   TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    x    REAL NOT NULL,
    z    REAL NOT NULL,
    w    REAL NOT NULL,
    d    REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS plants (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    yard_id       TEXT NOT NULL REFERENCES yards(id),
    name          TEXT NOT NULL,
    kind          TEXT NOT NULL,
    x             REAL NOT NULL,
    z             REAL NOT NULL,
    height        REAL NOT NULL,
    canopy_radius REAL NOT NULL,
    color         TEXT NOT NULL,
    bloom_season  TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS furnishings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id    TEXT REFERENCES rooms(id),
    balcony_id TEXT REFERENCES balconies(id),
    name       TEXT NOT NULL,
    category   TEXT NOT NULL,
    x          REAL NOT NULL,
    y          REAL NOT NULL,
    z          REAL NOT NULL,
    w          REAL NOT NULL,
    h          REAL NOT NULL,
    d          REAL NOT NULL,
    color      TEXT NOT NULL,
    rotation_y REAL NOT NULL DEFAULT 0,
    CHECK ((room_id IS NOT NULL) != (balcony_id IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS seasons (
    id                TEXT PRIMARY KEY,
    name              TEXT NOT NULL,
    name_en           TEXT NOT NULL,
    outdoor_temp_c    REAL NOT NULL,
    humidity          REAL NOT NULL,
    solar_w_m2        REAL NOT NULL,
    wind_mps          REAL NOT NULL,
    comfort_min_c     REAL NOT NULL,
    comfort_max_c     REAL NOT NULL,
    window_open_ratio REAL NOT NULL,
    solar_shading     REAL NOT NULL,
    vent_ach_min      REAL NOT NULL,
    vent_ach_max      REAL NOT NULL
);
"""


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with dict-like rows and foreign keys enabled."""
    path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """Create every table if it does not exist yet."""
    conn.executescript(SCHEMA)
    conn.commit()


def ensure_seeded(conn: sqlite3.Connection) -> sqlite3.Connection:
    """Create the schema and insert seed data when the database is empty."""
    init_schema(conn)
    count = conn.execute("SELECT COUNT(*) AS n FROM floors").fetchone()["n"]
    if count == 0:
        from . import seed  # imported lazily to avoid a circular import

        seed.seed_all(conn)
    return conn


def rows(conn: sqlite3.Connection, sql: str, params: Sequence[Any] = ()) -> list[dict]:
    """Run a query and return plain dictionaries."""
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def one(conn: sqlite3.Connection, sql: str, params: Sequence[Any] = ()) -> dict | None:
    """Run a query and return the first row as a dictionary, or None."""
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row is not None else None


def count(conn: sqlite3.Connection, table: str) -> int:
    """Return the number of rows in a table."""
    return int(conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"])


def insert_many(conn: sqlite3.Connection, sql: str, values: Iterable[Sequence[Any]]) -> None:
    """Insert many rows inside one transaction."""
    with conn:
        conn.executemany(sql, list(values))
