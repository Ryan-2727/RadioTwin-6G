"""Quantify seed sensitivity and exploratory building-height sensitivity on archived road cases."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from statistics import mean, stdev
from tempfile import TemporaryDirectory

from backend.research_road_cases import trace_deployment
from backend.verify_road_joint import evaluate, serialize_json

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data/road-benchmarks/corridors"
CASES = ("oakland", "bern", "zurich-west", "martigny")
SEEDS = tuple(range(20261203, 20261223))
HEIGHT_CASES = ("bern", "martigny")
HEIGHT_OFFSETS_M = (-3, 3)


def configuration(case):
    return json.loads((ROOT / f"examples/research-v4.0/{case}/joint.json").read_bytes())


def paired_summary(result):
    return {key: {metric: result[key][metric] for metric in ("samples", "covered", "target_trials", "target_hits")}
            for key in ("baseline", "comparison")} | {
        "coverage_change_pp": result["coverage_change_pp"],
        "target_hit_change_pp": result["target_hit_change_pp"],
        "meets_improvement_criteria": result["meets_improvement_criteria"],
    }


def seed_sensitivity():
    report = {}
    for case in CASES:
        config = configuration(case)
        deployment = (ARCHIVE / f"{case}-deployment.json").read_bytes()
        rows = [{"seed": seed, **paired_summary(evaluate({**config, "seed": seed}, deployment))} for seed in SEEDS]
        differences = [row["target_hit_change_pp"] for row in rows]
        report[case] = {
            "deployment_sha256": sha256(deployment).hexdigest(),
            "coverage_change_pp": rows[0]["coverage_change_pp"],
            "detection_change_pp": {"mean": mean(differences), "sample_sd": stdev(differences),
                                    "minimum": min(differences), "maximum": max(differences)},
            "seeds_passing_both_thresholds": sum(row["meets_improvement_criteria"] for row in rows),
            "trials": rows,
        }
    return {"seeds": SEEDS, "cases": report}


def height_sensitivity(output):
    """Keep map footprints, sites and paths of travel fixed; retrace altered default heights."""
    report = {}
    output.mkdir(parents=True, exist_ok=True)
    for case in HEIGHT_CASES:
        config = configuration(case)
        base_map = json.loads((ROOT / config["map_path"]).read_bytes())
        original = json.loads((ARCHIVE / f"{case}-joint.json").read_bytes())
        report[case] = {"assumed_height_buildings": sum(b["height_source"] == "assumed_9m" for b in base_map["buildings"]),
                        "original": paired_summary(original), "variants": []}
        for offset in HEIGHT_OFFSETS_M:
            scene = json.loads(json.dumps(base_map))
            for building in scene["buildings"]:
                if building["height_source"] == "assumed_9m":
                    building["height_m"] += offset
            name = f"{case}-height-{offset:+d}m"
            raw = (json.dumps(scene, indent=2, allow_nan=False) + "\n").encode()
            with TemporaryDirectory() as folder:
                path = Path(folder) / "map.json"
                path.write_bytes(raw)
                variant = {**config, "map_path": str(path), "map_sha256": sha256(raw).hexdigest()}
                deployment = serialize_json(trace_deployment(variant))
                joint = evaluate(variant, deployment)
            # Archive the actual RT input and deployment. The summary excludes temporary machine paths.
            (output / f"{name}-map.json").write_bytes(raw)
            (output / f"{name}-deployment.json").write_bytes(deployment)
            report[case]["variants"].append({"offset_m": offset, "map_sha256": sha256(raw).hexdigest(),
                                             "deployment_sha256": sha256(deployment).hexdigest(),
                                             **paired_summary(joint)})
    return {"height_offsets_m": HEIGHT_OFFSETS_M, "cases": report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--height", action="store_true", help="Run CUDA height perturbations instead of CPU seed replay.")
    args = parser.parse_args()
    result = height_sensitivity(args.output.parent) if args.height else seed_sensitivity()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes((json.dumps(result, indent=2, allow_nan=False) + "\n").encode())
    print(json.dumps({"output": str(args.output), "cases": list(result["cases"])}, indent=2))
