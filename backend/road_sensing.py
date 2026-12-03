"""Quasi-static direct road sensing with controlled zero-Doppler clutter."""

import platform
from dataclasses import asdict, dataclass
from hashlib import sha256
from math import dist, log10
from time import perf_counter
from typing import Literal

import numpy as np

from .isac import CARRIER_HZ, SEED, complex_noise, point_echo, range_doppler_power, search_grid, waveform_metadata
from .ofdm_joint import analyze_spectrum, frequency_response
from .propagation import C_M_S
from .urban_geometry import BUILDINGS, ROUTE, SCENE_FILES, Point, intersects_building, point_from_record, route_samples

RADAR = point_from_record(ROUTE["default_tx_m"])
VEHICLE_POSITIONS = route_samples()
REFERENCE_RANGE_M = 40.0
FRAME_SHAPE = (256, 128)
# Hypothetical roadside point scatterers, with strength relative to the vehicle.
CLUTTER_POINTS = (((-7.0, 8.0, 2.0), 9.0), ((4.0, 7.0, 2.0), 12.0), ((17.0, 7.0, 3.0), 18.0))


@dataclass(frozen=True)
class RoadConfig:
    sample_index: int = 14
    echo_snr_db: float = -16.0
    pfa: float = 0.001
    seed: int = SEED
    include_mti: bool = False
    clutter_source: Literal["analytic", "rt"] = "analytic"


def describe_echo(position: Point, velocity: Point, strength_db: float = 0.0) -> dict:
    distance = dist(RADAR, position)
    radial_speed = sum((origin - target) * speed for origin, target, speed in zip(RADAR, position, velocity)) / distance
    blocking = next((i + 1 for i, building in enumerate(BUILDINGS)
                     if intersects_building(RADAR, position, building)), None)
    return {
        "position_m": position, "range_m": distance, "radial_velocity_m_s": radial_speed,
        "round_trip_delay_s": 2 * distance / C_M_S, "doppler_hz": 2 * radial_speed * CARRIER_HZ / C_M_S,
        "direct_visible": blocking is None, "intersected_building": blocking,
        "reflectivity_db": strength_db,
        "echo_power_db_re_reference": strength_db - 40 * log10(distance / REFERENCE_RANGE_M) if blocking is None else None,
    }


def add_echo(tx, scatterer):
    amplitude = 10 ** (scatterer["echo_power_db_re_reference"] / 20)
    return amplitude * point_echo(tx, scatterer["range_m"], scatterer["radial_velocity_m_s"])


def vehicle_velocity() -> Point:
    first, last = VEHICLE_POSITIONS[0], VEHICLE_POSITIONS[-1]
    return tuple((end - start) * ROUTE["speed_m_s"] / dist(first, last) for start, end in zip(first, last))


def analytic_clutter():
    return [describe_echo(position, (0, 0, 0), strength) for position, strength in CLUTTER_POINTS]


def road_trajectory() -> dict:
    velocity = vehicle_velocity()
    _, speeds, _ = search_grid(*FRAME_SHAPE)
    center = len(speeds) // 2
    samples = []
    for index, position in enumerate(VEHICLE_POSITIONS):
        vehicle = describe_echo(position, velocity)
        samples.append({"time_s": index * ROUTE["sample_spacing_m"] / ROUTE["speed_m_s"], "vehicle": vehicle,
                        "zero_doppler_blind": bool(np.argmin(abs(speeds - vehicle["radial_velocity_m_s"])) == center)})
    return {"mode": "analytic", "radar_position_m": RADAR, "samples": samples, "static_scatterers": analytic_clutter()}


def run_road_sensing(config: RoadConfig, *, rt_clutter=None) -> dict:
    started = perf_counter()
    velocity = vehicle_velocity()
    vehicle = describe_echo(VEHICLE_POSITIONS[config.sample_index], velocity)
    clutter = analytic_clutter() if rt_clutter is None else []
    frame_seed, noise_seed = np.random.SeedSequence(config.seed).spawn(2)
    tx = 1 - 2 * np.random.default_rng(frame_seed).integers(0, 2, FRAME_SHAPE, dtype=np.int8)
    clean_echo = complex_noise(np.random.default_rng(noise_seed), FRAME_SHAPE, config.echo_snr_db)
    if vehicle["direct_visible"]:
        clean_echo += add_echo(tx, vehicle)
    clutter_echo = clean_echo.copy()
    for scatterer in clutter:
        if scatterer["direct_visible"]:
            clutter_echo += add_echo(tx, scatterer)
    if rt_clutter is not None:
        # Scale the exported physical coefficients to the relative vehicle-echo reference.
        scale = rt_clutter["amplitude_scale"]
        clutter_echo += tx * (scale * frequency_response(rt_clutter["paths"], tx.shape[1], synchronize=False))

    clean_power = range_doppler_power(clean_echo, tx)
    clutter_power = range_doppler_power(clutter_echo, tx)
    zero_row = FRAME_SHAPE[0] // 2
    suppressed_power = clutter_power.copy()
    suppressed_power[zero_row, :] = 0
    ranges, velocities, region = search_grid(*FRAME_SHAPE)
    reference = max(clean_power[region].max(), clutter_power[region].max())
    truth_bin = (int(np.argmin(abs(velocities - vehicle["radial_velocity_m_s"]))),
                 int(np.argmin(abs(ranges - vehicle["range_m"]))))
    comparisons = {}
    conditions = [("clean", clean_power, None), ("clutter", clutter_power, None),
                  ("suppressed", suppressed_power, zero_row)]
    if config.include_mti:
        mti_power = range_doppler_power(clutter_echo, tx, subtract_dc=True)
        conditions.append(("mti", mti_power, zero_row))
    for key, power, excluded in conditions:
        spectrum = analyze_spectrum(power, config.pfa, excluded, reference)
        hit = vehicle["direct_visible"] and any(
            (peak["velocity_index"], peak["range_index"]) == truth_bin for peak in spectrum["detections"])
        comparisons[key] = {
            **spectrum, "vehicle_truth_bin_hit": hit,
            "zero_doppler_power_fraction": float(power[zero_row, region[1]].sum() / power[region].sum()),
        }
    settings = asdict(config)
    if not settings["include_mti"]:
        settings.pop("include_mti")
    if settings["clutter_source"] == "analytic":
        settings.pop("clutter_source")
    return {
        "mode": "analytic" if rt_clutter is None else "ray_traced",
        "model": "road-monostatic-static-clutter-v1" if not (config.include_mti or rt_clutter is not None)
                 else "road-monostatic-static-clutter-v7",
        "configuration": settings,
        "metadata": {"python": platform.python_version(), "numpy": np.__version__,
                     "geometry_sha256": sha256((SCENE_FILES / "urbanGeometry.json").read_bytes()).hexdigest(),
                     "elapsed_ms": (perf_counter() - started) * 1e3},
        "route": ROUTE, "radar_position_m": RADAR,
        "time_s": config.sample_index * ROUTE["sample_spacing_m"] / ROUTE["speed_m_s"],
        "vehicle_velocity_m_s": velocity, "vehicle": vehicle, "static_scatterers": clutter,
        "reference_range_m": REFERENCE_RANGE_M, "waveform": waveform_metadata(*FRAME_SHAPE),
        "comparisons": comparisons,
        **({"rt_clutter": rt_clutter} if rt_clutter is not None else {}),
    }
