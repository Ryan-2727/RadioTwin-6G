"""Verify one-way Doppler and local CIR evolution on the procedural road."""

import argparse
import cmath
import json
import math
from hashlib import sha256
from pathlib import Path

import numpy as np
import sionna.rt as rt

from .propagation import C_M_S
from .ray_tracing import configure, incoherent_power_dbm, solve_paths, solver_metadata, trace_paths, urban_scene
from .urban_geometry import ROUTE, SCENE_FILES, point_from_record, route_samples

FREQUENCY_HZ, POWER_DBM = 3e9, 30
SAMPLE_HZ = 2048
WINDOW_S, MATCH_M = 0.001, 0.05
DOPPLER_REL_LIMIT, PHASE_LIMIT_RAD, CIR_REL_LIMIT = 0.01, 0.02, 0.025


def verify_doppler_controls():
    scene = rt.load_scene()
    configure(scene, (0, 0, 2), (100, 0, 2), FREQUENCY_HZ, POWER_DBM)
    controls = []
    frequency_bins = np.fft.fftfreq(SAMPLE_HZ, 1 / SAMPLE_HZ)
    for east_speed in (0, 10, -10):
        scene.get("rx").velocity = (east_speed, 0, 0)
        paths = solve_paths(scene)
        assert int(paths.valid.numpy().sum()) == 1
        cir, _ = paths.cir(normalize_delays=False, sampling_frequency=SAMPLE_HZ,
                           num_time_steps=SAMPLE_HZ, out_type="numpy")
        expected_hz = -east_speed * FREQUENCY_HZ / C_M_S
        estimated_hz = float(frequency_bins[np.abs(np.fft.fft(cir.reshape(-1))).argmax()])
        assert abs(estimated_hz - expected_hz) <= abs(expected_hz) * DOPPLER_REL_LIMIT
        controls.append({"east_velocity_m_s": east_speed, "expected_one_way_hz": expected_hz,
                         "estimated_one_way_hz": estimated_hz,
                         "solver_one_way_hz": float(paths.doppler.numpy().item()),
                         "monostatic_reference_hz": 2 * expected_hz})
    return controls


def route_evidence():
    positions = route_samples()
    tx = point_from_record(ROUTE["default_tx_m"])
    step_s = ROUTE["sample_spacing_m"] / ROUTE["speed_m_s"]
    velocity = tuple((b - a) / step_s for a, b in zip(positions[0], positions[1]))
    scene = urban_scene()
    configure(scene, tx, positions[0], FREQUENCY_HZ, POWER_DBM)
    receiver = scene.get("rx")
    receiver.velocity = velocity

    def at(time_s):
        rx = tuple(a + b * time_s for a, b in zip(positions[0], velocity))
        receiver.position = rx
        paths = trace_paths(scene, tx, rx, include_doppler=True)
        return {"time_s": time_s, "position_m": rx, "paths": paths,
                "has_los": any(path["kind"] == "Direct" for path in paths),
                "incoherent_power_dbm": incoherent_power_dbm(paths, POWER_DBM)}

    coarse = [at(i * step_s) for i in range(len(positions))]
    fine = [at(i * (step_s / 2)) for i in range(2 * len(positions) - 1)]
    assert coarse == fine[::2]

    def transitions(rows):
        return [{"start_s": a["time_s"], "end_s": b["time_s"], "new_los_state": b["has_los"]}
                for a, b in zip(rows, rows[1:]) if a["has_los"] != b["has_los"]]

    coarse_transitions, fine_transitions = transitions(coarse), transitions(fine)
    transition_errors = []
    for a, b in zip(coarse_transitions, fine_transitions, strict=True):
        assert a["new_los_state"] == b["new_los_state"]
        transition_errors.append(abs(a["end_s"] - b["end_s"]))
    assert transition_errors and max(transition_errors) <= step_s + 1e-12

    def nearby(path, candidates):
        return [candidate for candidate in candidates if candidate["kind"] == path["kind"]
                and all(math.dist(a, b) <= MATCH_M
                        for a, b in zip(path["vertices_m"], candidate["vertices_m"], strict=True))]

    comparisons, unmatched = [], 0
    for row in coarse[:-1]:
        middle = at(row["time_s"] + WINDOW_S / 2)["paths"]
        finish = at(row["time_s"] + WINDOW_S)["paths"]
        for first in row["paths"]:
            mid_matches = nearby(first, middle)
            end_matches = nearby(first, finish)
            if (len(mid_matches) != 1 or len(end_matches) != 1
                    or len(nearby(end_matches[0], row["paths"])) != 1):
                unmatched += 1
                continue
            last = end_matches[0]
            start_cir = complex(first["cir_real"], first["cir_imag"])
            end_cir = complex(last["cir_real"], last["cir_imag"])
            if not start_cir or not end_cir:
                unmatched += 1
                continue
            prediction = start_cir * cmath.exp(2j * math.pi * first["doppler_hz"] * WINDOW_S)
            comparisons.append({"time_s": row["time_s"], "kind": first["kind"],
                                "start_delay_ns": first["delay_ns"], "doppler_hz": first["doppler_hz"],
                                "rerun_cir": [end_cir.real, end_cir.imag],
                                "predicted_cir": [prediction.real, prediction.imag],
                                "phase_error_rad": abs(cmath.phase(prediction / end_cir)),
                                "relative_cir_error": abs(prediction - end_cir) / abs(end_cir)})
    assert {item["kind"] for item in comparisons} == {"Direct", "Reflection"}
    max_phase = max(item["phase_error_rad"] for item in comparisons)
    max_cir = max(item["relative_cir_error"] for item in comparisons)
    assert max_phase <= PHASE_LIMIT_RAD and max_cir <= CIR_REL_LIMIT, (max_phase, max_cir)
    return {"mode": "ray_traced", **solver_metadata(), "route": ROUTE,
            "configuration": {"frequency_hz": FREQUENCY_HZ, "power_dbm": POWER_DBM, "tx_m": tx,
                              "velocity_m_s": velocity, "antenna": "SISO isotropic V", "window_s": WINDOW_S,
                              "coarse_step_s": step_s, "fine_step_s": step_s / 2, "match_m": MATCH_M,
                              "control_sample_hz": SAMPLE_HZ, "control_duration_s": 1},
            "input_sha256": {name: sha256((SCENE_FILES / name).read_bytes()).hexdigest()
                             for name in ("urbanGeometry.json", "trafficRoute.json")},
            "coarse": coarse, "fine": fine, "coarse_transitions": coarse_transitions,
            "fine_transitions": fine_transitions, "transition_errors_s": transition_errors,
            "phase_comparisons": comparisons, "unmatched_paths": unmatched,
            "max_phase_error_rad": max_phase, "max_relative_cir_error": max_cir,
            "limits": {"phase_error_rad": PHASE_LIMIT_RAD, "relative_cir_error": CIR_REL_LIMIT,
                       "relative_doppler_error": DOPPLER_REL_LIMIT, "transition_error_s": step_s}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    controls = verify_doppler_controls()
    result = route_evidence()
    args.output.write_text(json.dumps({**result, "doppler_controls": controls}, indent=2, allow_nan=False) + "\n",
                           encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("transition_errors_s", "max_phase_error_rad",
                                                  "max_relative_cir_error", "unmatched_paths")}, indent=2))
    print("Control Doppler estimates (Hz):", [case["estimated_one_way_hz"] for case in controls])
