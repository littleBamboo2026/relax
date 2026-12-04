"""Seed data for the relax villa.

A three-storey holiday villa: 6 rooms, 3 balconies, front and back yards with
lawn and plants. Coordinates are metres.

* Rooms and balconies are positioned in world space (x east-west, z depth with
  +z towards the front, y up).
* Furnishings use **owner-local** coordinates: the origin is the owner's minimum
  corner and y is measured from its floor.
* Plants use world coordinates and must stay inside their yard.
"""

from __future__ import annotations

import sqlite3

# --- reference data -------------------------------------------------------

GLAZING = [
    ("double", "双层中空玻璃", 2.8, 0.70),
    ("triple", "三层中空玻璃", 1.8, 0.60),
    ("low-e", "Low-E 镀膜玻璃", 1.5, 0.45),
]

SEASONS = [
    # id, name, name_en, outdoor_temp_c, humidity, solar_w_m2, wind_mps,
    # comfort_min_c, comfort_max_c, window_open_ratio, solar_shading,
    # vent_ach_min, vent_ach_max
    ("spring", "春", "Spring", 16.0, 60.0, 300.0, 2.5, 20.0, 25.0, 0.6, 0.70, 1.0, 3.0),
    ("summer", "夏", "Summer", 32.0, 70.0, 450.0, 2.0, 23.0, 27.0, 1.0, 0.25, 2.0, 6.0),
    ("autumn", "秋", "Autumn", 12.0, 65.0, 250.0, 3.0, 19.0, 24.0, 0.4, 0.80, 0.8, 2.5),
    ("winter", "冬", "Winter", -2.0, 50.0, 150.0, 3.5, 18.0, 22.0, 0.1, 0.90, 0.3, 1.0),
]

# --- structure ------------------------------------------------------------

FLOORS = [
    # id, level, name, base_y, height
    (1, 1, "一层", 0.0, 3.0),
    (2, 2, "二层", 3.0, 3.0),
    (3, 3, "三层", 6.0, 3.0),
]

ROOMS = [
    # id, floor_id, name, name_en, room_type, x, z, w, d, wall_u, glazing,
    # window_area, roof_exposed, roof_u, ground_contact, floor_u,
    # internal_gain_w, occupancy
    ("living", 1, "客厅", "Living Room", "living", -5.0, -4.0, 5.0, 8.0,
     0.35, "double", 12.0, 0, 0.20, 1, 0.25, 600.0, 4),
    ("kitchen", 1, "厨房", "Kitchen", "kitchen", 0.0, -4.0, 5.0, 8.0,
     0.35, "double", 6.0, 0, 0.20, 1, 0.25, 900.0, 2),
    ("master", 2, "主卧", "Master Bedroom", "bedroom", -5.0, -4.0, 5.0, 8.0,
     0.30, "double", 8.0, 0, 0.20, 0, 0.25, 250.0, 2),
    ("guest", 2, "次卧", "Guest Bedroom", "bedroom", 0.0, -4.0, 5.0, 8.0,
     0.30, "double", 7.0, 0, 0.20, 0, 0.25, 200.0, 2),
    ("study", 3, "书房", "Study", "study", -5.0, -4.0, 5.0, 8.0,
     0.28, "triple", 6.0, 1, 0.20, 0, 0.25, 300.0, 1),
    ("sunroom", 3, "阳光房", "Sunroom", "sunroom", 0.0, -4.0, 5.0, 8.0,
     0.45, "triple", 16.0, 1, 0.18, 0, 0.25, 150.0, 2),
]

VENTILATION = [
    # room_id, window_openable_area, door_area, mech_ach, cross_vent,
    # heat_recovery, notes
    ("living", 5.0, 2.0, 0.0, 1, 0, "南北通透，大落地窗"),
    ("kitchen", 2.0, 2.0, 0.8, 0, 0, "排油烟机补风，无热回收"),
    ("master", 3.0, 2.0, 0.5, 1, 1, "带热回收新风"),
    ("guest", 3.0, 2.0, 0.5, 1, 1, "带热回收新风"),
    ("study", 2.5, 2.0, 0.4, 1, 1, "带热回收新风"),
    ("sunroom", 6.0, 2.0, 0.0, 1, 0, "全开敞玻璃房"),
]

