"""Verify and replay the archived mapped-road studies using a CPU-only installation."""

import argparse
import json
import math
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from backend.verify_road_clutter_beam import evaluate_clutter_beam
from backend.verify_road_high_mobility import corridor_high_mobility_benchmark, velocity_sweep_benchmark
from backend.verify_road_joint import FRAME, evaluate, serialize_json
from backend.isac import waveform_metadata
from tools.prepare_mapped_corridor import prepare
from tools.review_research_result import read_run
from tools.run_road_uncertainty import CASES, configuration, paired_summary, seed_sensitivity

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/road-benchmarks"
# ENU coordinates are reconstructed by subtracting Earth-scale ECEF values.
# One micrometre accommodates platform round-off at the archived coordinate precision.
GEOMETRY_ABS_TOL = 1e-6


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compare(actual, expected, label, *, abs_tol=1e-10):
    """Require identical discrete results and metadata; allow small float round-off across platforms."""
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and actual.keys() == expected.keys(), f"{label}: keys differ")
        for key in expected:
            compare(actual[key], expected[key], f"{label}.{key}", abs_tol=abs_tol)
    elif isinstance(expected, list):
        require(isinstance(actual, list) and len(actual) == len(expected), f"{label}: list length differs")
        for index, (value, reference) in enumerate(zip(actual, expected, strict=True)):
            compare(value, reference, f"{label}[{index}]", abs_tol=abs_tol)
    elif isinstance(expected, float):
        require(type(actual) in (int, float) and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=abs_tol),
                f"{label}: {actual} differs from {expected}")
    else:
        require(type(actual) is type(expected) and actual == expected, f"{label}: {actual} differs from {expected}")


def verify_manifest():
    declared = {}
    for line in (DATA / "SHA256SUMS.txt").read_text().splitlines():
        expected, name = line.split("  ", 1)
        declared[name] = expected
    names = {path.relative_to(DATA).as_posix() for path in DATA.rglob("*.json")}
    require(names == declared.keys(), "The archive manifest and JSON files differ")
    for name, expected in declared.items():
        require(digest(DATA / name) == expected, f"Checksum mismatch: {name}")
    return len(declared)


def verify_geometry():
    folder = DATA / "sources"
    sources = json.loads((folder / "index.json").read_bytes())
    protocol_path = ROOT / "examples/research-v4.0/protocol.json"
    protocol = json.loads(protocol_path.read_bytes())
    decisions = DATA / "protocol"
    basel = json.loads((decisions / "decision.json").read_bytes())
    martigny = json.loads((decisions / "martigny-decision.json").read_bytes())
    abstention = json.loads((decisions / "basel-abstention.json").read_bytes())
    outcome = json.loads((decisions / "prospective-result.json").read_bytes())
    for decision in (basel, martigny):
        require(decision["protocol_sha256"] == digest(protocol_path), "Frozen protocol mismatch")
        require(decision["training_summary_sha256"] == digest(decisions / "v6.0-summary.json"), "Frozen training summary mismatch")
    require(abstention["decision_sha256"] == digest(decisions / "decision.json"), "Basel decision mismatch")
    require(martigny["previous_abstention_sha256"] == digest(decisions / "basel-abstention.json"), "Basel abstention mismatch")
    require(outcome["decision_sha256"] == digest(decisions / "martigny-decision.json"), "Martigny decision mismatch")
    oakland_source = ROOT / "examples/west-oakland/source.json"
    oakland = json.loads((ROOT / configuration("oakland")["map_path"]).read_bytes())
    require(digest(oakland_source) == oakland["raw_sha256"], "Oakland source mismatch")
    recovered = json.loads(json.dumps(prepare(json.loads(oakland_source.read_bytes()), oakland["origin_lonlat_deg"], protocol, None)))
    compare(recovered, {key: oakland[key] for key in recovered}, "oakland", abs_tol=GEOMETRY_ABS_TOL)
    for name, reference in sources.items():
        path = folder / reference["geometry_file"]
        require(digest(path) == reference["geometry_sha256"], f"Source checksum mismatch: {name}")
        source = json.loads(path.read_bytes())
        if name == "basel":
            require(abstention["raw_sha256"] == reference["original_raw_sha256"], "Basel source reference mismatch")
            try:
                prepare(source, basel["future_anchor_lonlat_deg"], protocol, None)
            except ValueError as error:
                require("abstained" in str(error), f"Unexpected Basel geometry failure: {error}")
            else:
                raise ValueError("Basel geometry no longer reproduces the archived abstention")
            continue
        archived = json.loads((ROOT / configuration(name)["map_path"]).read_bytes())
        require(archived["raw_sha256"] == reference["original_raw_sha256"], f"Source reference mismatch: {name}")
        recovered = json.loads(json.dumps(prepare(source, archived["origin_lonlat_deg"], protocol, None)))
        compare(recovered, {key: archived[key] for key in recovered}, name, abs_tol=GEOMETRY_ABS_TOL)
        if name == "martigny":
            eligible = None
            for anchor in martigny["future_anchors_lonlat_deg"]:
                try:
                    prepare(source, anchor, protocol, None)
                except ValueError:
                    continue
                eligible = anchor
                break
            require(eligible == archived["origin_lonlat_deg"], "Martigny first eligible anchor mismatch")
    require(outcome["map_raw_sha256"] == sources["martigny"]["original_raw_sha256"], "Martigny source reference mismatch")


