"""Verify the eastbound route, repeated solve and a building-shadow transition."""

import argparse
import json
import math
import platform
from importlib.metadata import version
from pathlib import Path

import numpy as np

from .propagation import C_M_S
from .traffic import ROUTE, trace_traffic
from .verify_rt import DELAY_TOL_NS, GAIN_TOL_DB, POSITION_TOL_M


def verify():
    tx = tuple(ROUTE["default_tx_m"][axis] for axis in ("x", "y", "z"))
    frequency = 3e9
    power = 30
    args = (tx, frequency, power, "iso")
    result = trace_traffic(*args)
    samples = result["samples"]
    repeated = trace_traffic(*args)["samples"]
    assert len(samples) == len(repeated) == 23

    for index, (sample, second) in enumerate(zip(samples, repeated, strict=True)):
        np.testing.assert_allclose(sample["position_m"], [-66 + 6 * index, 3, 2], atol=1e-9, rtol=0)
        assert sample["distance_m"] == 6 * index
        assert sample["time_s"] == 6 * index / 10
        assert sample["position_m"] == second["position_m"]
        assert sample["time_s"] == second["time_s"]
        assert sample["has_los"] == second["has_los"]
        assert [p["kind"] for p in sample["paths"]] == [p["kind"] for p in second["paths"]]
        if not sample["paths"]:
            assert sample["incoherent_power_dbm"] is None and second["incoherent_power_dbm"] is None
            assert sample["first_arrival_ns"] is None and second["first_arrival_ns"] is None
            continue
        expected_delays = []
        for path, repeated_path in zip(sample["paths"], second["paths"], strict=True):
            vertices = path["vertices_m"]
            assert vertices[0] == tx and vertices[-1] == sample["position_m"]
            length = sum(math.dist(a, b) for a, b in zip(vertices, vertices[1:]))
            expected_delays.append(length / C_M_S * 1e9)
            np.testing.assert_allclose(path["delay_ns"], expected_delays[-1], atol=DELAY_TOL_NS, rtol=0)
            np.testing.assert_allclose(path["vertices_m"], repeated_path["vertices_m"], atol=POSITION_TOL_M, rtol=0)
        np.testing.assert_allclose(sample["first_arrival_ns"], min(expected_delays), atol=DELAY_TOL_NS, rtol=0)
        np.testing.assert_allclose(sample["first_arrival_ns"], second["first_arrival_ns"], atol=DELAY_TOL_NS, rtol=0)
        relative_power = sum(10 ** (path["gain_db"] / 10) for path in sample["paths"] if path["gain_db"] is not None)
        np.testing.assert_allclose(sample["incoherent_power_dbm"], power + 10 * math.log10(relative_power),
                                   atol=GAIN_TOL_DB, rtol=0)
        np.testing.assert_allclose(sample["incoherent_power_dbm"], second["incoherent_power_dbm"],
                                   atol=GAIN_TOL_DB, rtol=0)

    visible, blocked = samples[14:16]
    assert visible["has_los"] and not blocked["has_los"]
    assert blocked["paths"] and all(path["kind"] == "Reflection" for path in blocked["paths"])
    lower, upper = (12, 12, 0.24), (28, 28, 19.24)
    blocked_rx = blocked["position_m"]
    point_in_building = tuple(a + 0.7 * (b - a) for a, b in zip(tx, blocked_rx, strict=True))
    assert all(lo < p < hi for lo, p, hi in zip(lower, point_in_building, upper, strict=True))
    assert blocked["incoherent_power_dbm"] < visible["incoherent_power_dbm"]
    assert blocked["first_arrival_ns"] > math.dist(tx, blocked_rx) / C_M_S * 1e9
    return {
        **result,
        "python": platform.python_version(),
        "versions": {name: version(name) for name in ("sionna-rt", "mitsuba", "drjit", "numpy", "scipy")},
        "configuration": {"tx_m": tx, "frequency_hz": frequency, "tx_power_dbm": power, "tx_pattern": "iso"},
        "model": "Quasi-static SISO, LOS plus one specular reflection, V polarization",
        "tolerances": {"position_m": POSITION_TOL_M, "delay_ns": DELAY_TOL_NS, "gain_db": GAIN_TOL_DB},
        "repeat_within_tolerance": True,
        "shadow_case": {
            "visible_index": 14, "blocked_index": 15, "box_lower_m": lower, "box_upper_m": upper,
            "point_on_blocked_direct_segment_m": point_in_building,
            "blocked_free_space_delay_ns": math.dist(tx, blocked_rx) / C_M_S * 1e9,
            "power_change_db": blocked["incoherent_power_dbm"] - visible["incoherent_power_dbm"],
            "delay_change_ns": blocked["first_arrival_ns"] - visible["first_arrival_ns"],
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    evidence = verify()
    if options.output:
        options.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    case = evidence["shadow_case"]
    print(f'{evidence["variant"]}: {len(evidence["samples"])} repeatable snapshots, '
          f'shadow transition {case["power_change_db"]:.2f} dB / {case["delay_change_ns"]:+.2f} ns')
