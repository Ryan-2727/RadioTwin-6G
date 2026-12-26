"""Evaluate 2x2 array codebook beams with 24 GHz RT static clutter and MTI/CFAR on frozen OSM corridors."""

import argparse
import json
import math
from hashlib import sha256
from pathlib import Path
from statistics import mean

import numpy as np

from .isac import CARRIER_HZ, complex_noise, point_echo, range_doppler_power, waveform_metadata
from .mapped_corridor import MAPPED_ID, read_corridor, trace_corridor_clutter
from .ofdm_joint import analyze_spectrum, frequency_response
from .research_road_cases import AXES, target_inputs
from .verify_road_arrays import validate_array_record
from .verify_road_joint import FRAME, serialize_json, target_state

CONDITIONS = (
    ("clean_rect_ca", {"clutter": False, "mti": False, "window": "rect", "cfar_mode": "ca",
                       "interpolate": False, "comm_mode": "fixed_0deg"}),
    ("rt_clutter_rect_ca", {"clutter": True, "mti": False, "window": "rect", "cfar_mode": "ca",
                            "interpolate": False, "comm_mode": "fixed_0deg"}),
    ("rt_clutter_mti_ca", {"clutter": True, "mti": True, "window": "rect", "cfar_mode": "ca",
                           "interpolate": False, "comm_mode": "fixed_0deg"}),
    ("beam_codebook_mti_hann_os", {"clutter": True, "mti": True, "window": "hann", "cfar_mode": "os",
                                   "interpolate": True, "comm_mode": "best_codebook"}),
)


def clutter_response(site_clutter, subcarriers, boost_db=0.0):
    """Return the normalized frequency-domain static clutter transfer vector."""
    paths = site_clutter.get("paths") or []
    scale = float(site_clutter.get("amplitude_scale", 0.0))
    if not paths or scale <= 0:
        return np.zeros(subcarriers, dtype=np.complex128)
    gain = scale * (10 ** (boost_db / 20))
    return gain * frequency_response(paths, subcarriers, synchronize=False)


def sensing_condition_snapshot(tx_grid, noise, truth, pfa, *, clutter_vec=None, mti=False,
                               window="rect", cfar_mode="ca", interpolate=False):
    """Run one matched-noise sensing condition and report target matches and zero-Doppler power fraction."""
    echo = noise.copy()
    for target in truth:
        if target["direct_visible"]:
            echo += 10 ** (target["echo_db_re_reference"] / 20) * point_echo(
                tx_grid, target["range_m"], target["radial_velocity_m_s"])
    if clutter_vec is not None:
        echo += tx_grid * clutter_vec[None, :]
    power = range_doppler_power(echo, tx_grid, window=window, receiver_mode="zf", subtract_dc=mti)
    zero_row = FRAME[0] // 2
    excluded = zero_row if (mti and cfar_mode == "ca") else None
    result = analyze_spectrum(power, pfa, excluded_row=excluded, cfar_mode=cfar_mode, interpolate=interpolate)
    if interpolate:
        for peak in result["detections"]:
            peak.update(peak.pop("interpolated"))
    total_power = float(power.sum())
    zero_fraction = float(power[zero_row, :].sum() / total_power) if total_power > 0 else 0.0

    ranges, velocities, detections = (result[key] for key in ("range_m", "velocity_m_s", "detections"))
    r_bin, v_bin = ranges[1] - ranges[0], velocities[1] - velocities[0]
    used = set()
    evaluated = []
    for base in truth:
        target = dict(base)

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
        evaluated.append(target)
    return {"targets": evaluated, "unmatched_candidates": len(detections) - len(used),
            "zero_doppler_power_fraction": zero_fraction}


def summarize_site(snapshots, array_record, comm_mode):
    """Aggregate communication coverage and moving/parked sensing metrics for one site and condition."""
    coverage_key = "fixed" if comm_mode == "fixed_0deg" else "best_codebook"
    comm_cov = array_record["coverage"][coverage_key]
    all_targets = [target for snap in snapshots for target in snap["targets"]]
    vehicle = [target for target in all_targets if target["name"] == "vehicle"]
    parked = [target for target in all_targets if target["name"] == "parked"]

    def group_stats(items):
        visible = [t for t in items if t["direct_visible"]]
        hits = [t for t in items if t["matched_candidate_index"] is not None]
        return {
            "trials": len(items),
            "visible_trials": len(visible),
            "hits": len(hits),
            "hit_fraction": len(hits) / len(items) if items else 0.0,
            "range_mae_m": mean(abs(t["range_error_m"]) for t in hits) if hits else None,
            "radial_mae_m_s": mean(abs(t["velocity_error_m_s"]) for t in hits) if hits else None,
        }

    total_hits = sum(t["matched_candidate_index"] is not None for t in all_targets)
    return {
        "communication": {
            "mode": comm_mode,
            "covered": comm_cov["covered"],
            "samples": len(array_record["samples"]),
            "coverage_fraction": comm_cov["coverage_fraction"],
            "median_paired_gain_db": array_record["median_paired_gain_db"] if comm_mode == "best_codebook" else 0.0,
        },
        "sensing": {
            "total_trials": len(all_targets),
            "total_hits": total_hits,
            "total_hit_fraction": total_hits / len(all_targets) if all_targets else 0.0,
            "vehicle": group_stats(vehicle),
            "parked": group_stats(parked),
            "unmatched_candidates": sum(snap["unmatched_candidates"] for snap in snapshots),
            "mean_zero_doppler_power_fraction": mean(snap["zero_doppler_power_fraction"] for snap in snapshots),
        },
    }


