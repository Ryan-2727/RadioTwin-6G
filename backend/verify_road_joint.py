"""Evaluate two single-site deployments on matched radio and sensing snapshots."""

import argparse
import json
import math
from hashlib import sha256
from os import linesep
from pathlib import Path
from statistics import mean
from typing import get_args

import numpy as np

from .isac import (
    PROCESSING_DEFAULTS, CfarMode, Modulation, ReceiverMode, Window, bit_shape, complex_noise, modulate,
    point_echo, range_doppler_power, waveform_metadata,
)
from .mapped_corridor import MAPPED_ID
from .ofdm_joint import analyze_spectrum
from .propagation import C_M_S
from .research_road_cases import AXES, DEPLOYMENTS, FREE_SPACE_ID, FREQUENCY_HZ, free_space_deployment, target_inputs, trace_deployment

FRAME = (256, 128)
PROCESSING_CHOICES = {"window": get_args(Window), "cfar_mode": get_args(CfarMode),
                      "interpolate": (False, True), "modulation": get_args(Modulation),
                      "receiver_mode": get_args(ReceiverMode)}


def resolve_processing(options):
    if not isinstance(options, dict):
        raise ValueError("processing must be a JSON object.")
    for key, value in options.items():
        if key not in PROCESSING_CHOICES:
            raise ValueError(f"Unsupported processing key: {key}.")
        choices = PROCESSING_CHOICES[key]
        if type(value) is not type(choices[0]) or value not in choices:
            raise ValueError(f"Invalid processing.{key}: expected one of {choices}.")
    return {key: options.get(key, PROCESSING_DEFAULTS[key]) for key in PROCESSING_CHOICES}


def target_state(name, tx, position, velocity, blocked, blocker_key, reference_range):
    distance = math.dist(tx, position)
    speed = sum((a - b) * v for a, b, v in zip(tx, position, velocity)) / distance
    return {"name": name, "position_m": position, "radial_velocity_m_s": speed, "range_m": distance,
            "round_trip_delay_ns": 2e9 * distance / C_M_S, "direct_visible": not blocked,
            blocker_key: blocked, "echo_db_re_reference": -40 * math.log10(distance / reference_range)}


def sensing_snapshot(tx_grid, noise, truth, pfa, include_spectrum=False, *, processing=None):
    echo = noise.copy()
    for target in truth:
        if target["direct_visible"]:
            echo += 10 ** (target["echo_db_re_reference"] / 20) * point_echo(
                tx_grid, target["range_m"], target["radial_velocity_m_s"])
    if processing is None:
        result = analyze_spectrum(range_doppler_power(echo, tx_grid), pfa)
    else:
        power = range_doppler_power(echo, tx_grid, window=processing["window"],
                                    receiver_mode=processing["receiver_mode"])
        result = analyze_spectrum(power, pfa, cfar_mode=processing["cfar_mode"],
                                  interpolate=processing["interpolate"])
        if processing["interpolate"]:
            for peak in result["detections"]:
                peak.update(peak.pop("interpolated"))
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
    snapshot = {"targets": truth, "detections": detections, "unmatched_candidates": len(detections) - len(used)}
    if include_spectrum:
        snapshot["spectrum"] = {key: result[key] for key in ("range_m", "velocity_m_s", "relative_power_db")}
    return snapshot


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


def verify(configuration, deployment_path=None, *, spectrum_sample=None):
    scene_id = configuration["scene_id"]
    if deployment_path is None and scene_id == MAPPED_ID:
        raise ValueError("Mapped corridors require --deployment or --deployment-output.")
    if deployment_path is None and scene_id == FREE_SPACE_ID:
        deployment_bytes = serialize_json(free_space_deployment(configuration))
    else:
        deployment_bytes = (deployment_path or DEPLOYMENTS[scene_id]).read_bytes()
    return evaluate(configuration, deployment_bytes, spectrum_sample=spectrum_sample)


def serialize_json(data):
    return (json.dumps(data, indent=2, allow_nan=False) + "\n").replace("\n", linesep).encode()


