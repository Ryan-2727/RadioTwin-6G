"""Run the fixed road cases and check the raw inputs and outputs independently."""

import argparse
import json
import math
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from review_research_result import check, read_run

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "examples/research-v3.1/benchmark.json"
SITES = ("baseline", "comparison")
C = 299_792_458


def compare(raw, reference, tolerances):
    check(raw["noise_mw"] == reference["noise_mw"] and raw["stations_m"] == reference["stations_m"],
          "Changed noise reference or site coordinates")
    delays, snr = [0.0], [0.0]
    for current, prior in zip(raw["samples"], reference["samples"], strict=True):
        check((current["time_s"], current["rx_m"]) == (prior["time_s"], prior["rx_m"]), "Changed route")
        for link, old_link in zip(current["links"], prior["links"], strict=True):
            for path, old_path in zip(link["paths"], old_link["paths"], strict=True):
                check(path["kind"] == old_path["kind"], "Changed path kind")
                delays.append(abs(path["delay_ns"] - old_path["delay_ns"]))
            received, old_received = (entry["rx_at_30_dbm_dbm"] for entry in (link, old_link))
            if received is None or old_received is None:
                check(received is old_received, "Changed missing-link state")
            else:
                snr.append(abs(received - old_received))
    check(max(delays) <= tolerances["repeat_rt_delay_ns"], "RT path delay exceeded tolerance")
    check(max(snr) <= tolerances["repeat_rt_snr_db"], "RT SNR exceeded tolerance")
    return {"max_delay_delta_ns": max(delays), "max_snr_delta_db": max(snr)}


def free_space_check(result, raw, tolerances):
    path = raw["samples"][0]["links"][0]["paths"][0]
    tx, rx = path["vertices_m"]
    distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(tx, rx, strict=True)))
    check(distance == 100.0, "Expected the 100 m free-space reference")
    expected_delay = distance / C * 1e9
    expected_power = 30 - 20 * math.log10(4 * math.pi * distance * 3e9 / C)
    actual_power = result["samples"][0]["baseline"]["received_power_dbm"]
    check(abs(path["delay_ns"] - expected_delay) <= tolerances["analytic_delay_ns"], "Incorrect free-space delay")
    check(abs(actual_power - expected_power) <= tolerances["analytic_received_power_db"], "Incorrect free-space power")
    sensing = result["samples"][0]["baseline"]["sensing"]
    truth = sensing["targets"][0]
    check(truth["name"] == "vehicle" and math.isclose(truth["round_trip_delay_ns"], 2 * expected_delay),
          "Incorrect monostatic target delay")
    peak = sensing["detections"][truth["matched_candidate_index"]]
    range_bin = C / (2 * 128 * 120e3)
    velocity_bin = (C / 24e9) / (2 * 256 * (1.25 / 120e3))
    fraction = tolerances["analytic_peak_fraction_of_bin"]
    check(abs(peak["range_m"] - 100) <= range_bin * fraction, "Target range is outside the half-bin tolerance")
    check(abs(peak["velocity_m_s"] + 5) <= velocity_bin * fraction, "Target radial speed is outside the half-bin tolerance")
    return {"path_delay_ns": path["delay_ns"], "received_power_dbm": actual_power,
            "estimated_range_m": peak["range_m"], "estimated_radial_velocity_m_s": peak["velocity_m_s"]}


def run_case(case, manifest, output, retrace, reference):
    scene, index = case["scene_id"], case["spectrum_sample"]
    config = ROOT / case["config"]
    joint, paths = (output / f"{scene}{suffix}.json" for suffix in ("", "-deployment"))
    raw_archive = {"urban-eastbound": "research-v3.0-urban-deployment.json",
                   "west-oakland-osm-2016": "research-v1.4-deployment.json"}
    command = [sys.executable, "-m", "backend.verify_road_joint", "--config", str(config),
               "--spectrum-sample", str(index), "--output", str(joint)]
    if retrace or scene == "free-space-road":
        command.extend(("--deployment-output", str(paths)))
    else:
        paths.write_bytes((ROOT / "docs" / raw_archive[scene]).read_bytes())
        command.extend(("--deployment", str(paths)))
    print(subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    result, raw = (json.loads(path.read_bytes()) for path in (joint, paths))
    report = read_run(joint, paths)
    check(result["scene_id"] == scene and result["axes"] == manifest["axes"], "Wrong scene or coordinates")
    check(result["configuration"] == json.loads(config.read_bytes()), "Wrong input configuration")
    for key in ("coverage_minimum_improvement_pp", "detection_maximum_loss_pp"):
        check(result["configuration"][key] == manifest[key], f"Unexpected threshold for {key}")
    check(result["communication"]["coverage_threshold_db"] == manifest["coverage_threshold_db"], "Wrong coverage threshold")
    waveform = result["sensing"]["waveform"]
    ofdm = manifest["ofdm"]
    check(waveform["carrier_hz"] == ofdm["carrier_hz"] and waveform["subcarrier_spacing_hz"] == ofdm["subcarrier_spacing_hz"]
          and waveform["occupied_bandwidth_hz"] == ofdm["subcarriers"] * ofdm["subcarrier_spacing_hz"]
          and math.isclose(waveform["observation_s"], ofdm["symbols"] * waveform["symbol_period_s"]), "Wrong waveform")
    tolerance = manifest["tolerances"]
    for side in SITES:
        expected = case["expected"][side]
        actual = (report[side]["covered"], report[side]["target_hits"])
        check(all(abs(a - b) <= tolerance["repeat_count_difference"] for a, b in zip(actual, expected, strict=True)),
              f"{scene} {side} counts {actual} differ from {expected}")
    spectrum = result["samples"][index]["baseline"]["sensing"]["spectrum"]
    check(len(spectrum["velocity_m_s"]) == len(spectrum["relative_power_db"])
          and all(len(row) == len(spectrum["range_m"]) for row in spectrum["relative_power_db"]), "Invalid spectrum axes")
    report.update({"config_sha256": sha256(config.read_bytes()).hexdigest(), "source_sha256": result["source_sha256"],
                   "deployment_sha256": result["deployment_sha256"], "output_sha256": sha256(joint.read_bytes()).hexdigest(),
                   "communication": result["communication"], "waveform": waveform,
                   "meets_improvement_criteria": result["meets_improvement_criteria"]})
    if scene == "free-space-road":
        report["analytic_reference"] = free_space_check(result, raw, tolerance)
    elif reference is not None:
        report["rt_comparison"] = compare(raw, json.loads((reference / paths.name).read_bytes()), tolerance)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the six evidence files and validation summary")
    parser.add_argument("--retrace", action="store_true", help="Retrace the two RT scenes in the current environment")
    parser.add_argument("--reference", type=Path, help="Compare RT deployment files with a prior benchmark run")
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True)
    manifest = json.loads(MANIFEST.read_bytes())
    summary = {"benchmark_id": manifest["benchmark_id"], "manifest_sha256": sha256(MANIFEST.read_bytes()).hexdigest(),
               "execution": "retrace" if args.retrace else "cpu_replay",
               "cases": [run_case(case, manifest, args.output, args.retrace, args.reference) for case in manifest["cases"]]}
    destination = args.output / "summary.json"
    destination.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"All three cases checked. Summary: {destination}")


if __name__ == "__main__":
    main()
