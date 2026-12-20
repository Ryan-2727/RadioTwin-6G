"""Check whole-corridor holdout isolation and score archived paired results."""

import argparse
from hashlib import sha256
from itertools import combinations
import json
import math
from pathlib import Path

from review_research_result import check, read_run

ROOT = Path(__file__).resolve().parents[1]


def origin_distance_m(first, second):
    lon1, lat1 = map(math.radians, first)
    lon2, lat2 = map(math.radians, second)
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(min(a, 1)))


def check_isolation(cases, minimum):
    gaps = []
    for (a, first), (b, second) in combinations(cases, 2):
        check(a["id"] != b["id"] and first["raw_sha256"] != second["raw_sha256"], "Duplicate dataset or raw source")
        distance = origin_distance_m(first["origin_lonlat_deg"], second["origin_lonlat_deg"])
        check(distance >= minimum, "Corridor origins are too close for the declared isolated study")
        gaps.append({"first": a["id"], "second": b["id"], "distance_m": distance})
    check(any(case["role"] == "holdout" for case, _ in cases), "No whole-scene holdout is declared")
    return gaps


def paired_metrics(rows, threshold):
    if not rows:
        return {"samples": 0, "coverage_change_pp": None, "detection_change_pp": None}
    sides = {}
    for side in ("baseline", "comparison"):
        snr = [row[side]["snr_db"] for row in rows]
        targets = [target for row in rows for target in row[side]["sensing"]["targets"]]
        sides[side] = {"covered": sum(value is not None and value >= threshold for value in snr),
                       "missing": snr.count(None), "targets": len(targets),
                       "hits": sum(target["matched_candidate_index"] is not None for target in targets)}
    a, b = sides["baseline"], sides["comparison"]
    return {"samples": len(rows), **sides, "coverage_change_pp": 100 * (b["covered"] - a["covered"]) / len(rows),
            "detection_change_pp": 100 * (b["hits"] / b["targets"] - a["hits"] / a["targets"])}


def score(case, folder, config, protocol, blocks):
    paths, joint = (folder / f"{case['id']}-{suffix}.json" for suffix in ("deployment", "joint"))
    report = read_run(joint, paths)
    result = json.loads(joint.read_bytes())
    data = result["samples"]
    threshold = protocol["coverage_threshold_db"]
    check(result["configuration"] == config, "Result used a different configuration")
    check(result["communication"]["coverage_threshold_db"] == threshold, "Result used a different threshold")
    whole = paired_metrics(data, threshold)
    keep = [paired_metrics([row for index, row in enumerate(data) if index * blocks // len(data) != block], threshold)
            for block in range(blocks)]
    check(len(data) > blocks >= 2, "Too few spatial blocks for paired sensitivity")
    sensitivity = {name: [min(row[name] for row in keep), max(row[name] for row in keep)]
                   for name in ("coverage_change_pp", "detection_change_pp")}
    passes = (whole["coverage_change_pp"] >= protocol["coverage_minimum_improvement_pp"]
              and whole["detection_change_pp"] >= -protocol["detection_maximum_loss_pp"])
    return {**case, "run_id": report["run_id"], "output_sha256": sha256(joint.read_bytes()).hexdigest(),
            "backend": result["communication"]["backend"], "whole": whole, "passes": passes,
            "baseline_los": paired_metrics([r for r in data if r["baseline"]["sensing"]["targets"][0]["direct_visible"]], threshold),
            "baseline_blocked": paired_metrics([r for r in data if not r["baseline"]["sensing"]["targets"][0]["direct_visible"]], threshold),
            "leave_one_spatial_block_out_range": sensitivity}


def evaluate(study_path, folder):
    study = json.loads(study_path.read_bytes())
    protocol_path = ROOT / study["protocol"]
    protocol = json.loads(protocol_path.read_bytes())
    protocol_hash = sha256(protocol_path.read_bytes()).hexdigest()
    specs, configs = [], []
    for case in study["scenes"]:
        config = json.loads((ROOT / case["case"]).read_bytes())
        raw = (ROOT / config["map_path"]).read_bytes()
        scene = json.loads(raw)
        check(scene["protocol_sha256"] == protocol_hash and sha256(raw).hexdigest() == config["map_sha256"], "Map lock mismatch")
        check(case["id"] == scene["dataset_id"], "Dataset identity mismatch")
        specs.append((case, scene))
        configs.append(config)
    gaps = check_isolation(specs, study["minimum_origin_separation_m"])
    return {"study_sha256": sha256(study_path.read_bytes()).hexdigest(), "protocol_sha256": protocol_hash,
            "origin_separation": gaps, "scenes": [score(case, folder, config, protocol, study["sensitivity_blocks"])
                                                  for (case, _), config in zip(specs, configs, strict=True)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = evaluate(args.study, args.folder)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
