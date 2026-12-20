"""Benchmark 6G-ISAC-Lab Phase 5 high-mobility ICI, range walk, and NLOS two-path echoes in RadioTwin-6G."""

import argparse
import json
import math
from hashlib import sha256
from pathlib import Path
from statistics import mean

import numpy as np

from .isac import (
    CARRIER_HZ,
    SUBCARRIER_SPACING_HZ,
    SYMBOL_PERIOD_S,
    complex_noise,
    point_echo,
    range_doppler_power,
    waveform_metadata,
)
from .isac_high_mobility import (
    analytic_ici_fraction,
    diagonal_ici_coefficient,
    point_echo_time_domain,
    two_path_echo_time_domain,
)
from .mapped_corridor import MAPPED_ID, read_corridor
from .ofdm_joint import cfar_threshold, peak_mask
from .propagation import C_M_S
from .research_road_cases import AXES, target_inputs
from .verify_road_joint import FRAME, serialize_json, target_state

SWEEP_SPEEDS_M_S = (0.0, 10.0, 35.0, 60.0, 80.0, 120.0)
CORRIDOR_SPEEDS_M_S = (10.0, 60.0)
SECONDARY_TAP = 0.35 + 0.20j
SECONDARY_EXCESS_SAMPLES = 3.0


def full_axes(m: int, n: int):
    """Return full unambiguous range (m) and signed radial velocity (m/s) axes."""
    r_bin = C_M_S / (2.0 * n * SUBCARRIER_SPACING_HZ)
    v_bin = (C_M_S / CARRIER_HZ) / (2.0 * m * SYMBOL_PERIOD_S)
    return np.arange(n) * r_bin, (np.arange(m) - m // 2) * v_bin


def detect_full_grid(power: np.ndarray, pfa: float, *, cfar_mode: str = "os"):
    """Detect local CFAR peaks across the full unambiguous RD grid."""
    m, n = power.shape
    ranges, velocities = full_axes(m, n)
    threshold = cfar_threshold(power, pfa, cfar_mode)
    peaks = np.argwhere(peak_mask(power, threshold))
    detections = [
        {
            "range_index": int(col),
            "velocity_index": int(row),
            "range_m": float(ranges[col]),
            "velocity_m_s": float(velocities[row]),
            "margin_db": float(10.0 * math.log10(power[row, col] / threshold[row, col]))
            if threshold[row, col] > 0
            else None,
        }
        for row, col in peaks
    ]
    return ranges, velocities, detections


def velocity_sweep_benchmark(
    *,
    range_m: float = 80.0,
    echo_snr_db: float = -18.0,
    pfa: float = 0.001,
    trials: int = 32,
    seed: int = 20261220,
) -> dict:
    """Compare frequency approximation, time-domain ICI, and retarded-time range walk across speeds."""
    m, n = FRAME
    ranges, velocities = full_axes(m, n)
    r_bin, v_bin = float(ranges[1] - ranges[0]), float(velocities[1] - velocities[0])
    wavelength_m = C_M_S / CARRIER_HZ
    obs_s = (m - 1) * SYMBOL_PERIOD_S + (n - 1) / (n * SUBCARRIER_SPACING_HZ)

    data_seed, noise_seed = np.random.SeedSequence(seed).spawn(2)
    bits = np.random.default_rng(data_seed).integers(0, 2, size=FRAME, dtype=np.int8)
    tx = (1 - 2 * bits).astype(np.complex128)
    noise_frames = [
        complex_noise(np.random.default_rng(s), FRAME, echo_snr_db)
        for s in noise_seed.spawn(trials)
    ]

    rows = []
    for speed in SWEEP_SPEEDS_M_S:
        eps_s = 2.0 * speed / (wavelength_m * SUBCARRIER_SPACING_HZ)
        c0_s = diagonal_ici_coefficient(eps_s, n)
        theory_ici = analytic_ici_fraction(speed, n, path_factor=2)
        drift_m = -speed * obs_s
        mid_range_m = range_m + 0.5 * drift_m

        g_freq = point_echo(tx, range_m, speed)
        g_ici = point_echo_time_domain(tx, range_m, speed, range_walk=False)
        g_walk = point_echo_time_domain(tx, range_m, speed, range_walk=True)

        measured_ici = float(np.mean(np.abs(g_ici - c0_s * g_freq) ** 2) / np.mean(np.abs(g_freq) ** 2))
        p_freq = range_doppler_power(g_freq, tx)
        p_ici = range_doppler_power(g_ici, tx)
        p_walk = range_doppler_power(g_walk, tx)

        r_idx = int(np.argmin(np.abs(ranges - range_m)))
        v_idx = int(np.argmin(np.abs(velocities - speed)))
        peak_loss_ici_db = float(10.0 * math.log10(p_freq[v_idx, r_idx] / p_ici[v_idx, r_idx]))
        peak_loss_walk_db = float(10.0 * math.log10(p_freq[v_idx, r_idx] / p_walk[v_idx, r_idx]))

        model_stats = {}
        for name, clean in (("frequency_approx", g_freq), ("time_domain_ici", g_ici), ("time_domain_range_walk", g_walk)):
            hits = 0
            r_errs, v_errs = [], []
            ref_range = mid_range_m if name == "time_domain_range_walk" else range_m
            for noise in noise_frames:
                power = range_doppler_power(clean + noise, tx)
                _, _, detections = detect_full_grid(power, pfa, cfar_mode="ca")
                eligible = [
                    d
                    for d in detections
                    if abs(d["range_m"] - ref_range) / r_bin <= 1.0 + 1e-12
                    and abs(d["velocity_m_s"] - speed) / v_bin <= 1.0 + 1e-12
                ]
                if eligible:
                    best = min(
                        eligible,
                        key=lambda d: math.hypot((d["range_m"] - ref_range) / r_bin, (d["velocity_m_s"] - speed) / v_bin),
                    )
                    hits += 1
                    r_errs.append(abs(best["range_m"] - ref_range))
                    v_errs.append(abs(best["velocity_m_s"] - speed))
            model_stats[name] = {
                "hits": hits,
                "trials": trials,
                "hit_fraction": hits / trials,
                "range_mae_m": mean(r_errs) if r_errs else None,
                "velocity_mae_m_s": mean(v_errs) if v_errs else None,
            }

        rows.append(
            {
                "velocity_m_s": speed,
                "sensing_epsilon": eps_s,
                "analytic_ici_fraction": theory_ici,
                "measured_ici_fraction": measured_ici,
                "frame_range_drift_m": drift_m,
                "clean_peak_loss_ici_db": peak_loss_ici_db,
                "clean_peak_loss_walk_db": peak_loss_walk_db,
                "models": model_stats,
            }
        )
    return {
        "range_m": range_m,
        "echo_snr_db": echo_snr_db,
        "pfa": pfa,
        "trials": trials,
        "seed": seed,
        "range_bin_m": r_bin,
        "velocity_bin_m_s": v_bin,
        "sweep": rows,
    }


def corridor_high_mobility_benchmark(configuration: dict) -> dict:
    """Evaluate frozen OSM corridor sightlines under legacy freq-approx vs time-domain ICI & two-path NLOS."""
    if configuration.get("schema_version") != 1 or configuration.get("scene_id") != MAPPED_ID:
        raise ValueError(f"Expected a frozen {MAPPED_ID} configuration.")
    source_hash, attribution, parked, blocker_key, scene_blockers = target_inputs(configuration)
    corridor = read_corridor(configuration)
    positions = corridor["positions_m"]
    m, n = FRAME
    ranges, velocities = full_axes(m, n)
    r_bin, v_bin = float(ranges[1] - ranges[0]), float(velocities[1] - velocities[0])
    excess_range_m = 0.5 * C_M_S * (SECONDARY_EXCESS_SAMPLES / (n * SUBCARRIER_SPACING_HZ))

    results_by_speed = {}
    for corridor_speed in CORRIDOR_SPEEDS_M_S:
        speed_key = f"{int(corridor_speed)}m_s"
        site_summaries = {}
        for side in ("baseline", "comparison"):
            site_index = configuration[f"{side}_site_index"]
            tx_pos = corridor["stations_m"][site_index]
            per_model = {
                name: {
                    "samples": len(positions),
                    "visible_samples": 0,
                    "blocked_samples": 0,
                    "direct_hits": 0,
                    "secondary_false_locks": 0,
                    "range_errs": [],
                    "vel_errs": [],
                }
                for name in ("frequency_approx", "time_domain_range_walk", "two_path_nlos_aware")
            }

            for idx, rx in enumerate(positions):
                begin, end = (positions[idx:idx + 2] if idx + 1 < len(positions) else positions[idx - 1:idx + 1])
                seg_len = math.dist(end, begin)
                velocity = [(b - a) * corridor_speed / seg_len for a, b in zip(begin, end)]
                data_seed, noise_seed = np.random.SeedSequence([configuration["seed"], int(corridor_speed), idx]).spawn(2)
                bits = np.random.default_rng(data_seed).integers(0, 2, size=FRAME, dtype=np.int8)
                tx_grid = (1 - 2 * bits).astype(np.complex128)
                noise = complex_noise(np.random.default_rng(noise_seed), FRAME, configuration["reference_echo_snr_db"])

                veh = target_state("vehicle", tx_pos, rx, velocity, scene_blockers(tx_pos, rx), blocker_key,
                                   configuration["reference_range_m"])
                prk = target_state("parked", tx_pos, parked, (0.0, 0.0, 0.0), scene_blockers(tx_pos, parked),
                                   blocker_key, configuration["reference_range_m"])

                amp_veh = 10.0 ** (veh["echo_db_re_reference"] / 20.0)
                amp_prk = 10.0 ** (prk["echo_db_re_reference"] / 20.0)

                e_freq = noise.copy()
                e_walk = noise.copy()
                e_twopath = noise.copy()
                if veh["direct_visible"]:
                    e_freq += amp_veh * point_echo(tx_grid, veh["range_m"], veh["radial_velocity_m_s"])
                    e_walk += amp_veh * point_echo_time_domain(tx_grid, veh["range_m"], veh["radial_velocity_m_s"], range_walk=True)
                e_twopath += amp_veh * two_path_echo_time_domain(
                    tx_grid,
                    veh["range_m"],
                    veh["radial_velocity_m_s"],
                    direct_visible=veh["direct_visible"],
                    secondary_excess_delay_samples=SECONDARY_EXCESS_SAMPLES,
                    secondary_tap=SECONDARY_TAP,
                    range_walk=True,
                )
                if prk["direct_visible"]:
                    prk_echo = amp_prk * point_echo(tx_grid, prk["range_m"], 0.0)
                    e_freq += prk_echo
                    e_walk += prk_echo
                    e_twopath += prk_echo

                sec_r = veh["range_m"] + excess_range_m
                sec_v = -veh["radial_velocity_m_s"]

                for name, echo in (
                    ("frequency_approx", e_freq),
                    ("time_domain_range_walk", e_walk),
                    ("two_path_nlos_aware", e_twopath),
                ):
                    stat = per_model[name]
                    if veh["direct_visible"]:
                        stat["visible_samples"] += 1
                    else:
                        stat["blocked_samples"] += 1
                    power = range_doppler_power(echo, tx_grid, window="hann", receiver_mode="zf")
                    _, _, detections = detect_full_grid(power, configuration["pfa"], cfar_mode="os")
                    direct_matches = [
                        d
                        for d in detections
                        if abs(d["range_m"] - veh["range_m"]) / r_bin <= 1.0 + 1e-12
                        and abs(d["velocity_m_s"] - veh["radial_velocity_m_s"]) / v_bin <= 1.0 + 1e-12
                    ]
                    if veh["direct_visible"] and direct_matches:
                        best = min(
                            direct_matches,
                            key=lambda d: math.hypot(
                                (d["range_m"] - veh["range_m"]) / r_bin,
                                (d["velocity_m_s"] - veh["radial_velocity_m_s"]) / v_bin,
                            ),
                        )
                        stat["direct_hits"] += 1
                        stat["range_errs"].append(abs(best["range_m"] - veh["range_m"]))
                        stat["vel_errs"].append(abs(best["velocity_m_s"] - veh["radial_velocity_m_s"]))
                    elif not veh["direct_visible"]:
                        sec_matches = [
                            d
                            for d in detections
                            if abs(d["range_m"] - sec_r) / r_bin <= 1.0 + 1e-12
                            and abs(d["velocity_m_s"] - sec_v) / v_bin <= 1.0 + 1e-12
                        ]
                        if sec_matches:
                            stat["secondary_false_locks"] += 1

            site_summaries[side] = {
                name: {
                    "samples": s["samples"],
                    "visible_samples": s["visible_samples"],
                    "blocked_samples": s["blocked_samples"],
                    "direct_hits": s["direct_hits"],
                    "direct_hit_fraction": s["direct_hits"] / s["visible_samples"] if s["visible_samples"] else None,
                    "blocked_secondary_false_locks": s["secondary_false_locks"],
                    "range_mae_m": mean(s["range_errs"]) if s["range_errs"] else None,
                    "velocity_mae_m_s": mean(s["vel_errs"]) if s["vel_errs"] else None,
                }
                for name, s in per_model.items()
            }
        results_by_speed[speed_key] = site_summaries

    return {
        "kind": "research_road_high_mobility",
        "schema_version": 1,
        "scene_id": MAPPED_ID,
        "dataset_id": configuration["dataset_id"],
        "axes": AXES,
        "map_sha256": source_hash,
        "map_attribution": attribution,
        "source_algorithm_ref": "6G-ISAC-Lab Phase 5 (commit 02272eb)",
        "waveform": waveform_metadata(*FRAME),
        "secondary_path": {
            "excess_delay_samples": SECONDARY_EXCESS_SAMPLES,
            "excess_range_m": excess_range_m,
            "tap_real": SECONDARY_TAP.real,
            "tap_imag": SECONDARY_TAP.imag,
            "velocity_rule": "opposite_sign_of_direct_radial_velocity",
        },
        "corridor_speeds": results_by_speed,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="Optional frozen OSM corridor joint.json for corridor study.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    payload = {
        "kind": "research_v10_3_high_mobility_integration",
        "schema_version": 1,
        "source_algorithm_ref": "6G-ISAC-Lab Phase 5 (commit 02272eb)",
        "waveform": waveform_metadata(*FRAME),
        "velocity_sweep": velocity_sweep_benchmark(),
    }
    if args.config is not None:
        config = json.loads(args.config.read_bytes())
        payload["corridor"] = corridor_high_mobility_benchmark(config)
    raw = serialize_json(payload)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(raw)
    print(json.dumps({"output_sha256": sha256(raw).hexdigest(), "speeds": SWEEP_SPEEDS_M_S}, indent=2))
