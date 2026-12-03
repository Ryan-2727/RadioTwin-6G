"""CPU-only geometry shared by traffic propagation and direct road sensing."""

import json
from math import dist
from pathlib import Path

SCENE_FILES = Path(__file__).resolve().parents[1] / "shared" / "scenes"
URBAN = json.loads((SCENE_FILES / "urbanGeometry.json").read_text(encoding="utf-8"))
ROUTE = json.loads((SCENE_FILES / "trafficRoute.json").read_text(encoding="utf-8"))
BUILDINGS = [(x, y, width, depth, URBAN["building_base_m"], height)
             for x, y, width, depth, height in URBAN["buildings"]]
Box = tuple[float, float, float, float, float, float]
Point = tuple[float, float, float]


def point_from_record(position: dict) -> Point:
    return position["x"], position["y"], position["z"]


def route_samples() -> list[Point]:
    start, end = (point_from_record(ROUTE[key]) for key in ("start_m", "end_m"))
    length = dist(start, end)
    return [
        tuple(a + (b - a) * (distance / length) for a, b in zip(start, end, strict=True))
        for distance in range(0, int(length) + 1, ROUTE["sample_spacing_m"])
    ]


def check_outdoor(point: Point, name: str) -> None:
    px, py, pz = point
    if pz <= 0:
        raise ValueError(f"{name} must be above the ground (Z > 0 m).")
    if any(abs(px - x) <= w / 2 and abs(py - y) <= d / 2 and bottom <= pz <= bottom + h
           for x, y, w, d, bottom, h in BUILDINGS):
        raise ValueError(f"{name} must be outside the buildings.")


def intersects_building(start: Point, end: Point, box: Box) -> bool:
    """Intersect the line segment with each closed slab of a building box."""
    x, y, width, depth, bottom, height = box
    lower = (x - width / 2, y - depth / 2, bottom)
    upper = (x + width / 2, y + depth / 2, bottom + height)
    enter, leave = 0.0, 1.0
    for origin, destination, low, high in zip(start, end, lower, upper, strict=True):
        direction = destination - origin
        if direction == 0:
            if not low <= origin <= high:
                return False
            continue
        first, last = sorted(((low - origin) / direction, (high - origin) / direction))
        enter, leave = max(enter, first), min(leave, last)
        if enter > leave:
            return False
    return True
