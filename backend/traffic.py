"""Quasi-static radio snapshots along the fixed urban eastbound lane."""

import math

from .propagation import MIN_DISTANCE_M
from .ray_tracing import cached_urban_scene, configure, incoherent_power_dbm, solver_metadata, trace_paths
from .rt_lock import rt_lock
from .urban_geometry import ROUTE, Point, check_outdoor, route_samples


def trace_traffic(tx: Point, frequency_hz: float, tx_power_dbm: float, tx_pattern: str) -> dict:
    check_outdoor(tx, "TX")
    spacing = ROUTE["sample_spacing_m"]
    positions = route_samples()
    for index, rx in enumerate(positions):
        check_outdoor(rx, f"Vehicle sample {index + 1}")
        if math.dist(tx, rx) < MIN_DISTANCE_M:
            raise ValueError(f"TX must be at least {MIN_DISTANCE_M:g} m from vehicle sample {index + 1}.")

    samples = []
    with rt_lock:
        scene = cached_urban_scene()
        configure(scene, tx, positions[0], frequency_hz, tx_power_dbm, tx_pattern)
        receiver = scene.get("rx")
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
