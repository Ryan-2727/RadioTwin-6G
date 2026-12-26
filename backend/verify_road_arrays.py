"""Compare fixed and codebook beams on a frozen OSM road corridor."""

import argparse
import json
import math
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import numpy as np

from .mapped_corridor import MAPPED_ID, read_corridor
from .research_road_cases import AXES, MIN_SINR_DB, NOISE_MW
from .verify_arrays import CODEBOOK_DEG, ELEMENT_Y_WAVELENGTHS, OFFSETS_HZ, array_pair, beam, channel, pairs
from .verify_oakland_map import FREQUENCY_HZ, POWER_DBM, load_mesh_scene


def beam_powers(h):
    """Return the linear receive power gains for the five beams in codebook order."""
    return np.array([np.mean(np.abs(beam(h, angle)) ** 2) for angle in CODEBOOK_DEG])


def array_summary(rows):
    noise_dbm = 10 * math.log10(NOISE_MW)
    changes = [row["best_codebook_dbm"] - row["fixed_dbm"] for row in rows if row["fixed_dbm"] is not None]
    coverage = {}
    for key in ("fixed", "best_codebook"):
        covered = sum(row[f"{key}_dbm"] is not None and row[f"{key}_dbm"] - noise_dbm >= MIN_SINR_DB
                      for row in rows)
        coverage[key] = {"covered": covered, "coverage_fraction": covered / len(rows)}
    return {"coverage": coverage, "matched_count": len(changes),
            "median_paired_gain_db": median(changes) if changes else None}


def validate_array_record(record):
    """Check the stored beam powers and coverage against every archived complex CFR."""
    expected = {"schema_version": 1, "mode": "ray_traced", "synthetic_array": True, "axes": AXES,
                "carrier_hz": FREQUENCY_HZ, "tx_power_dbm": POWER_DBM,
                "coverage_threshold_db": MIN_SINR_DB, "cfr_axes": ["rx_element", "tx_element", "frequency_offset", "real_imag"],
                "offsets_hz": OFFSETS_HZ, "element_local_y_offsets_in_wavelengths": ELEMENT_Y_WAVELENGTHS.tolist(),
                "codebook_deg": CODEBOOK_DEG}
    def same_db(actual, expected_value):
        if actual is None or expected_value is None:
            return actual is expected_value
        return type(actual) in (int, float) and math.isclose(actual, expected_value, rel_tol=0, abs_tol=1e-7)

    if any(record.get(key) != value for key, value in expected.items()) or not same_db(
            record.get("noise_dbm"), 10 * math.log10(NOISE_MW)):
        raise ValueError("Array record has inconsistent channel, beam or noise metadata.")
    rows = record["samples"]
    if not rows:
        raise ValueError("Array record has no samples.")
    verified_rows = []
    for row in rows:
        parts = np.asarray(row["h"], dtype=float)
        if parts.shape != (2, 2, len(OFFSETS_HZ), 2) or not np.isfinite(parts).all():
            raise ValueError("Array record has an invalid complex CFR.")
        gains = beam_powers(parts[..., 0] + 1j * parts[..., 1])
        values = [POWER_DBM + 10 * math.log10(gain) if gain > 0 else None for gain in gains]
        best_index = int(np.argmax(gains))
        codebook = row["codebook_dbm"]
        fixed, best = values[CODEBOOK_DEG.index(0)], values[best_index]
        if (len(codebook) != len(values) or not all(same_db(a, b) for a, b in zip(codebook, values))
                or not same_db(row["fixed_dbm"], fixed) or not same_db(row["best_codebook_dbm"], best)
                or row["best_codebook_angle_deg"] != (CODEBOOK_DEG[best_index] if best is not None else None)):
            raise ValueError("Array beam power or selection is inconsistent with the archived CFR.")
        verified_rows.append({"fixed_dbm": fixed, "best_codebook_dbm": best})
    summary = array_summary(verified_rows)
    if (record.get("coverage") != summary["coverage"] or record.get("matched_count") != summary["matched_count"]
            or not same_db(record.get("median_paired_gain_db"), summary["median_paired_gain_db"])):
        raise ValueError("Array coverage or paired gain is inconsistent with the verified samples.")


