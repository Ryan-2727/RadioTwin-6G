"""Reproduce the v7 sensing comparisons and, optionally, solve actual CUDA CIRs."""

import argparse
import json
import math
import platform
from itertools import pairwise
from pathlib import Path

import numpy as np

from .api import JointOfdmRequest, RoadSensingRequest, RtChannelRequest, estimate_joint_ofdm, estimate_road_ofdm
from .isac import OfdmConfig, run_ofdm
from .ofdm_joint import cfar_threshold, peak_mask
from .road_sensing import RoadConfig, run_road_sensing


def verify_processing():
    modes = ("ca", "os", "go", "so")
    rng = np.random.default_rng(173)
    noise_cells = 80 * 64**2
    false_alarms = dict.fromkeys(modes, 0)
    for _ in range(80):
        noise = rng.exponential(size=(64, 64))
        for mode in modes:
            false_alarms[mode] += int(np.count_nonzero(noise > cfar_threshold(noise, 0.001, mode)))
    assert all(abs(hits / noise_cells - 0.001) < 0.00025 for hits in false_alarms.values())
    adjacent = np.ones((16, 16))
    adjacent[8, 8], adjacent[8, 10] = 18, 100
    near_interference = {mode: bool(peak_mask(adjacent, cfar_threshold(adjacent, 0.001, mode))[8, 8]) for mode in modes}
    assert near_interference == {"ca": False, "os": True, "go": False, "so": True}

    peak = run_ofdm(OfdmConfig(range_m=82, velocity_m_s=-11, window="hann", interpolate=True))["peak"]
    reductions = {}
    trial_seeds = list(range(20261203, 20261235))
    for index in (10, 14, 15):
        hits = dict.fromkeys(("clean", "clutter", "suppressed", "mti"), 0)
        for seed in trial_seeds:
            case = run_road_sensing(RoadConfig(sample_index=index, seed=seed, include_mti=True))
            for key, comparison in case["comparisons"].items():
                hits[key] += int(comparison["vehicle_truth_bin_hit"])
        reductions[index] = {"radial_velocity_m_s": case["vehicle"]["radial_velocity_m_s"], "truth_bin_hits": hits}
    assert reductions[10]["truth_bin_hits"]["mti"] == 0
    assert reductions[14]["truth_bin_hits"]["mti"] >= 30
    assert reductions[15]["truth_bin_hits"]["mti"] == 0
    return {"python": platform.python_version(), "numpy": np.__version__, "cfar_noise_seed": 173,
            "nominal_pfa": 0.001, "noise_cells": noise_cells, "false_alarms": false_alarms,
            "weak_target_detected": near_interference, "interpolated_example": peak,
            "road_trial_seeds": trial_seeds, "road": reductions}


def verify_coupling():
    from .ray_tracing import trace_urban

    tx, rx = (-7, 35, 13), (18, 3, 2)
    base = trace_urban(tx, rx, 24e9, 30, "iso", include_coverage=False, include_channel_metrics=True)
    deep = trace_urban(tx, rx, 24e9, 30, "iso", include_coverage=False, max_depth=3)
    wedge = trace_urban(tx, rx, 24e9, 30, "iso", include_coverage=False, max_depth=3, diffraction=True)
    assert any(len(path["vertices_m"]) == 5 for path in deep["paths"])
    assert not any(path["kind"] == "Diffraction" for path in deep["paths"])
    assert any(path["kind"] == "Diffraction" for path in wedge["paths"])
    for result in (base, deep, wedge):
        paths = result["paths"]
        for path in paths:
            expected = math.fsum(math.dist(a, b) for a, b in pairwise(path["vertices_m"])) / 299792458 * 1e9
            assert abs(path["delay_ns"] - expected) < 0.02
        coeffs = np.array([complex(path["cir_real"], path["cir_imag"]) for path in paths])
        delays = np.array([path["delay_ns"] for path in paths])
        weights = abs(coeffs)**2
        coherent = 30 + 20 * np.log10(abs(coeffs.sum()))
        rms = np.sqrt(np.average((delays - np.average(delays, weights=weights))**2, weights=weights))
        np.testing.assert_allclose([result["coherent_power_dbm"], result["rms_delay_spread_ns"]],
                                   [coherent, rms], rtol=0, atol=1e-9)

    link = RtChannelRequest(tx=dict(zip("xyz", tx)), rx=dict(zip("xyz", rx)), max_depth=3)
    joint = estimate_joint_ofdm(JointOfdmRequest(targets=[], rt_channel=link, eb_n0_db=None, modulation="16qam"))
    assert joint["mode"] == "ray_traced"
    assert joint["communication"]["bit_errors"] == joint["communication"]["channel"]["ls_mse"] == 0
    noisy = estimate_joint_ofdm(JointOfdmRequest(targets=[], rt_channel=link, eb_n0_db=4, modulation="16qam"))
    assert 0 < noisy["communication"]["ber"] < 0.5
    assert noisy["communication"]["channel"]["ls_mse"] > 0

    road = estimate_road_ofdm(RoadSensingRequest(clutter_source="rt", include_mti=True))
    paths = road["rt_clutter"]["paths"]
    assert paths and road["mode"] == "ray_traced"
    for path in paths:
        assert path["kind"] == "Reflection"
        start, bounce, end = path["vertices_m"]
        assert start == end == tx
        assert abs(path["delay_ns"] - 2 * math.dist(start, bounce) / 299792458 * 1e9) < 0.02
    assert road["comparisons"]["mti"]["zero_doppler_power_fraction"] < 1e-25
    return {"cuda_variant": base["variant"], "engine": base["engine"], "frequency_hz": 24e9,
            "tx_m": tx, "rx_m": rx, "tx_power_dbm": 30, "depth_1": base, "depth_3": deep, "depth_3_diffraction": wedge,
            "noiseless_communication": joint["communication"], "noisy_communication": noisy["communication"],
            "rt_clutter": road["rt_clutter"], "road_zero_doppler_fractions":
                {key: row["zero_doppler_power_fraction"] for key, row in road["comparisons"].items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rt", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    evidence = verify_processing()
    print(json.dumps({key: evidence[key] for key in ("false_alarms", "weak_target_detected", "road")}))
    if args.rt:
        evidence["rt"] = verify_coupling()
        print(json.dumps({key: evidence["rt"][key] for key in ("cuda_variant", "noiseless_communication", "noisy_communication",
                                                             "road_zero_doppler_fractions")}))
    if args.output:
        args.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
