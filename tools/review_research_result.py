"""Recalculate the road summary from exchanged files using only the standard library."""

import argparse
import cmath
import json
import math
from hashlib import sha256
from pathlib import Path
from statistics import mean


def check(condition, message):
    if not condition:
        raise ValueError(message)


def close(a, b):
    return (a is None and b is None) or (a is not None and b is not None and math.isclose(a, b, abs_tol=1e-9))


def site_tx_power_dbm(raw, site):
    powers = raw["transmit_powers_dbm"]
    single_a = powers["single_a"]
    check(isinstance(single_a, list) and len(single_a) >= 1 and math.isfinite(single_a[0]), "Invalid single_a transmit power")
    tx_dbm = float(single_a[0])
    if "single_b" in powers:
        single_b = powers["single_b"]
        check(isinstance(single_b, list) and len(single_b) >= 1 and math.isfinite(single_b[0]), "Invalid single_b transmit power")
        if site == 1:
            tx_dbm = float(single_b[0])
    if "equal_per_site" in powers:
        per_site = powers["equal_per_site"]
        check(isinstance(per_site, list) and site < len(per_site) and math.isfinite(per_site[site]),
              "Invalid equal_per_site transmit power")
        check(close(float(per_site[site]), tx_dbm), f"Inconsistent per-site transmit power at site {site}")
    return tx_dbm


def read_run(result_path, deployment_path):
    deployment_bytes = deployment_path.read_bytes()
    raw = json.loads(deployment_bytes)
    result = json.loads(result_path.read_bytes())
    check(result["schema_version"] == raw["schema_version"] == 1 and result["kind"] == "research_road_joint",
          "Unsupported dataset version")
    check(result["axes"] == "east,north,up in metres" and result["communication"]["carrier_hz"] == 3e9
          and result["sensing"]["waveform"]["carrier_hz"] == 24e9, "Unsupported coordinates or frequency units")
    check(raw.get("axes", result["axes"]) == result["axes"] and raw["frequency_hz"] == result["communication"]["carrier_hz"]
          and raw["mode"] == result["communication"]["mode"], "Inconsistent communication source or units")
    check(result["source_sha256"] == raw["input_sha256"] and result["scene_id"] == raw["scene_id"]
          and result["deployment_sha256"] == sha256(deployment_bytes).hexdigest(), "Wrong source run")
    check(len(result["samples"]) == len(raw["samples"]) > 1, "Mismatched sample count")
    noise_dbm = 10 * math.log10(raw["noise_mw"])
    minimum_snr = raw["limits"]["coverage_sinr_db"]
    check(close(noise_dbm, result["communication"]["noise_dbm"])
          and minimum_snr == result["communication"]["coverage_threshold_db"], "Wrong SNR reference")
    recalculated = {}
    complex_probe = None
    for condition in ("baseline", "comparison"):
        site = result["configuration"][f"{condition}_site_index"]
        tx_dbm = site_tx_power_dbm(raw, site)
        covered, observed, ranges, speeds, outage = 0, 0, [], [], 0.0
        for index, (point, source) in enumerate(zip(result["samples"], raw["samples"], strict=True)):
            check(point["time_s"] == source["time_s"] and point["vehicle_position_m"] == source["rx_m"],
                  f"Mismatched sample geometry at {index}")
            paths = source["links"][site]["paths"]
            coefficients = [complex(row["cir_real"], row["cir_imag"]) for row in paths]
            gain = math.fsum(abs(value) ** 2 for value in coefficients)
            power_dbm = tx_dbm + 10 * math.log10(gain) if gain else None
            reported = point[condition]
            snr_db = power_dbm - noise_dbm if power_dbm is not None else None
            check(close(power_dbm, reported["received_power_dbm"]) and close(snr_db, reported["snr_db"]),
                  f"Power or SNR mismatch at {condition} sample {index}")
            if snr_db is not None and snr_db >= minimum_snr:
                covered += 1
            elif index + 1 < len(result["samples"]):
                outage += result["samples"][index + 1]["time_s"] - point["time_s"]
            if coefficients and complex_probe is None:
                offset = 120000
                response = sum(a * cmath.exp(-2j * math.pi * offset * row["delay_ns"] * 1e-9)
                               for a, row in zip(coefficients, paths, strict=True))
                complex_probe = {"condition": condition, "sample": index, "frequency_offset_hz": offset,
                                 "CFR_real": response.real, "CFR_imag": response.imag}
            sensing = reported["sensing"]
            assigned = set()
            for target in sensing["targets"]:
                observed += 1
                match = target["matched_candidate_index"]
                if match is None:
                    continue
                check(target["direct_visible"] and type(match) is int and 0 <= match < len(sensing["detections"])
                      and match not in assigned, "Invalid matched target index")
                assigned.add(match)
                peak = sensing["detections"][match]
                range_error = peak["range_m"] - target["range_m"]
                speed_error = peak["velocity_m_s"] - target["radial_velocity_m_s"]
                check(close(range_error, target["range_error_m"]) and close(speed_error, target["velocity_error_m_s"]),
                      "Inconsistent sensing errors")
                ranges.append(abs(range_error))
                speeds.append(abs(speed_error))
        counts = {"samples": len(result["samples"]), "covered": covered, "target_trials": observed, "target_hits": len(ranges),
                  "total_outage_s": outage, "range_mae_m": mean(ranges) if ranges else None,
                  "radial_mae_m_s": mean(speeds) if speeds else None}
        check(all(close(value, result[condition][key]) for key, value in counts.items()), f"Bad {condition} summary")
        recalculated[condition] = counts
    return {"scene_id": result["scene_id"], "run_id": result["id"], "complex_probe": complex_probe, **recalculated}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("deployment", type=Path)
    args = parser.parse_args()
    try:
        report = read_run(args.result, args.deployment)
    except (ValueError, OSError, KeyError, TypeError, IndexError) as error:
        parser.exit(1, f"Review failed: {error}\n")
    print(json.dumps(report, indent=2, allow_nan=False))