BALCONIES = [
    # id, floor_id, name, orientation, x, z, w, d
    ("balcony_master", 2, "主卧阳台", "south", -5.0, 4.0, 5.0, 1.8),
    ("balcony_guest", 2, "次卧阳台", "north", 0.0, -5.8, 5.0, 1.8),
    ("balcony_sunroom", 3, "阳光房阳台", "south", 0.0, 4.0, 5.0, 1.8),
]

YARDS = [
    # id, name, x, z, w, d
    ("yard_front", "前院", -10.0, 5.8, 20.0, 8.2),
    ("yard_back", "后院", -10.0, -14.0, 20.0, 8.2),
]

PLANTS = [
    # yard_id, name, kind, x, z, height, canopy_radius, color, bloom_season
    ("yard_front", "香樟", "tree", -7.5, 11.5, 6.0, 2.2, "#4f7f4a", ""),
    ("yard_front", "桂花", "tree", 7.0, 12.0, 5.5, 2.0, "#5a8a50", "autumn"),
    ("yard_front", "樱花", "tree", -4.5, 8.4, 4.0, 1.5, "#4f7f4a", "spring"),
    ("yard_front", "黄杨", "shrub", 3.0, 6.6, 0.9, 0.6, "#5d8f55", ""),
    ("yard_front", "黄杨", "shrub", 4.2, 6.6, 0.9, 0.6, "#5d8f55", ""),
    ("yard_front", "黄杨", "shrub", -2.2, 6.4, 0.9, 0.6, "#5d8f55", ""),
    ("yard_front", "黄杨", "shrub", 2.2, 6.4, 0.9, 0.6, "#5d8f55", ""),
    ("yard_front", "郁金香", "flower", -1.6, 9.5, 0.4, 0.3, "#e87a9a", "spring"),
    ("yard_front", "向日葵", "flower", 1.6, 9.5, 0.4, 0.3, "#f2c14e", "summer"),
    ("yard_front", "郁金香", "flower", -1.6, 11.5, 0.4, 0.3, "#e87a9a", "spring"),
    ("yard_front", "绣球", "flower", 1.6, 11.5, 0.4, 0.3, "#c96bd6", "summer"),
    ("yard_front", "向日葵", "flower", 5.5, 9.0, 0.4, 0.3, "#f2c14e", "summer"),
    ("yard_front", "郁金香", "flower", -5.5, 9.0, 0.4, 0.3, "#e87a9a", "spring"),
    ("yard_back", "银杏", "tree", -7.2, -11.2, 7.0, 2.6, "#4f7f4a", "autumn"),
    ("yard_back", "香樟", "tree", 7.2, -11.4, 6.0, 2.2, "#4f7f4a", ""),
    ("yard_back", "红枫", "tree", 0.5, -12.6, 5.0, 1.4, "#4f7f4a", "autumn"),
    ("yard_back", "黄杨", "shrub", -3.0, -6.6, 0.9, 0.6, "#5d8f55", ""),
    ("yard_back", "黄杨", "shrub", -4.2, -6.6, 0.9, 0.6, "#5d8f55", ""),
    ("yard_back", "黄杨", "shrub", 3.2, -6.8, 0.9, 0.6, "#5d8f55", ""),
    ("yard_back", "黄杨", "shrub", 5.0, -7.2, 0.9, 0.6, "#5d8f55", ""),
    ("yard_back", "雏菊", "flower", -2.0, -9.0, 0.4, 0.3, "#f4f1de", "spring"),
    ("yard_back", "薰衣草", "flower", 2.0, -9.5, 0.4, 0.3, "#9b8ac4", "summer"),
    ("yard_back", "雏菊", "flower", -6.0, -8.5, 0.4, 0.3, "#f4f1de", "spring"),
    ("yard_back", "薰衣草", "flower", 6.0, -9.0, 0.4, 0.3, "#9b8ac4", "summer"),
]


