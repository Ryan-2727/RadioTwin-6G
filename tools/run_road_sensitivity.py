"""Retrace the procedural route at three fixed lateral positions."""

import argparse
import json
import math
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from review_research_result import check, read_run
from run_road_benchmark import C, ROOT

MANIFEST = ROOT / "examples/research-v3.2/trajectory-sensitivity.json"


def run_offset(config, output, offset, *, compare_nominal=True):
    run_id = f"north-{offset:+g}m"
    settings = {**config, **({"route_north_offset_m": offset} if offset else {})}
    input_path, paths, joint = (output / f"{run_id}-{name}.json" for name in ("config", "deployment", "joint"))
    input_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    command = [sys.executable, "-m", "backend.verify_road_joint", "--config", str(input_path),
               "--deployment-output", str(paths), "--output", str(joint)]
    print(subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    raw, result = (json.loads(path.read_bytes()) for path in (paths, joint))
    report = read_run(joint, paths)
    for condition in ("baseline", "comparison"):
        site = config[f"{condition}_site_index"]
        missing = sum(not row["links"][site]["paths"] for row in raw["samples"])
        report[condition]["missing_link_fraction"] = missing / len(raw["samples"])
    report.update({"north_offset_m": offset, "config_sha256": sha256(input_path.read_bytes()).hexdigest(),
                   "deployment_sha256": result["deployment_sha256"], "output_sha256": sha256(joint.read_bytes()).hexdigest(),
                   "coverage_change_pp": result["coverage_change_pp"], "target_hit_change_pp": result["target_hit_change_pp"],
                   "meets_improvement_criteria": result["meets_improvement_criteria"]})
    if not offset and compare_nominal:
        for file, archived in ((joint, "research-v3.0-urban-joint.json"),
                               (paths, "research-v3.0-urban-deployment.json")):
            check(file.read_bytes() == (ROOT / "docs" / archived).read_bytes(), f"Zero offset differs from {archived}")
    return raw, report


def check_geometry(results, manifest):
    nominal = results[0][0]
    index = manifest["direct_path_probe_sample"]
    for offset, (raw, report) in results.items():
        for reference, sample in zip(nominal["samples"], raw["samples"], strict=True):
            x, y, z = reference["rx_m"]
            check(sample["rx_m"] == [x, y + offset, z] and sample["time_s"] == reference["time_s"], "Unexpected shift in route")
        sample = raw["samples"][index]
        delays = []
        for tx, link in zip(raw["stations_m"], sample["links"], strict=True):
            delay = next(path["delay_ns"] for path in link["paths"] if path["kind"] == "Direct")
            expected = math.dist(tx, sample["rx_m"]) / C * 1e9
            check(abs(delay - expected) <= manifest["direct_path_tolerance_ns"], "Direct delay differs from geometry")
            delays.append(delay)
        report["probe_direct_delay_ns"] = delays
    minus, center, plus = (results[offset][1]["probe_direct_delay_ns"] for offset in (-1, 0, 1))
    check(minus[0] > center[0] > plus[0] and minus[1] < center[1] < plus[1], "Unexpected delay trend")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for configs, deployments, results and summary")
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True)
    manifest = json.loads(MANIFEST.read_bytes())
    config = json.loads((ROOT / manifest["base_config"]).read_bytes())
    results = {offset: run_offset(config, output, offset) for offset in manifest["north_offsets_m"]}
    check_geometry(results, manifest)
    summary = {"manifest_sha256": sha256(MANIFEST.read_bytes()).hexdigest(),
               "rt_backend": results[0][0]["variant"], "runs": [report for _, report in results.values()]}
    (output / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"All three offsets checked. Summary: {output / 'summary.json'}")


if __name__ == "__main__":
    main()
