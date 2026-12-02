"""Quasi-static radio snapshots along the fixed urban eastbound lane."""

import json
import math
from pathlib import Path

from .propagation import MIN_DISTANCE_M
from .ray_tracing import Point, check_outdoor, configure, incoherent_power_dbm, solver_metadata, trace_paths, urban_scene

ROUTE = json.loads((Path(__file__).resolve().parents[1] / "frontend/src/trafficRoute.json").read_text(encoding="utf-8"))


def trace_traffic(tx: Point, frequency_hz: float, tx_power_dbm: float, tx_pattern: str) -> dict:
    check_outdoor(tx, "TX")
    start = tuple(ROUTE["start_m"][axis] for axis in ("x", "y", "z"))
    end = tuple(ROUTE["end_m"][axis] for axis in ("x", "y", "z"))
    spacing = ROUTE["sample_spacing_m"]
    length = math.dist(start, end)
    positions = [
        tuple(a + (b - a) * (distance / length) for a, b in zip(start, end, strict=True))
        for distance in range(0, int(length) + 1, spacing)
    ]
    for index, rx in enumerate(positions):
        check_outdoor(rx, f"Vehicle sample {index + 1}")
        if math.dist(tx, rx) < MIN_DISTANCE_M:
            raise ValueError(f"TX must be at least {MIN_DISTANCE_M:g} m from vehicle sample {index + 1}.")

    scene = urban_scene()
    configure(scene, tx, positions[0], frequency_hz, tx_power_dbm, tx_pattern)
    receiver = scene.get("rx")
    samples = []
    for index, rx in enumerate(positions):
        receiver.position = rx
        paths = trace_paths(scene, tx, rx)
        distance = index * spacing
        samples.append({
            "distance_m": distance, "time_s": distance / ROUTE["speed_m_s"], "position_m": rx,
            "has_los": any(path["kind"] == "Direct" for path in paths),
            "first_arrival_ns": paths[0]["delay_ns"] if paths else None,
            "incoherent_power_dbm": incoherent_power_dbm(paths, tx_power_dbm),
            "paths": paths,
        })
    return {**solver_metadata(), "route": ROUTE, "samples": samples}