def _item(owner_kind: str, owner_id: str, name: str, category: str,
          x: float, y: float, z: float, w: float, h: float, d: float,
          color: str, rotation_y: float = 0.0) -> tuple:
    """Build one furnishings row for a room or a balcony."""
    return (
        owner_id if owner_kind == "room" else None,
        owner_id if owner_kind == "balcony" else None,
        name, category, x, y, z, w, h, d, color, rotation_y,
    )


FURNISHINGS = [
    # --- living room (客厅) ---
    _item("room", "living", "三人沙发", "sofa", 0.4, 0.0, 0.5, 2.4, 0.85, 0.95, "#6b7a8f"),
    _item("room", "living", "茶几", "table", 1.2, 0.0, 1.9, 1.2, 0.42, 0.6, "#8a5a3b"),
    _item("room", "living", "地毯", "rug", 0.6, 0.0, 1.3, 3.0, 0.02, 2.2, "#c9b79c"),
    _item("room", "living", "单人沙发", "sofa", 3.6, 0.0, 2.0, 0.9, 0.85, 0.9, "#a0522d"),
    _item("room", "living", "电视柜", "cabinet", 0.6, 0.0, 7.3, 2.0, 0.5, 0.45, "#3b3b3b"),
    _item("room", "living", "电视", "tv", 0.9, 0.5, 7.4, 1.4, 0.8, 0.08, "#111111"),
    _item("room", "living", "落地灯", "lamp", 4.3, 0.0, 0.5, 0.35, 1.6, 0.35, "#f2d16b"),
    _item("room", "living", "盆栽", "plant", 4.2, 0.0, 7.2, 0.5, 1.2, 0.5, "#3f7d4a"),
    _item("room", "living", "餐桌", "table", 2.4, 0.0, 4.8, 1.6, 0.75, 0.9, "#9c6b43"),
    _item("room", "living", "餐椅", "chair", 2.6, 0.0, 4.1, 0.45, 0.9, 0.45, "#7a5a3a"),
    _item("room", "living", "餐椅", "chair", 3.4, 0.0, 4.1, 0.45, 0.9, 0.45, "#7a5a3a"),
    # --- kitchen (厨房) ---
    _item("room", "kitchen", "橱柜", "counter", 0.2, 0.0, 0.2, 1.6, 0.9, 0.6, "#d9d4cc"),
    _item("room", "kitchen", "灶台", "appliance", 1.9, 0.0, 0.2, 0.7, 0.92, 0.6, "#2f2f2f"),
    _item("room", "kitchen", "橱柜", "counter", 2.7, 0.0, 0.2, 1.5, 0.9, 0.6, "#d9d4cc"),
    _item("room", "kitchen", "冰箱", "appliance", 4.2, 0.0, 0.2, 0.7, 1.8, 0.7, "#e6e9ec"),
    _item("room", "kitchen", "中岛", "counter", 1.4, 0.0, 3.0, 2.2, 0.9, 0.9, "#b8a58a"),
    _item("room", "kitchen", "吧凳", "chair", 1.7, 0.0, 2.4, 0.4, 0.7, 0.4, "#5c4a3a"),
    _item("room", "kitchen", "吧凳", "chair", 2.5, 0.0, 2.4, 0.4, 0.7, 0.4, "#5c4a3a"),
    _item("room", "kitchen", "置物架", "shelf", 0.2, 0.0, 7.3, 1.6, 1.8, 0.4, "#7a6a58"),
    # --- master bedroom (主卧) ---
    _item("room", "master", "双人床", "bed", 1.6, 0.0, 0.4, 1.8, 0.55, 2.1, "#e8e2d6"),
    _item("room", "master", "床头柜", "cabinet", 0.9, 0.0, 0.4, 0.5, 0.5, 0.45, "#8a6a4b"),
    _item("room", "master", "床头柜", "cabinet", 3.5, 0.0, 0.4, 0.5, 0.5, 0.45, "#8a6a4b"),
    _item("room", "master", "地毯", "rug", 1.2, 0.0, 2.7, 2.6, 0.02, 1.8, "#d8c9b5"),
    _item("room", "master", "衣柜", "cabinet", 4.2, 0.0, 3.0, 0.6, 2.1, 2.0, "#6d5a48"),
    _item("room", "master", "斗柜", "cabinet", 0.3, 0.0, 5.0, 1.4, 0.8, 0.5, "#8a6a4b"),
    _item("room", "master", "休闲椅", "sofa", 3.4, 0.0, 6.4, 0.8, 0.8, 0.8, "#b5651d"),
    _item("room", "master", "盆栽", "plant", 4.3, 0.0, 7.2, 0.45, 1.1, 0.45, "#3f7d4a"),
    # --- guest bedroom (次卧) ---
    _item("room", "guest", "单人床", "bed", 0.5, 0.0, 0.4, 1.0, 0.5, 2.0, "#dfe7ee"),
    _item("room", "guest", "单人床", "bed", 3.5, 0.0, 0.4, 1.0, 0.5, 2.0, "#dfe7ee"),
    _item("room", "guest", "床头柜", "cabinet", 2.2, 0.0, 0.4, 0.5, 0.5, 0.45, "#8a6a4b"),
    _item("room", "guest", "书桌", "desk", 0.3, 0.0, 6.9, 1.4, 0.75, 0.6, "#9c6b43"),
    _item("room", "guest", "椅子", "chair", 0.8, 0.0, 6.2, 0.45, 0.9, 0.45, "#7a5a3a"),
    _item("room", "guest", "衣柜", "cabinet", 4.2, 0.0, 3.0, 0.6, 2.1, 1.8, "#6d5a48"),
    _item("room", "guest", "地毯", "rug", 1.4, 0.0, 3.2, 2.2, 0.02, 1.6, "#c9d6df"),
    # --- study (书房) ---
    _item("room", "study", "书桌", "desk", 0.4, 0.0, 0.5, 1.8, 0.75, 0.8, "#9c6b43"),
    _item("room", "study", "办公椅", "chair", 1.0, 0.0, 1.5, 0.5, 0.95, 0.5, "#3b3b3b"),
    _item("room", "study", "书架", "shelf", 4.3, 0.0, 0.6, 0.5, 2.0, 1.6, "#7a6a58"),
    _item("room", "study", "书架", "shelf", 4.3, 0.0, 2.4, 0.5, 2.0, 1.6, "#7a6a58"),
    _item("room", "study", "阅读椅", "sofa", 1.0, 0.0, 5.5, 0.85, 0.85, 0.85, "#8f5a3c"),
    _item("room", "study", "落地灯", "lamp", 0.4, 0.0, 6.5, 0.35, 1.6, 0.35, "#f2d16b"),
    _item("room", "study", "盆栽", "plant", 3.9, 0.0, 7.2, 0.5, 1.2, 0.5, "#3f7d4a"),
    # --- sunroom (阳光房) ---
    _item("room", "sunroom", "沙发", "sofa", 0.5, 0.0, 0.5, 2.2, 0.8, 0.9, "#7d8c6b"),
    _item("room", "sunroom", "茶几", "table", 1.0, 0.0, 2.0, 1.1, 0.42, 0.6, "#8a5a3b"),
    _item("room", "sunroom", "地毯", "rug", 0.6, 0.0, 1.4, 2.6, 0.02, 2.0, "#e0d6c3"),
    _item("room", "sunroom", "盆栽", "plant", 4.2, 0.0, 0.6, 0.5, 1.4, 0.5, "#3f7d4a"),
    _item("room", "sunroom", "盆栽", "plant", 4.2, 0.0, 2.2, 0.5, 1.4, 0.5, "#4a8f5a"),
    _item("room", "sunroom", "躺椅", "bed", 1.2, 0.0, 5.5, 1.9, 0.5, 0.8, "#e6dcc8"),
    _item("room", "sunroom", "茶桌", "table", 2.8, 0.0, 6.8, 0.8, 0.6, 0.8, "#9c6b43"),
    _item("room", "sunroom", "盆栽", "plant", 4.2, 0.0, 6.8, 0.5, 1.4, 0.5, "#3f7d4a"),
    # --- balconies ---
    _item("balcony", "balcony_master", "阳台椅", "chair", 0.4, 0.0, 0.5, 0.5, 0.85, 0.5, "#b5651d"),
    _item("balcony", "balcony_master", "小圆桌", "table", 1.2, 0.0, 0.6, 0.6, 0.55, 0.6, "#8a5a3b"),
    _item("balcony", "balcony_master", "阳台盆栽", "plant", 4.2, 0.0, 0.6, 0.5, 0.9, 0.5, "#3f7d4a"),
    _item("balcony", "balcony_guest", "阳台椅", "chair", 3.6, 0.0, 0.6, 0.5, 0.85, 0.5, "#b5651d"),
    _item("balcony", "balcony_guest", "阳台盆栽", "plant", 0.4, 0.0, 0.6, 0.5, 0.9, 0.5, "#3f7d4a"),
    _item("balcony", "balcony_sunroom", "阳台椅", "chair", 0.5, 0.0, 0.6, 0.5, 0.85, 0.5, "#7d8c6b"),
    _item("balcony", "balcony_sunroom", "阳台椅", "chair", 1.4, 0.0, 0.6, 0.5, 0.85, 0.5, "#7d8c6b"),
    _item("balcony", "balcony_sunroom", "阳台盆栽", "plant", 4.2, 0.0, 0.6, 0.5, 0.9, 0.5, "#3f7d4a"),
]

