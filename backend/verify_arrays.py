"""Check a 2x2 Sionna channel and compare normalized single-stream beams."""

import argparse
import json
import math
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .propagation import C_M_S
from .verify_oakland_map import FREQUENCY_HZ, POWER_DBM, ROOT, SOURCE, import_scene, load_mesh_scene

OFFSETS_HZ = [-10e6, 0, 10e6]
CODEBOOK_DEG = [-45, -20, 0, 20, 45]
ELEMENT_Y_WAVELENGTHS = np.array([-0.25, 0.25])
RECEIVE = np.array([1, 1]) / math.sqrt(2)
DEPLOYMENT = ROOT / "docs/research-v1.4-deployment.json"


def array_pair(scene):
    import sionna.rt as rt

    scene.tx_array = rt.PlanarArray(num_rows=1, num_cols=2, horizontal_spacing=0.5,
                                   pattern="iso", polarization="V")
    scene.rx_array = scene.tx_array


def channel(scene, synthetic_array=True):
    from .ray_tracing import solve_paths

    paths = solve_paths(scene, synthetic_array=synthetic_array)
    return paths.cfr(OFFSETS_HZ, normalize_delays=False, out_type="numpy")[0, :, 0, :, 0, :]


def weights(angle_deg):
    return np.exp(-2j * math.pi * ELEMENT_Y_WAVELENGTHS * math.sin(math.radians(angle_deg))) / math.sqrt(2)


def beam(h, angle_deg):
    return np.einsum("r,rtk,t->k", RECEIVE.conj(), h, weights(angle_deg))


def pairs(h):
    return np.stack((h.real, h.imag), axis=-1).tolist()


def controls():
    import sionna.rt as rt

    from .ray_tracing import configure, trace_paths

    known = np.array([[1 + 1j, 2], [0, 1 - 1j]])
    np.testing.assert_allclose(beam(known[:, :, None], 0), [2], rtol=0, atol=1e-12)
    angle = 25
    tx = (0, 0, 2)
    rx = (100 * math.cos(math.radians(angle)), 100 * math.sin(math.radians(angle)), 2)
    scene = rt.load_scene()
    configure(scene, tx, rx, FREQUENCY_HZ, POWER_DBM)
    scalar, = trace_paths(scene, tx, rx)
    expected_db = -20 * math.log10(4 * math.pi * 100 * FREQUENCY_HZ / C_M_S)
    assert abs(scalar["gain_db"] - expected_db) <= 0.02
    assert abs(scalar["delay_ns"] - 100 / C_M_S * 1e9) <= 0.02

    array_pair(scene)
    synthetic, explicit = channel(scene), channel(scene, False)
    ratio = synthetic[:, :, 1] / explicit[:, :, 1]
    amplitude_error = float(np.max(np.abs(20 * np.log10(np.abs(ratio)))))
    phase_error = float(np.max(np.abs(np.angle(ratio))))
    assert amplitude_error <= 0.03 and phase_error <= 0.03, (amplitude_error, phase_error)
    peak = max(range(-60, 61), key=lambda degrees: abs(beam(synthetic, degrees)[1]))
    assert abs(peak - angle) <= 1, peak
    w = weights(angle)
    independent = sum(RECEIVE[r].conjugate() * synthetic[r, t, 1] * w[t] for r in range(2) for t in range(2))
    np.testing.assert_allclose(independent, beam(synthetic, angle)[1], rtol=0, atol=1e-12)
    return {"tx_m": tx, "rx_m": rx, "angle_deg": angle, "beam_peak_deg": peak,
            "siso": scalar, "siso_expected_gain_db": expected_db, "max_element_amplitude_error_db": amplitude_error,
            "max_element_phase_error_rad": phase_error, "synthetic_h": pairs(synthetic), "explicit_h": pairs(explicit),
            "steered_h_center": [float(independent.real), float(independent.imag)]}


def route_comparison():
    from .ray_tracing import configure

    source = SOURCE.read_bytes()
    geometry = import_scene(json.loads(source))
    deployment_bytes = DEPLOYMENT.read_bytes()
    deployment = json.loads(deployment_bytes)
    assert deployment["input_sha256"] == sha256(source).hexdigest()
    tx = geometry["tx_m"]
    rows = []
    with TemporaryDirectory() as folder:
        scene = load_mesh_scene(Path(folder) / "oakland.ply", geometry["buildings"])
        configure(scene, tx, tuple(deployment["samples"][0]["rx_m"]), FREQUENCY_HZ, POWER_DBM)
        array_pair(scene)
        scene.get("tx").orientation = (-math.pi / 2, 0, 0)
        scene.get("rx").orientation = (-math.pi / 2, 0, 0)
        for sample in deployment["samples"]:
            scene.get("rx").position = tuple(sample["rx_m"])
            h = channel(scene)
            power = [float(np.mean(np.abs(beam(h, degrees)) ** 2)) for degrees in CODEBOOK_DEG]
            values = [POWER_DBM + 10 * math.log10(value) if value > 0 else None for value in power]
            best = int(np.argmax(power)) if max(power) > 0 else None
            rows.append({"time_s": sample["time_s"], "position_m": sample["rx_m"], "h": pairs(h),
                         "fixed_dbm": values[CODEBOOK_DEG.index(0)], "codebook_dbm": values,
                         "best_codebook_angle_deg": CODEBOOK_DEG[best] if best is not None else None,
                         "best_codebook_dbm": values[best] if best is not None else None})
    changes = [row["best_codebook_dbm"] - row["fixed_dbm"] for row in rows if row["fixed_dbm"] is not None]
    assert changes and min(changes) >= 0
    return {"trajectory_sha256": sha256(deployment_bytes).hexdigest(), "tx_m": tx,
            "tx_and_rx_yaw_rad": -math.pi / 2, "samples": rows, "matched_count": len(changes),
            "median_paired_gain_db": float(np.median(changes))}


if __name__ == "__main__":
    from .ray_tracing import solver_metadata

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    controlled, route = controls(), route_comparison()
    result = {"schema_version": 1, "mode": "ray_traced", **solver_metadata(), "carrier_hz": FREQUENCY_HZ,
              "tx_power_dbm": POWER_DBM, "cfr_axes": ["rx_element", "tx_element", "frequency_offset", "real_imag"],
              "offsets_hz": OFFSETS_HZ, "element_local_y_offsets_in_wavelengths": ELEMENT_Y_WAVELENGTHS.tolist(),
              "codebook_deg": CODEBOOK_DEG, "control": controlled, "route": route}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("Beam peak (deg):", controlled["beam_peak_deg"], "element phase error (rad):",
          controlled["max_element_phase_error_rad"], "road oracle median gain (dB):", route["median_paired_gain_db"])
