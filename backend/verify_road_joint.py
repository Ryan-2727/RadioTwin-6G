"""Evaluate two single-site deployments on matched radio and sensing snapshots."""

import argparse
import json
import math
from hashlib import sha256
from pathlib import Path
from statistics import mean

import numpy as np

from .isac import complex_noise, point_echo, range_doppler_power, waveform_metadata
from .ofdm_joint import analyze_spectrum
from .propagation import C_M_S
from .verify_oakland_map import ROOT, SOURCE, blockers, import_scene

FRAME = (256, 128)
DEPLOYMENT = ROOT / "docs/research-v1.4-deployment.json"


def target_state(name, tx, position, velocity, buildings, reference_range):
    distance = math.dist(tx, position)
    speed = sum((a - b) * v for a, b, v in zip(tx, position, velocity)) / distance
    blocked = blockers(tx, position, buildings)
    return {"name": name, "position_m": position, "radial_velocity_m_s": speed, "range_m": distance,
            "round_trip_delay_ns": 2e9 * distance / C_M_S, "direct_visible": not blocked,
            "blocking_osm_way_ids": blocked, "echo_db_re_reference": -40 * math.log10(distance / reference_range)}


def sensing_snapshot(tx_grid, noise, truth, pfa):
    echo = noise.copy()
    for target in truth:
        if target["direct_visible"]:
            echo += 10 ** (target["echo_db_re_reference"] / 20) * point_echo(
                tx_grid, target["range_m"], target["radial_velocity_m_s"])
    result = analyze_spectrum(range_doppler_power(echo, tx_grid), pfa)
    ranges, velocities, detections = (result[key] for key in ("range_m", "velocity_m_s", "detections"))
    r_bin, v_bin = ranges[1] - ranges[0], velocities[1] - velocities[0]
    used = set()
    for target in truth:
        def error(i):
            peak = detections[i]
            return ((peak["range_m"] - target["range_m"]) / r_bin,
                    (peak["velocity_m_s"] - target["radial_velocity_m_s"]) / v_bin)

        eligible = [i for i in range(len(detections)) if i not in used and max(map(abs, error(i))) <= 1 + 1e-12]
        match = min(eligible, key=lambda i: math.hypot(*error(i))) if target["direct_visible"] and eligible else None
        target["matched_candidate_index"] = match
        target["range_error_m"] = detections[match]["range_m"] - target["range_m"] if match is not None else None
        target["velocity_error_m_s"] = (detections[match]["velocity_m_s"] - target["radial_velocity_m_s"]
                                       if match is not None else None)
        if match is not None:
            used.add(match)
    return {"targets": truth, "detections": detections, "unmatched_candidates": len(detections) - len(used)}


def summarize(rows, key, coverage_threshold_db):
    covered = [row[key]["snr_db"] is not None and row[key]["snr_db"] >= coverage_threshold_db for row in rows]
    targets = [target for row in rows for target in row[key]["sensing"]["targets"]]
    misses = sum(not target["direct_visible"] for target in targets)
    hit = [target for target in targets if target["matched_candidate_index"] is not None]
    intervals = [next_row["time_s"] - row["time_s"] for row, next_row in zip(rows, rows[1:])]
    return {"samples": len(rows), "covered": sum(covered), "coverage_fraction": sum(covered) / len(rows),
            "total_outage_s": sum(interval for ok, interval in zip(covered[:-1], intervals, strict=True) if not ok),
            "target_trials": len(targets), "visible_target_trials": len(targets) - misses, "target_hits": len(hit),
            "target_hit_fraction": len(hit) / len(targets),
            "visible_target_hit_fraction": len(hit) / (len(targets) - misses) if len(targets) > misses else None,
            "range_mae_m": mean(abs(target["range_error_m"]) for target in hit) if hit else None,
            "radial_mae_m_s": mean(abs(target["velocity_error_m_s"]) for target in hit) if hit else None,
            "unmatched_candidates": sum(row[key]["sensing"]["unmatched_candidates"] for row in rows)}