_TABLES_IN_DELETE_ORDER = (
    "furnishings", "plants", "yards", "balconies", "ventilation",
    "rooms", "floors", "seasons", "glazing_types",
)


def seed_all(conn: sqlite3.Connection) -> None:
    """Reset and repopulate every table inside a single transaction."""
    with conn:
        for table in _TABLES_IN_DELETE_ORDER:
            conn.execute(f"DELETE FROM {table}")

        conn.executemany(
            "INSERT INTO glazing_types (id, label, u_value, shgc) VALUES (?, ?, ?, ?)",
            GLAZING,
        )
        conn.executemany(
            "INSERT INTO floors (id, level, name, base_y, height) VALUES (?, ?, ?, ?, ?)",
            FLOORS,
        )
        conn.executemany(
            """INSERT INTO rooms (id, floor_id, name, name_en, room_type, x, z, w, d, area,
                                  wall_u, glazing, window_area, roof_exposed, roof_u,
                                  ground_contact, floor_u, internal_gain_w, occupancy)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[7] * r[8],
                 r[9], r[10], r[11], r[12], r[13], r[14], r[15], r[16], r[17])
                for r in ROOMS
            ],
        )
        conn.executemany(
            """INSERT INTO ventilation (room_id, window_openable_area, door_area, mech_ach,
                                        cross_vent, heat_recovery, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            VENTILATION,
        )
        conn.executemany(
            """INSERT INTO balconies (id, floor_id, name, orientation, x, z, w, d)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            BALCONIES,
        )
        conn.executemany(
            "INSERT INTO yards (id, name, x, z, w, d) VALUES (?, ?, ?, ?, ?, ?)",
            YARDS,
        )
        conn.executemany(
            """INSERT INTO plants (yard_id, name, kind, x, z, height, canopy_radius, color, bloom_season)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            PLANTS,
        )
        conn.executemany(
            """INSERT INTO furnishings (room_id, balcony_id, name, category, x, y, z, w, h, d,
                                        color, rotation_y)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            FURNISHINGS,
        )
        conn.executemany(
            """INSERT INTO seasons (id, name, name_en, outdoor_temp_c, humidity, solar_w_m2,
                                   wind_mps, comfort_min_c, comfort_max_c, window_open_ratio,
                                   solar_shading, vent_ach_min, vent_ach_max)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            SEASONS,
        )
