"""Record zero, one, separated and sub-bin target controls for research V1.6."""

import argparse
import json
from pathlib import Path

from .isac import search_grid
from .ofdm_joint import JointConfig, PointTarget, run_joint


def verify():
    shape = (256, 128)
    ranges, speeds, _ = search_grid(*shape)
    r_bin, v_bin = float(ranges[1]), float(speeds[len(speeds) // 2 + 1])
    first = PointTarget(8 * r_bin, -5 * v_bin)
    separated = PointTarget(16 * r_bin, 7 * v_bin)
    near = PointTarget(8.25 * r_bin, -5 * v_bin)
    cases = {}
    for name, targets in (("noise_only", ()), ("one", (first,)), ("separated", (first, separated)),
                          ("sub_bin_pair", (first, near))):
        result = run_joint(JointConfig(targets, echo_snr_db=30, eb_n0_db=None, seed=160003))
        result["metadata"].pop("elapsed_ms")
        candidates = [row for row in result["detections"] if row["relative_power_db"] >= -12]
        result["target_region_candidates"] = candidates
        remaining = candidates.copy()
        errors = []
        for target in targets:
            peak = next((row for row in remaining if abs(row["range_m"] - target.range_m) <= r_bin
                         and abs(row["velocity_m_s"] - target.velocity_m_s) <= v_bin), None)
            if peak:
                remaining.remove(peak)
                errors.append({"range_error_m": peak["range_m"] - target.range_m,
                               "velocity_error_m_s": peak["velocity_m_s"] - target.velocity_m_s})
        result["matched_target_errors"] = errors
        cases[name] = result

    assert len(cases["one"]["matched_target_errors"]) == 1
    assert len(cases["separated"]["matched_target_errors"]) == 2
    assert len(cases["sub_bin_pair"]["matched_target_errors"]) == 1
    return {"schema_version": 1, "mode": "analytic", "range_bin_m": r_bin, "velocity_bin_m_s": v_bin,
            "power_gate_db_re_peak_for_target_association": -12, "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print({name: len(case["matched_target_errors"]) for name, case in result["cases"].items()})
