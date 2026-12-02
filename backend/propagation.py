"""Free-space propagation for isotropic antennas and a one-way link."""

import math
from dataclasses import dataclass

C_M_S = 299_792_458
MIN_DISTANCE_M = 1.0
SCENE_HALF_M = 72
GRID_STEP_M = 3
FSPL_CONSTANT = math.log10(4 * math.pi / C_M_S)


@dataclass(frozen=True)
class LinkResult:
    distance_m: float
    fspl_db: float
    delay_ns: float
    received_power_dbm: float


def _fspl_db(distance_m: float, frequency_hz: float) -> float:
    return 20 * (FSPL_CONSTANT + math.log10(distance_m) + math.log10(frequency_hz))


def free_space_link(
    tx_m: tuple[float, float, float],
    rx_m: tuple[float, float, float],
    frequency_hz: float,
    tx_power_dbm: float,
) -> LinkResult:
    if not math.isfinite(frequency_hz) or frequency_hz <= 0:
        raise ValueError("Frequency must be positive and finite.")
    if not math.isfinite(tx_power_dbm):
        raise ValueError("Transmit power must be finite.")
    distance_m = math.dist(tx_m, rx_m)
    if not math.isfinite(distance_m) or distance_m < MIN_DISTANCE_M:
        raise ValueError(f"TX and RX must be at least {MIN_DISTANCE_M:g} m apart.")
    fspl_db = _fspl_db(distance_m, frequency_hz)
    return LinkResult(distance_m, fspl_db, distance_m / C_M_S * 1e9, tx_power_dbm - fspl_db)


def coverage_grid(
    tx_m: tuple[float, float, float],
    height_m: float,
    frequency_hz: float,
    tx_power_dbm: float,
) -> list[list[float | None]]:
    """Sample cell centers across the scene, with row zero at the north edge."""
    west_center = -SCENE_HALF_M + GRID_STEP_M / 2
    centers = [west_center + offset for offset in range(0, 2 * SCENE_HALF_M, GRID_STEP_M)]
    rows = []
    for y_m in reversed(centers):
        row = []
        for x_m in centers:
            distance_m = math.dist(tx_m, (x_m, y_m, height_m))
            power = None
            if distance_m >= MIN_DISTANCE_M:
                power = tx_power_dbm - _fspl_db(distance_m, frequency_hz)
            row.append(power)
        rows.append(row)
    return rows