def main(output):
    output.mkdir(parents=True)
    report = {"manifest_files": verify_manifest(), "geometry": "reproduced", "replays": {}}
    verify_geometry()

    def replay(name, result, path, deployment=None):
        written = output / f"{name}.json"
        written.write_bytes(serialize_json(result))
        compare(json.loads(written.read_bytes()), json.loads(path.read_bytes()), name)
        if deployment is not None:
            read_run(written, deployment)
        report["replays"][name] = {"numerical_match": True, "byte_equal": digest(written) == digest(path)}

    for case in CASES:
        base = DATA / "corridors" / f"{case}-deployment.json"
        replay(case, evaluate(configuration(case), base.read_bytes()), DATA / "corridors" / f"{case}-joint.json", base)

    sweep = velocity_sweep_benchmark()
    for case in ("zurich-west", "martigny"):
        base = DATA / "corridors" / f"{case}-deployment.json"
        enhanced = json.loads((DATA / "arrays" / f"{case}-hann-os-config.json").read_bytes())
        replay(f"{case}-hann-os", evaluate(enhanced, base.read_bytes()), DATA / "arrays" / f"{case}-hann-os.json", base)
        clutter = DATA / "clutter" / f"{case}-clutter-24g.json"
        a = DATA / "arrays" / f"{case}-arrays-baseline.json"
        b = DATA / "arrays" / f"{case}-arrays-comparison.json"
        replay(f"{case}-clutter-beam", evaluate_clutter_beam(configuration(case), clutter.read_bytes(),
               a.read_bytes(), b.read_bytes()), DATA / "clutter" / f"{case}-clutter-beam.json")
        mobility = {"kind": "research_v10_3_high_mobility_integration", "schema_version": 1,
                    "source_algorithm_ref": "6G-ISAC-Lab Phase 5 (commit 02272eb)",
                    "waveform": waveform_metadata(*FRAME), "velocity_sweep": sweep,
                    "corridor": corridor_high_mobility_benchmark(configuration(case))}
        replay(f"{case}-high-mobility", mobility, DATA / "mobility" / f"{case}-high-mobility.json")

    for study, version in (("study.json", "4.0"), ("three-road-study.json", "6.0"), ("prospective-study.json", "7.0")):
        destination = output / f"v{version}-summary.json"
        subprocess.run([sys.executable, str(ROOT / "tools/score_mapped_study.py"),
                        str(ROOT / "examples/research-v4.0" / study), str(DATA / "corridors"), str(destination)], check=True)
        compare(json.loads(destination.read_bytes()), json.loads((DATA / "protocol" / destination.name).read_bytes()), study)

    uncertainty = DATA / "uncertainty"
    replay("seed-sensitivity", json.loads(json.dumps(seed_sensitivity())), uncertainty / "seed-sensitivity.json")
    height = json.loads((uncertainty / "height-sensitivity.json").read_bytes())
    for case, result in height["cases"].items():
        for row in result["variants"]:
            name = f"{case}-height-{row['offset_m']:+d}m"
            map_path = uncertainty / f"{name}-map.json"
            deployment = uncertainty / f"{name}-deployment.json"
            require(digest(map_path) == row["map_sha256"] and digest(deployment) == row["deployment_sha256"],
                    f"Height sensitivity input mismatch: {name}")
            config = {**configuration(case), "map_path": map_path.relative_to(ROOT).as_posix(), "map_sha256": row["map_sha256"]}
            summary = paired_summary(evaluate(config, deployment.read_bytes()))
            compare(summary, {k: row[k] for k in summary}, name)
            report["replays"][name] = {"numerical_match": True, "execution": "archived CUDA path replay"}
    (output / "report.json").write_bytes(serialize_json(report))
    print(f"Verified {report['manifest_files']} files, geometry, study scores and {len(report['replays'])} replays")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New output directory")
    args = parser.parse_args()
    main(args.output.resolve())