def verify(configuration, deployment_path=DEPLOYMENT):
    source_bytes = SOURCE.read_bytes()
    source = json.loads(source_bytes)
    geometry = import_scene(source)
    deployment_bytes = deployment_path.read_bytes()
    deployment = json.loads(deployment_bytes)
    source_hash = sha256(source_bytes).hexdigest()
    assert source_hash == deployment["input_sha256"] and configuration["scene_id"] == deployment["scene_id"]
    parked_road = next(road for road in geometry["roads"] if road["osm_way_id"] == configuration["parked_target_road_way_id"])
    parked = (*parked_road["centerline_m"][configuration["parked_target_node_index"]], configuration["target_height_m"])
    noise_dbm = 10 * math.log10(deployment["noise_mw"])
    rows = []
    samples = deployment["samples"]
    for index, sample in enumerate(samples):
        rx = sample["rx_m"]
        begin, end = (samples[index:index + 2] if index + 1 < len(samples) else samples[index - 1:index + 1])
        distance = math.dist(end["rx_m"], begin["rx_m"])
        velocity = [(b - a) * deployment["speed_m_s"] / distance for a, b in zip(begin["rx_m"], end["rx_m"])]
        data_seed, noise_seed = np.random.SeedSequence([configuration["seed"], index]).spawn(2)
        bits = np.random.default_rng(data_seed).integers(0, 2, size=FRAME, dtype=np.int8)
        grid = 1 - 2 * bits
        noise = complex_noise(np.random.default_rng(noise_seed), FRAME, configuration["reference_echo_snr_db"])
        row = {"time_s": sample["time_s"], "vehicle_position_m": rx, "vehicle_velocity_m_s": velocity}
        for key in ("baseline", "comparison"):
            site = configuration[f"{key}_site_index"]
            tx = deployment["stations_m"][site]
            truth = [target_state(name, tx, point, motion, geometry["buildings"], configuration["reference_range_m"])
                     for name, point, motion in (("vehicle", rx, velocity), ("parked", parked, (0, 0, 0)))]
            link = sample["links"][site]
            rss = link["rx_at_30_dbm_dbm"]
            row[key] = {"received_power_dbm": rss, "snr_db": rss - noise_dbm if rss is not None else None,
                        "path_count": len(link["paths"]),
                        "sensing": sensing_snapshot(grid, noise, truth, configuration["pfa"])}
        rows.append(row)

    limit_db = deployment["limits"]["coverage_sinr_db"]
    baseline, comparison = (summarize(rows, key, limit_db) for key in ("baseline", "comparison"))
    delta_coverage = 100 * (comparison["coverage_fraction"] - baseline["coverage_fraction"])
    delta_detection = 100 * (comparison["target_hit_fraction"] - baseline["target_hit_fraction"])
    return {"kind": "research_road_joint", "schema_version": 1, "id": sha256(
                (source_hash + sha256(deployment_bytes).hexdigest() + json.dumps(configuration, sort_keys=True)).encode()
            ).hexdigest(), "scene_id": configuration["scene_id"], "axes": "east,north,up in metres",
            "configuration": configuration, "source_sha256": source_hash,
            "deployment_sha256": sha256(deployment_bytes).hexdigest(), "map_attribution": source["attribution"],
            "communication": {"mode": "ray_traced", "carrier_hz": deployment["frequency_hz"],
                              "backend": deployment["variant"], "engine": deployment["engine"],
                              "noise_dbm": noise_dbm, "coverage_threshold_db": limit_db},
            "sensing": {"mode": "analytic", "model": "direct-monostatic-point-target", "waveform": waveform_metadata(*FRAME)},
            "baseline": baseline, "comparison": comparison, "samples": rows,
            "coverage_change_pp": delta_coverage, "target_hit_change_pp": delta_detection,
            "meets_improvement_criteria": delta_coverage >= configuration["coverage_minimum_improvement_pp"]
            and delta_detection >= -configuration["detection_maximum_loss_pp"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--deployment", type=Path, default=DEPLOYMENT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evidence = verify(json.loads(args.config.read_bytes()), args.deployment)
    args.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: evidence[key] for key in ("baseline", "comparison", "meets_improvement_criteria")}, indent=2))