def evaluate(configuration, deployment_bytes, *, spectrum_sample=None):
    processing = resolve_processing(configuration["processing"]) if "processing" in configuration else None
    source_hash, attribution, parked, blocker_key, scene_blockers = target_inputs(configuration)
    deployment = json.loads(deployment_bytes)
    if (configuration.get("axes", AXES) != AXES or deployment.get("axes", AXES) != AXES
            or deployment["frequency_hz"] != FREQUENCY_HZ):
        raise ValueError(f"Expected {AXES} and a communication carrier of 3e9 Hz.")
    expected_mode = "analytic" if configuration["scene_id"] == FREE_SPACE_ID else "ray_traced"
    if (source_hash != deployment["input_sha256"] or configuration["scene_id"] != deployment["scene_id"]
            or deployment["mode"] != expected_mode
            or configuration.get("stations_m", deployment["stations_m"]) != deployment["stations_m"]):
        raise ValueError("Deployment does not match the configured scene and stations.")
    noise_dbm = 10 * math.log10(deployment["noise_mw"])
    rows = []
    samples = deployment["samples"]
    if spectrum_sample is not None and not 0 <= spectrum_sample < len(samples):
        raise ValueError(f"Spectrum sample must be between 0 and {len(samples) - 1}.")
    for index, sample in enumerate(samples):
        rx = sample["rx_m"]
        begin, end = (samples[index:index + 2] if index + 1 < len(samples) else samples[index - 1:index + 1])
        distance = math.dist(end["rx_m"], begin["rx_m"])
        velocity = [(b - a) * deployment["speed_m_s"] / distance for a, b in zip(begin["rx_m"], end["rx_m"])]
        data_seed, noise_seed = np.random.SeedSequence([configuration["seed"], index]).spawn(2)
        if processing is None:
            bits = np.random.default_rng(data_seed).integers(0, 2, size=FRAME, dtype=np.int8)
            grid = 1 - 2 * bits
        else:
            modulation = processing["modulation"]
            bits = np.random.default_rng(data_seed).integers(0, 2, size=bit_shape(FRAME, modulation), dtype=np.int8)
            grid = modulate(bits, modulation)
        noise = complex_noise(np.random.default_rng(noise_seed), FRAME, configuration["reference_echo_snr_db"])
        row = {"time_s": sample["time_s"], "vehicle_position_m": rx, "vehicle_velocity_m_s": velocity}
        for key in ("baseline", "comparison"):
            site = configuration[f"{key}_site_index"]
            tx = deployment["stations_m"][site]
            truth = [target_state(name, tx, point, motion, scene_blockers(tx, point), blocker_key,
                                  configuration["reference_range_m"])
                     for name, point, motion in (("vehicle", rx, velocity), ("parked", parked, (0, 0, 0)))]
            link = sample["links"][site]
            rss = link["rx_at_30_dbm_dbm"]
            row[key] = {"received_power_dbm": rss, "snr_db": rss - noise_dbm if rss is not None else None,
                        "path_count": len(link["paths"]),
                        "sensing": sensing_snapshot(grid, noise, truth, configuration["pfa"],
                                                    include_spectrum=key == "baseline" and index == spectrum_sample,
                                                    processing=processing)}
        rows.append(row)

    limit_db = deployment["limits"]["coverage_sinr_db"]
    baseline, comparison = (summarize(rows, key, limit_db) for key in ("baseline", "comparison"))
    delta_coverage = 100 * (comparison["coverage_fraction"] - baseline["coverage_fraction"])
    delta_detection = 100 * (comparison["target_hit_fraction"] - baseline["target_hit_fraction"])
    return {"kind": "research_road_joint", "schema_version": 1, "id": sha256(
                (source_hash + sha256(deployment_bytes).hexdigest() + json.dumps(configuration, sort_keys=True)).encode()
            ).hexdigest(), "scene_id": configuration["scene_id"], "axes": AXES,
            "configuration": configuration, "source_sha256": source_hash,
            "deployment_sha256": sha256(deployment_bytes).hexdigest(), "map_attribution": attribution,
            "communication": {"mode": deployment["mode"], "carrier_hz": deployment["frequency_hz"],
                              "backend": deployment["variant"], "engine": deployment["engine"],
                              "noise_dbm": noise_dbm, "coverage_threshold_db": limit_db},
            "sensing": {"mode": "analytic", "model": "direct-monostatic-point-target", "waveform": waveform_metadata(*FRAME),
                        **({"processing": processing} if processing is not None else {})},
            "baseline": baseline, "comparison": comparison, "samples": rows,
            "coverage_change_pp": delta_coverage, "target_hit_change_pp": delta_detection,
            "meets_improvement_criteria": delta_coverage >= configuration["coverage_minimum_improvement_pp"]
            and delta_detection >= -configuration["detection_maximum_loss_pp"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    deployment = parser.add_mutually_exclusive_group()
    deployment.add_argument("--deployment", type=Path, help="Replay a matching deployment JSON.")
    deployment.add_argument("--deployment-output", "--trace-output", type=Path,
                            help="Compute the deployment and save its path data before replay.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--spectrum-sample", type=int, help="Export the baseline range-Doppler grid at this zero-based sample.")
    args = parser.parse_args()
    configuration = json.loads(args.config.read_bytes())
    scene_id = configuration.get("scene_id")
    if configuration.get("schema_version") != 1 or scene_id not in (*DEPLOYMENTS, FREE_SPACE_ID, MAPPED_ID):
        parser.error("Unsupported road experiment configuration.")
    path_arguments = [path.resolve() for path in (args.config, args.deployment, args.deployment_output, args.output)
                      if path is not None]
    if len(set(path_arguments)) != len(path_arguments):
        parser.error("Configuration, deployment and joint paths must be different.")
    try:
        if args.deployment_output is not None:
            compute = free_space_deployment if scene_id == FREE_SPACE_ID else trace_deployment
            deployment_bytes = serialize_json(compute(configuration))
            evidence = evaluate(configuration, deployment_bytes, spectrum_sample=args.spectrum_sample)
            args.deployment_output.parent.mkdir(parents=True, exist_ok=True)
            args.deployment_output.write_bytes(deployment_bytes)
        else:
            evidence = verify(configuration, args.deployment, spectrum_sample=args.spectrum_sample)
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(serialize_json(evidence))
    print(json.dumps({key: evidence[key] for key in ("baseline", "comparison", "meets_improvement_criteria")}, indent=2))
