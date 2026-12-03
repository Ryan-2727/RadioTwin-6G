"""Reproduce the independent two-factor OFDM range–Doppler grid experiment."""

import argparse
import json
import platform
from math import sqrt
from pathlib import Path
from random import Random
from statistics import mean

import numpy as np

from .isac import OfdmConfig, run_ofdm


def verify_ofdm() -> dict:
    scenario_seed = 731
    rng = Random(scenario_seed)
    targets = [(rng.uniform(25, 180), rng.uniform(-24, 24)) for _ in range(48)]
    cases = []
    waveform = None
    for subcarriers in (64, 128):
        for symbols in (128, 256):
            range_errors = []
            velocity_errors = []
            for distance, speed in targets:
                result = run_ofdm(OfdmConfig(distance, speed, subcarriers, symbols))
                waveform = result["waveform"]
                peak = result["peak"]
                range_errors.append(peak["range_error_m"])
                velocity_errors.append(peak["velocity_error_m_s"])
                if abs(range_errors[-1]) > result["range_bin_m"] / 2 + 1e-10:
                    raise AssertionError("Noiseless range error exceeded half a bin")
                if abs(velocity_errors[-1]) > result["velocity_bin_m_s"] / 2 + 1e-10:
                    raise AssertionError("Noiseless velocity error exceeded half a bin")
            cases.append({
                "subcarriers": subcarriers, "symbols": symbols,
                "occupied_bandwidth_hz": waveform["occupied_bandwidth_hz"],
                "observation_s": waveform["observation_s"],
                "range_bin_m": result["range_bin_m"], "velocity_bin_m_s": result["velocity_bin_m_s"],
                "range_rmse_m": sqrt(mean(error**2 for error in range_errors)),
                "velocity_rmse_m_s": sqrt(mean(error**2 for error in velocity_errors)),
            })
    for low, high, field in ((0, 2, "range_bin_m"), (1, 3, "range_bin_m"),
                             (0, 1, "velocity_bin_m_s"), (2, 3, "velocity_bin_m_s")):
        if cases[low][field] != 2 * cases[high][field]:
            raise AssertionError(f"Doubling the dimension did not halve {field}")
    return {
        "mode": "analytic", "model": result["model"],
        "python": platform.python_version(), "numpy": np.__version__, "system": platform.platform(),
        "scenario_seed": scenario_seed, "frame_seed": result["metadata"]["seed"],
        "carrier_hz": waveform["carrier_hz"], "subcarrier_spacing_hz": waveform["subcarrier_spacing_hz"],
        "cyclic_prefix_s": waveform["cyclic_prefix_s"], "symbol_period_s": waveform["symbol_period_s"],
        "snr_db": None, "targets": [{"range_m": r, "velocity_m_s": v} for r, v in targets], "cases": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    evidence = verify_ofdm()
    for case in evidence["cases"]:
        print(f'{case["subcarriers"]} x {case["symbols"]}: '
              f'RMSE {case["range_rmse_m"]:.3f} m, {case["velocity_rmse_m_s"]:.3f} m/s')
    if args.output:
        args.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