def verify(configuration, site):
    from .ray_tracing import TRACE_OPTIONS, configure, solver_metadata

    if (configuration.get("schema_version") != 1 or configuration.get("scene_id") != MAPPED_ID
            or configuration.get("axes") != AXES):
        raise ValueError(f"Expected a frozen {MAPPED_ID} configuration with {AXES}.")
    corridor = read_corridor(configuration)
    site_index = configuration[f"{site}_site_index"]
    tx = corridor["stations_m"][site_index]
    positions = corridor["positions_m"]
    middle_left, middle_right = positions[(len(positions) - 1) // 2], positions[len(positions) // 2]
    tx_yaw = math.atan2((middle_left[1] + middle_right[1]) / 2 - tx[1],
                        (middle_left[0] + middle_right[0]) / 2 - tx[0])
    segments = list(zip(positions, positions[1:]))
    noise_dbm = 10 * math.log10(NOISE_MW)
    fixed_index = CODEBOOK_DEG.index(0)
    rows = []
    with TemporaryDirectory() as folder:
        scene = load_mesh_scene(Path(folder) / "corridor.ply", corridor["buildings"])
        configure(scene, tx, positions[0], FREQUENCY_HZ, POWER_DBM)
        array_pair(scene)
        scene.get("tx").orientation = (tx_yaw, 0, 0)
        receiver = scene.get("rx")
        for time_s, rx, (begin, end) in zip(corridor["times_s"], positions, [*segments, segments[-1]], strict=True):
            dx, dy = end[0] - begin[0], end[1] - begin[1]
            nx, ny = -dy, dx
            if nx * (tx[0] - rx[0]) + ny * (tx[1] - rx[1]) < 0:
                nx, ny = -nx, -ny
            rx_yaw = math.atan2(ny, nx)
            receiver.position = rx
            receiver.orientation = (rx_yaw, 0, 0)
            h = channel(scene)
            gains = beam_powers(h)
            values = [POWER_DBM + 10 * math.log10(gain) if gain > 0 else None for gain in gains]
            best_index = int(np.argmax(gains))
            fixed, best = values[fixed_index], values[best_index]
            rows.append({"time_s": time_s, "position_m": rx, "rx_yaw_rad": rx_yaw, "h": pairs(h),
                         "fixed_dbm": fixed, "codebook_dbm": values, "best_codebook_dbm": best,
                         "best_codebook_angle_deg": CODEBOOK_DEG[best_index] if best is not None else None})

    summary = array_summary(rows)
    return {"kind": "research_road_arrays", "schema_version": 1, "mode": "ray_traced", **solver_metadata(),
            "trace": TRACE_OPTIONS, "synthetic_array": True, "scene_id": MAPPED_ID,
            "dataset_id": corridor["dataset_id"], "axes": AXES, "map_sha256": configuration["map_sha256"],
            "site": site, "site_index": site_index, "tx_m": tx, "tx_yaw_rad": tx_yaw,
            "orientation_convention": "Yaw from east toward north. Local +X is broadside and elements lie on local Y. "
                                      "TX faces the route midpoint; RX broadside is the route normal facing the TX side.",
            "carrier_hz": FREQUENCY_HZ, "tx_power_dbm": POWER_DBM, "noise_dbm": noise_dbm,
            "coverage_threshold_db": MIN_SINR_DB, "coverage": summary["coverage"],
            "cfr_axes": ["rx_element", "tx_element", "frequency_offset", "real_imag"],
            "offsets_hz": OFFSETS_HZ, "element_local_y_offsets_in_wavelengths": ELEMENT_Y_WAVELENGTHS.tolist(),
            "codebook_deg": CODEBOOK_DEG, "matched_count": summary["matched_count"],
            "median_paired_gain_db": summary["median_paired_gain_db"], "samples": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", choices=("baseline", "comparison"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.config.resolve() == args.output.resolve():
        parser.error("Configuration and output paths must be different.")
    try:
        config_bytes = args.config.read_bytes()
        result = verify(json.loads(config_bytes), args.site)
        result["config_sha256"] = sha256(config_bytes).hexdigest()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    print(json.dumps({key: result[key] for key in ("coverage", "matched_count", "median_paired_gain_db")}, indent=2))
