"""Run reference scenarios against the installed Sionna RT engine."""

import argparse
import json
import math
import platform
from importlib.metadata import version
from pathlib import Path

import mitsuba as mi
import numpy as np
import sionna.rt as rt

from .ray_tracing import (
    MAP_SAMPLES, MATERIAL_THICKNESS_M, PATH_SAMPLES, TRACE_OPTIONS,
    box_scene, configure, trace_coverage, trace_paths, trace_urban,
)

C = 299_792_458
FREQUENCY = 3e9
POWER = 30
DELAY_TOL_NS = 0.02
GAIN_TOL_DB = 0.02
POSITION_TOL_M = 0.005


def paths_for(scene, tx, rx):
    configure(scene, tx, rx, FREQUENCY, POWER)
    return trace_paths(scene, tx, rx)


def coverage_summary(coverage):
    rows = coverage["received_power_dbm"]
    values = [value for row in rows for value in row if value is not None]
    assert len(rows) == 48 and all(len(row) == 48 for row in rows)
    assert values and all(math.isfinite(value) for value in values)
    return {
        "height_m": coverage["height_m"], "cell_size_m": coverage["cell_size_m"],
        "shape": [48, 48], "sampled_cells": len(values),
        "min_dbm": min(values), "max_dbm": max(values),
    }


def verify():
    empty_tx, empty_rx = (0, 0, 2), (100, 0, 2)
    empty = paths_for(rt.load_scene(), empty_tx, empty_rx)
    assert len(empty) == 1 and empty[0]["kind"] == "Direct"
    expected_delay = 100 / C * 1e9
    expected_gain = -20 * math.log10(4 * math.pi * 100 * FREQUENCY / C)
    np.testing.assert_allclose(empty[0]["delay_ns"], expected_delay, atol=DELAY_TOL_NS, rtol=0)
    np.testing.assert_allclose(empty[0]["gain_db"] + POWER, expected_gain + POWER, atol=GAIN_TOL_DB, rtol=0)

    official = rt.load_scene(rt.scene.simple_street_canyon)
    official_tx, official_rx = (0, 0, 24), (23, 0, 24)
    official_paths = paths_for(official, official_tx, official_rx)
    assert any(path["kind"] == "Reflection" for path in official_paths)
    official_map = trace_coverage(official, official_tx, (23, 0, 2))

    tx, rx = (-10, 0, 4), (10, 0, 4)
    wall_box = (0, 10, 80, 0.5, 0, 14)
    wall = paths_for(box_scene([wall_box]), tx, rx)
    assert [path["kind"] for path in wall] == ["Direct", "Reflection"]
    bounce = (0, 9.75, 4)
    np.testing.assert_allclose(wall[1]["vertices_m"][1], bounce, atol=POSITION_TOL_M, rtol=0)
    expected_bounce_delay = (math.dist(tx, bounce) + math.dist(bounce, rx)) / C * 1e9
    np.testing.assert_allclose(wall[1]["delay_ns"], expected_bounce_delay, atol=DELAY_TOL_NS, rtol=0)
    blocker_box = (0, 0, 2, 4, 0, 12)
    blocked = paths_for(box_scene([blocker_box]), tx, rx)
    assert blocked == []

    urban_tx, urban_rx = (-30, -12, 18), (3, 4, 2)
    urban = trace_urban(urban_tx, urban_rx, FREQUENCY, POWER, "iso")
    repeated = trace_urban(urban_tx, urban_rx, FREQUENCY, POWER, "iso")
    assert urban["paths"] and [p["kind"] for p in urban["paths"]] == [p["kind"] for p in repeated["paths"]]
    for first, second in zip(urban["paths"], repeated["paths"], strict=True):
        np.testing.assert_allclose(first["vertices_m"], second["vertices_m"], atol=POSITION_TOL_M, rtol=0)
        np.testing.assert_allclose(first["delay_ns"], second["delay_ns"], atol=DELAY_TOL_NS, rtol=0)
        np.testing.assert_allclose(first["gain_db"], second["gain_db"], atol=GAIN_TOL_DB, rtol=0)
        np.testing.assert_allclose([first["cir_real"], first["cir_imag"]],
                                   [second["cir_real"], second["cir_imag"]], atol=1e-7, rtol=0)
        expected_delay = sum(math.dist(a, b) for a, b in zip(first["vertices_m"], first["vertices_m"][1:])) / C * 1e9
        np.testing.assert_allclose(first["delay_ns"], expected_delay, atol=DELAY_TOL_NS, rtol=0)
    first_map = np.array(urban["coverage"]["received_power_dbm"], dtype=float)
    second_map = np.array(repeated["coverage"]["received_power_dbm"], dtype=float)
    np.testing.assert_allclose(first_map, second_map, atol=GAIN_TOL_DB, rtol=0, equal_nan=True)
    stronger = trace_urban(urban_tx, urban_rx, FREQUENCY, POWER + 10, "iso")
    stronger_map = np.array(stronger["coverage"]["received_power_dbm"], dtype=float)
    np.testing.assert_allclose(stronger_map, first_map + 10, atol=GAIN_TOL_DB, rtol=0, equal_nan=True)
    dipole = trace_urban(urban_tx, urban_rx, FREQUENCY, POWER, "dipole")
    assert abs(dipole["paths"][0]["gain_db"] - urban["paths"][0]["gain_db"]) > 0.1

    return {
        "python": platform.python_version(), "platform": platform.platform(), "variant": mi.variant(),
        "versions": {name: version(name) for name in ["sionna-rt", "mitsuba", "drjit", "numpy", "scipy"]},
        "frequency_hz": FREQUENCY, "tx_power_dbm": POWER, "antennas": "SISO isotropic V",
        "trace": {**TRACE_OPTIONS, "deterministic_paths": True, "path_samples": PATH_SAMPLES,
                  "map_samples": MAP_SAMPLES, "concrete_thickness_m": MATERIAL_THICKNESS_M},
        "tolerances": {"position_m": POSITION_TOL_M, "delay_ns": DELAY_TOL_NS, "gain_db": GAIN_TOL_DB, "cir": 1e-7},
        "empty_link": {"paths": empty, "expected_delay_ns": 100 / C * 1e9,
                       "received_power_dbm": POWER + empty[0]["gain_db"], "expected_power_dbm": POWER + expected_gain},
        "official_street": {"tx_m": official_tx, "rx_m": official_rx, "paths": official_paths,
                            "coverage": coverage_summary(official_map)},
        "reflecting_wall": {"box_m": wall_box, "paths": wall, "expected_bounce_m": bounce,
                            "expected_reflection_delay_ns": expected_bounce_delay},
        "occluding_wall": {"box_m": blocker_box, "tx_m": tx, "rx_m": rx, "paths": blocked},
        "urban_link": {"tx_m": urban_tx, "rx_m": urban_rx, **urban,
                       "coverage_summary": coverage_summary(urban["coverage"]), "repeat_within_tolerance": True,
                       "map_tx_power_shift_db": 10, "map_rss_shift_within_tolerance_db": GAIN_TOL_DB},
        "urban_dipole_first_path": dipole["paths"][0],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    evidence = verify()
    if args.output:
        args.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f'{evidence["variant"]}: free space, official street, reflection, occlusion, urban repeat and dipole all passed')