def evaluate_clutter_beam(configuration, clutter_bytes, arrays_baseline_bytes, arrays_comparison_bytes,
                          *, clutter_boost_db=0.0):
    """Replay matched-noise clutter/MTI/CFAR sensing paired with 2x2 array codebook communication."""
    if configuration.get("schema_version") != 1 or configuration.get("scene_id") != MAPPED_ID:
        raise ValueError(f"Expected a frozen {MAPPED_ID} configuration.")
    source_hash, attribution, parked, blocker_key, scene_blockers = target_inputs(configuration)
    corridor = read_corridor(configuration)
    clutter = json.loads(clutter_bytes)
    arrays = {"baseline": json.loads(arrays_baseline_bytes), "comparison": json.loads(arrays_comparison_bytes)}

    if (clutter.get("kind") != "research_road_clutter" or clutter.get("schema_version") != 1
            or clutter.get("mode") != "ray_traced" or clutter.get("normalization") != "unit_vehicle_reference_power"
            or clutter.get("map_sha256") != source_hash
            or clutter.get("dataset_id") != configuration["dataset_id"]
            or clutter.get("axes") != AXES or clutter.get("frequency_hz") != CARRIER_HZ):
        raise ValueError("Clutter record does not match the frozen corridor configuration or 24 GHz sensing carrier.")
    expected_times = corridor["times_s"]
    expected_positions = corridor["positions_m"]
    for side, record in arrays.items():
        site_index = configuration[f"{side}_site_index"]
        expected_tx = corridor["stations_m"][site_index]
        if (record.get("kind") != "research_road_arrays" or record.get("map_sha256") != source_hash
                or record.get("dataset_id") != configuration["dataset_id"] or record.get("site") != side
                or record.get("site_index") != site_index or record.get("tx_m") != expected_tx):
            raise ValueError(f"Array record for {side} does not match the frozen corridor configuration.")
        side_samples = record.get("samples") or []
        if (len(side_samples) != len(expected_positions)
                or [s["time_s"] for s in side_samples] != expected_times
                or [s["position_m"] for s in side_samples] != expected_positions):
            raise ValueError(f"Array record samples for {side} do not match the frozen corridor trajectory order.")
        validate_array_record(record)

    samples = arrays["baseline"]["samples"]
    positions = [sample["position_m"] for sample in samples]
    times = [sample["time_s"] for sample in samples]
    if len(positions) < 2:
        raise ValueError("Corridor must contain at least two trajectory samples.")

    clutter_by_index = {site["site_index"]: site for site in clutter["sites"]}
    if len(clutter_by_index) != len(clutter["sites"]):
        raise ValueError("Duplicate clutter station record.")
    for side in ("baseline", "comparison"):
        site_index = configuration[f"{side}_site_index"]
        if site_index not in clutter_by_index or clutter_by_index[site_index].get("radar_m") != corridor["stations_m"][site_index]:
            raise ValueError(f"Clutter site for {side} does not match the frozen corridor station.")
        site = clutter_by_index[site_index]
        paths = site["paths"]
        if site["path_count"] != len(paths) or any(
                not all(math.isfinite(path[key]) for key in ("delay_ns", "cir_real", "cir_imag"))
                or path["delay_ns"] < 0 for path in paths):
            raise ValueError("Clutter path count or CIR is inconsistent.")
        gain = sum(path["cir_real"] ** 2 + path["cir_imag"] ** 2 for path in paths)
        gain_db = 10 * math.log10(gain) if gain > 0 else None
        scale = 10 ** (-gain_db / 20) if gain_db is not None else 0.0
        stored_gain = site["incoherent_gain_db"]
        gain_matches = stored_gain == gain_db or (stored_gain is not None and gain_db is not None
                                                 and math.isclose(stored_gain, gain_db, rel_tol=0, abs_tol=1e-7))
        if not gain_matches or not math.isclose(site["amplitude_scale"], scale, rel_tol=1e-9, abs_tol=1e-12):
            raise ValueError("Clutter normalization is inconsistent with its archived CIR.")
    site_vectors = {
        side: clutter_response(clutter_by_index[configuration[f"{side}_site_index"]], FRAME[1], clutter_boost_db)
        for side in ("baseline", "comparison")
    }
    speed = math.dist(positions[1], positions[0]) / (times[1] - times[0])
    per_condition = {name: {"baseline": [], "comparison": []} for name, _ in CONDITIONS}

    for index, rx in enumerate(positions):
        begin, end = (positions[index:index + 2] if index + 1 < len(positions) else positions[index - 1:index + 1])
        seg_len = math.dist(end, begin)
        velocity = [(b - a) * speed / seg_len for a, b in zip(begin, end)]
        data_seed, noise_seed = np.random.SeedSequence([configuration["seed"], index]).spawn(2)
        bits = np.random.default_rng(data_seed).integers(0, 2, size=FRAME, dtype=np.int8)
        grid = 1 - 2 * bits
        noise = complex_noise(np.random.default_rng(noise_seed), FRAME, configuration["reference_echo_snr_db"])

        for side in ("baseline", "comparison"):
            tx = arrays[side]["tx_m"]
            truth = [target_state(name, tx, point, motion, scene_blockers(tx, point), blocker_key,
                                  configuration["reference_range_m"])
                     for name, point, motion in (("vehicle", rx, velocity), ("parked", parked, (0, 0, 0)))]
            for cond_name, spec in CONDITIONS:
                snap = sensing_condition_snapshot(
                    grid, noise, truth, configuration["pfa"],
                    clutter_vec=site_vectors[side] if spec["clutter"] else None,
                    mti=spec["mti"], window=spec["window"], cfar_mode=spec["cfar_mode"],
                    interpolate=spec["interpolate"],
                )
                per_condition[cond_name][side].append(snap)

    conditions_summary = {
        cond_name: {
            "spec": spec,
            "baseline": summarize_site(per_condition[cond_name]["baseline"], arrays["baseline"], spec["comm_mode"]),
            "comparison": summarize_site(per_condition[cond_name]["comparison"], arrays["comparison"], spec["comm_mode"]),
        }
        for cond_name, spec in CONDITIONS
    }
    return {
        "kind": "research_road_clutter_beam",
        "schema_version": 1,
        "scene_id": MAPPED_ID,
        "dataset_id": configuration["dataset_id"],
        "axes": AXES,
        "map_sha256": source_hash,
        "map_attribution": attribution,
        "clutter_sha256": sha256(clutter_bytes).hexdigest(),
        "arrays_baseline_sha256": sha256(arrays_baseline_bytes).hexdigest(),
        "arrays_comparison_sha256": sha256(arrays_comparison_bytes).hexdigest(),
        "clutter_carrier_hz": clutter["frequency_hz"],
        "clutter_boost_db": clutter_boost_db,
        "clutter_path_counts": {
            side: clutter_by_index[configuration[f"{side}_site_index"]]["path_count"]
            for side in ("baseline", "comparison")
        },
        "waveform": waveform_metadata(*FRAME),
        "conditions": conditions_summary,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    clutter_group = parser.add_mutually_exclusive_group(required=True)
    clutter_group.add_argument("--clutter", type=Path, help="Replay archived 24 GHz corridor clutter JSON.")
    clutter_group.add_argument("--clutter-output", type=Path, help="Trace 24 GHz corridor clutter on CUDA and save JSON.")
    parser.add_argument("--arrays-baseline", type=Path, required=True)
    parser.add_argument("--arrays-comparison", type=Path, required=True)
    parser.add_argument("--clutter-boost-db", type=float, default=0.0,
                        help="Relative dB boost above unit vehicle-reference clutter power (default 0.0 dB).")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = [path.resolve() for path in (args.config, args.clutter, args.clutter_output, args.arrays_baseline,
                                         args.arrays_comparison, args.output) if path is not None]
    if len(set(paths)) != len(paths):
        parser.error("Input and output paths must be different.")
    try:
        configuration = json.loads(args.config.read_bytes())
        if args.clutter_output is not None:
            clutter_bytes = serialize_json(trace_corridor_clutter(configuration, frequency_hz=CARRIER_HZ))
            args.clutter_output.parent.mkdir(parents=True, exist_ok=True)
            args.clutter_output.write_bytes(clutter_bytes)
        else:
            clutter_bytes = args.clutter.read_bytes()
        result = evaluate_clutter_beam(
            configuration, clutter_bytes, args.arrays_baseline.read_bytes(), args.arrays_comparison.read_bytes(),
            clutter_boost_db=args.clutter_boost_db,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(serialize_json(result))
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    compact = {
        name: {
            side: {
                "cov": f"{data[side]['communication']['covered']}/{data[side]['communication']['samples']}",
                "veh_hits": f"{data[side]['sensing']['vehicle']['hits']}/{data[side]['sensing']['vehicle']['trials']}",
                "parked_hits": f"{data[side]['sensing']['parked']['hits']}/{data[side]['sensing']['parked']['trials']}",
                "veh_rMAE": round(data[side]['sensing']['vehicle']['range_mae_m'], 3)
                if data[side]['sensing']['vehicle']['range_mae_m'] is not None else None,
                "zero_doppler_frac": round(data[side]['sensing']['mean_zero_doppler_power_fraction'], 6),
            }
            for side in ("baseline", "comparison")
        }
        for name, data in result["conditions"].items()
    }
    print(json.dumps(compact, indent=2))
