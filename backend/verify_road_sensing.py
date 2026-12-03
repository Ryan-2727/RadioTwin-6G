"""Check road geometry against recorded CUDA LoS and repeat clutter comparisons."""

import argparse
import json
import math
import platform
from pathlib import Path

from .road_sensing import RADAR, VEHICLE_POSITIONS, RoadConfig, describe_echo, run_road_sensing

ROOT = Path(__file__).resolve().parents[1]


def verify_road():
    archived = json.loads((ROOT / "docs/traffic-v0.4-verification.json").read_text(encoding="utf-8"))
    rows = archived["samples"]
    step_s = 0.0001
    largest_error = 0.0
    matches = 0
    for point, recorded in zip(VEHICLE_POSITIONS, rows, strict=True):
        state = describe_echo(point, (10, 0, 0))
        x, y, z = point
        before = math.dist((x - 10 * step_s, y, z), RADAR)
        after = math.dist((x + 10 * step_s, y, z), RADAR)
        largest_error = max(largest_error, abs((before - after) / (2 * step_s) - state["radial_velocity_m_s"]))
        matches += point == tuple(recorded["position_m"]) and state["direct_visible"] == recorded["has_los"]
    if matches != len(rows) or largest_error > 1e-7:
        raise AssertionError("Road visibility or radial velocity disagrees with its independent reference")

    seeds = range(9901, 9933)
    cases = []
    for sample in (10, 14, 15):
        runs = [run_road_sensing(RoadConfig(sample_index=sample, seed=seed)) for seed in seeds]
        default = run_road_sensing(RoadConfig(sample_index=sample))
        cases.append({
            "sample_index": sample, "time_s": default["time_s"], "vehicle": default["vehicle"],
            "conditions": {key: {
                "truth_bin_hits": sum(run["comparisons"][key]["vehicle_truth_bin_hit"] for run in runs),
                "average_candidates": sum(len(run["comparisons"][key]["detections"]) for run in runs) / len(runs),
                "default_zero_doppler_power_fraction": result["zero_doppler_power_fraction"],
                "default_candidate_count": len(result["detections"]),
            } for key, result in default["comparisons"].items()},
        })
    slow, moving, blocked = (row["conditions"] for row in cases)
    if not (slow["suppressed"]["truth_bin_hits"] == 0
            and moving["suppressed"]["truth_bin_hits"] >= 30
            and moving["suppressed"]["truth_bin_hits"] > moving["clutter"]["truth_bin_hits"]
            and all(condition["truth_bin_hits"] == 0 for condition in blocked.values())):
        raise AssertionError("Road clutter comparison did not reproduce the expected detection trade-off")
    return {
        "mode": "analytic", "model": default["model"], "python": platform.python_version(),
        "numpy": default["metadata"]["numpy"], "platform": platform.platform(),
        "geometry_sha256": default["metadata"]["geometry_sha256"], "route": default["route"],
        "radar_position_m": default["radar_position_m"], "waveform": default["waveform"],
        "common_configuration": {field: value for field, value in default["configuration"].items() if field != "sample_index"},
        "reference_range_m": default["reference_range_m"],
        "static_scatterers": default["static_scatterers"], "trial_seeds": list(seeds),
        "cuda_reference": "docs/traffic-v0.4-verification.json", "matching_los_samples": matches,
        "radial_finite_difference_step_s": step_s, "max_radial_difference_m_s": largest_error, "cases": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    evidence = verify_road()
    for case in evidence["cases"]:
        print(case["sample_index"], {key: row["truth_bin_hits"] for key, row in case["conditions"].items()})
    print("Matching archived CUDA line-of-sight samples:", evidence["matching_los_samples"])
    if options.output:
        options.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
