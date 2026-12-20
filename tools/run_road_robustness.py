"""Compare fixed RSU placements on the same three procedural trajectories."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from review_research_result import check
from run_road_benchmark import ROOT
from run_road_sensitivity import run_offset

MANIFEST = ROOT / "examples/research-v3.3/site-robustness.json"


def summarize(candidate, reports, settings):
    groups = []
    for report in reports:
        coverage = report["coverage_change_pp"] >= settings["coverage_minimum_improvement_pp"]
        detection = report["target_hit_change_pp"] >= -settings["detection_maximum_loss_pp"]
        check((coverage and detection) == report["meets_improvement_criteria"], "Paired scoring mismatch")
        groups.append({**report, "coverage_passed": coverage, "detection_passed": detection})
    failed = sum(not group["meets_improvement_criteria"] for group in groups)
    return {**candidate, "groups": groups, "failed_groups": failed, "failure_fraction": failed / len(groups),
            "worst_coverage_group": min(groups, key=lambda group: group["coverage_change_pp"])["north_offset_m"],
            "minimum_coverage_change_pp": min(group["coverage_change_pp"] for group in groups),
            "minimum_target_hit_change_pp": min(group["target_hit_change_pp"] for group in groups)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for per-candidate evidence and paired scores")
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True)
    manifest = json.loads(MANIFEST.read_bytes())
    sensitivity_path = ROOT / manifest["sensitivity_manifest"]
    sensitivity = json.loads(sensitivity_path.read_bytes())
    base_path = ROOT / sensitivity["base_config"]
    base = json.loads(base_path.read_bytes())
    baseline_groups = {}
    summaries = []
    for candidate in manifest["candidates"]:
        candidate_dir = output / candidate["id"]
        candidate_dir.mkdir()
        original = candidate["position_m"] == base["stations_m"][1]
        config = {**base, "stations_m": [base["stations_m"][0], candidate["position_m"]]}
        reports = []
        for offset in sensitivity["north_offsets_m"]:
            raw, report = run_offset(config, candidate_dir, offset, compare_nominal=original)
            reference = ([(row["time_s"], row["rx_m"]) for row in raw["samples"]], report["baseline"])
            check(reference == baseline_groups.setdefault(offset, reference), "Candidates used a different reference trajectory or metrics")
            reports.append(report)
        summaries.append(summarize(candidate, reports, config))
    control = next(candidate for candidate in summaries if candidate["id"] == manifest["failure_control"])
    check(control["failed_groups"] > 0, "The controlled failure case did not exercise the requirements")
    eligible = [candidate for candidate in summaries if not candidate["failed_groups"]]
    samples_per_group = summaries[0]["groups"][0]["baseline"]["samples"]
    tolerance_pp = 100 * manifest["rank_tolerance_covered_samples"] / samples_per_group
    best = max((candidate["minimum_coverage_change_pp"] for candidate in eligible), default=0)
    indistinguishable = [candidate["id"] for candidate in eligible
                         if best - candidate["minimum_coverage_change_pp"] <= tolerance_pp + 1e-12]
    summary = {"manifest_sha256": sha256(MANIFEST.read_bytes()).hexdigest(),
               "sensitivity_manifest_sha256": sha256(sensitivity_path.read_bytes()).hexdigest(),
               "base_config_sha256": sha256(base_path.read_bytes()).hexdigest(), "rank_tolerance_pp": tolerance_pp,
               "selected_candidate": indistinguishable[0] if len(indistinguishable) == 1 else None,
               "within_rank_tolerance": indistinguishable, "candidates": summaries}
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Paired robustness checks passed. Summary: {output / 'summary.json'}")


if __name__ == "__main__":
    main()
