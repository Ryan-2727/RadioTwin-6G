"""Export paired road evidence to CSV and independently reconstruct key indicators."""

import argparse
import cmath
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean

from review_research_result import check, close, read_run, site_tx_power_dbm

UNITS = {"coordinates": "east,north,up in metres", "carrier": "Hz", "delay": "ns", "power": "dBm",
         "snr": "dB", "time": "s", "complex": "real,imag", "missing": "empty cell"}
SIDES = ("baseline", "comparison")


def write_table(folder, name, columns, rows):
    path = folder / (name + ".csv")
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    return sha256(path.read_bytes()).hexdigest()


def export(joint, deployment, folder):
    expected = read_run(joint, deployment)
    result = json.loads(joint.read_bytes())
    raw = json.loads(deployment.read_bytes())
    folder.mkdir(parents=True)
    samples, paths, targets = [], [], []
    for index, (row, source) in enumerate(zip(result["samples"], raw["samples"], strict=True)):
        for side in SIDES:
            key = (side, index)
            site = result["configuration"][f"{side}_site_index"]
            samples.append((*key, row["time_s"], *row["vehicle_position_m"], row[side]["snr_db"]))
            for path in source["links"][site]["paths"]:
                paths.append((*key, path["delay_ns"], path["cir_real"], path["cir_imag"]))
            sensing = row[side]["sensing"]
            for target in sensing["targets"]:
                match = target["matched_candidate_index"]
                peak = sensing["detections"][match] if match is not None else {}
                targets.append((*key, target["name"], target["range_m"], target["radial_velocity_m_s"],
                                peak.get("range_m"), peak.get("velocity_m_s")))
    tables = {"samples": write_table(folder, "samples", ("side", "sample", "time_s", "east_m", "north_m", "up_m", "snr_db"), samples),
              "paths": write_table(folder, "paths", ("side", "sample", "delay_ns", "cir_real", "cir_imag"), paths),
              "targets": write_table(folder, "targets", ("side", "sample", "name", "range_m", "velocity_m_s",
                                                         "estimated_range_m", "estimated_velocity_m_s"), targets)}
    site_powers = [site_tx_power_dbm(raw, result["configuration"][f"{side}_site_index"]) for side in SIDES]
    check(close(site_powers[0], site_powers[1]), "Exchange schema v1 requires equal baseline and comparison tx_dbm")
    metadata = {"schema_version": 1, "units": UNITS, "carrier_hz": raw["frequency_hz"], "solver_mode": raw["mode"],
                "run_id": result["id"], "source_result_sha256": sha256(joint.read_bytes()).hexdigest(),
                "deployment_sha256": sha256(deployment.read_bytes()).hexdigest(),
                "tx_dbm": site_powers[0], "noise_dbm": result["communication"]["noise_dbm"],
                "threshold_db": result["communication"]["coverage_threshold_db"], "tables": tables, "reference": expected}
    (folder / "metadata.json").write_text(json.dumps(metadata, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_table(folder, metadata, name):
    path = folder / (name + ".csv")
    check(sha256(path.read_bytes()).hexdigest() == metadata["tables"][name], f"CSV checksum mismatch: {name}")
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def review(folder):
    meta = json.loads((folder / "metadata.json").read_bytes())
    check(meta["schema_version"] == 1 and meta["units"] == UNITS and meta["carrier_hz"] == 3e9, "Unsupported exchange version or units")
    check(meta["solver_mode"] in ("ray_traced", "analytic"), "Unsupported solver mode")
    samples, paths, targets = (read_table(folder, meta, name) for name in ("samples", "paths", "targets"))
    grouped = {}
    for path in paths:
        coeff = complex(float(path["cir_real"]), float(path["cir_imag"]))
        grouped.setdefault((path["side"], path["sample"]), []).append((coeff, float(path["delay_ns"]) * 1e-9))
    metrics = {}
    for side in SIDES:
        observed = [row for row in samples if row["side"] == side]
        covered = 0
        outage = 0.0
        for index, row in enumerate(observed):
            terms = grouped.get((side, row["sample"]), [])
            gain = math.fsum(abs(coeff) ** 2 for coeff, _ in terms)
            snr = meta["tx_dbm"] + 10 * math.log10(gain) - meta["noise_dbm"] if gain else None
            check(close(snr, float(row["snr_db"]) if row["snr_db"] else None), "CSV path and SNR mismatch")
            if snr is not None and snr >= meta["threshold_db"]:
                covered += 1
            elif index + 1 < len(observed):
                outage += float(observed[index + 1]["time_s"]) - float(row["time_s"])
        truth = [row for row in targets if row["side"] == side]
        hits = [row for row in truth if row["estimated_range_m"]]
        counts = {"samples": len(observed), "covered": covered, "total_outage_s": outage,
                  "target_trials": len(truth), "target_hits": len(hits)}
        for name, truth_key, estimate_key in (("range_mae_m", "range_m", "estimated_range_m"),
                                              ("radial_mae_m_s", "velocity_m_s", "estimated_velocity_m_s")):
            counts[name] = mean(abs(float(row[estimate_key]) - float(row[truth_key])) for row in hits) if hits else None
        check(all(close(value, meta["reference"][side][name]) for name, value in counts.items()), "CSV metrics differ from JSON")
        metrics[side] = counts
    reference = meta["reference"]["complex_probe"]
    if reference:
        terms = grouped[(reference["condition"], str(reference["sample"]))]
        response = sum(coeff * cmath.exp(-2j * math.pi * reference["frequency_offset_hz"] * delay) for coeff, delay in terms)
        check(close(response.real, reference["CFR_real"]) and close(response.imag, reference["CFR_imag"]), "CSV complex probe differs from JSON")
        reference = {**reference, "CFR_real": response.real, "CFR_imag": response.imag}
    return {"run_id": meta["run_id"], "complex_probe": reference, **metrics}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest="command", required=True)
    export_parser = command.add_parser("export")
    export_parser.add_argument("joint", type=Path)
    export_parser.add_argument("deployment", type=Path)
    export_parser.add_argument("folder", type=Path)
    review_parser = command.add_parser("review")
    review_parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.joint, args.deployment, args.folder)
    print(json.dumps(review(args.folder), indent=2, allow_nan=False))
