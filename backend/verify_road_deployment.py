"""Compare single and dual roadside sites on the versioned Oakland route."""

import argparse
import json
import math
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .ray_tracing import TRACE_OPTIONS, configure, incoherent_power_dbm, solver_metadata, trace_paths
from .verify_oakland_map import FREQUENCY_HZ, POWER_DBM, SOURCE, import_scene, load_mesh_scene

SPACING_M, SPEED_M_S = 3, 10
BANDWIDTH_HZ, TEMPERATURE_K, NOISE_FIGURE_DB = 20e6, 290, 7
MIN_SINR_DB, COVERAGE_IMPROVEMENT_PP, MAX_P5_LOSS_DB = 5, 5, 3
NOISE_MW = 1000 * 1.380649e-23 * TEMPERATURE_K * BANDWIDTH_HZ * 10 ** (NOISE_FIGURE_DB / 10)


def received_mw(power_dbm):
    return 0.0 if power_dbm is None else 10 ** (power_dbm / 10)


def associate(powers, noise_mw):
    station, desired = max(enumerate(powers), key=lambda item: item[1])
    if desired <= 0:
        return None, None
    interference = sum(power for i, power in enumerate(powers) if i != station)
    return station, 10 * math.log10(desired / (noise_mw + interference))


def summarize(rows, times):
    valid = [row["sinr_db"] for row in rows if row["sinr_db"] is not None]
    covered = [row["sinr_db"] is not None and row["sinr_db"] >= MIN_SINR_DB for row in rows]
    longest = current = 0.0
    for is_covered, interval in zip(covered[:-1], np.diff(times), strict=True):
        current = 0 if is_covered else current + float(interval)
        longest = max(longest, current)
    return {"sample_count": len(rows), "covered_count": sum(covered), "coverage_fraction": sum(covered) / len(rows),
            "outage_fraction": 1 - sum(covered) / len(rows), "no_link_fraction": 1 - len(valid) / len(rows),
            "p5_sinr_db": float(np.quantile(valid, 0.05)) if valid else None, "longest_outage_s": longest}


def verify():
    winner, small_sinr = associate([1, 3], 0.5)
    assert winner == 1 and abs(small_sinr - 3.0103) < 0.1
    assert associate([0, 0], NOISE_MW) == (None, None)
    source_bytes = SOURCE.read_bytes()
    geometry = import_scene(json.loads(source_bytes))
    willow = next(road["centerline_m"][2] for road in geometry["roads"] if road["osm_way_id"] == 162921793)
    stations = [geometry["tx_m"], (*willow, 6)]
    route = np.asarray(geometry["trajectory_m"])
    arc = np.r_[0, np.linalg.norm(np.diff(route, axis=0), axis=1).cumsum()]
    distances = np.r_[np.arange(0, arc[-1], SPACING_M), arc[-1]]
    positions = np.stack([np.interp(distances, arc, axis) for axis in route.T], axis=1)
    times = (distances / SPEED_M_S).tolist()
    samples = []
    with TemporaryDirectory() as folder:
        scene = load_mesh_scene(Path(folder) / "oakland.ply", geometry["buildings"])
        configure(scene, stations[0], tuple(positions[0].tolist()), FREQUENCY_HZ, POWER_DBM)
        for time_s, position in zip(times, positions, strict=True):
            rx = tuple(position.tolist())
            scene.get("rx").position = rx
            links = []
            for tx in stations:
                scene.get("tx").position = tx
                paths = trace_paths(scene, tx, rx)
                links.append({"paths": paths, "rx_at_30_dbm_dbm": incoherent_power_dbm(paths, POWER_DBM)})
            a, b = (received_mw(link["rx_at_30_dbm_dbm"]) for link in links)
            conditions = {}
            for key, received in (("single_a", [a]), ("equal_total", [a / 2, b / 2]),
                                  ("equal_per_site", [a, b])):
                serving, sinr = associate(received, NOISE_MW)
                conditions[key] = {"serving_site_index": serving, "sinr_db": sinr}
            base, paired = (conditions[key]["sinr_db"] for key in ("single_a", "equal_total"))
            samples.append({"time_s": time_s, "rx_m": rx, "links": links, "conditions": conditions,
                            "equal_total_delta_sinr_db": paired - base if paired is not None and base is not None else None})
    summaries = {key: summarize([sample["conditions"][key] for sample in samples], times)
                 for key in samples[0]["conditions"]}
    baseline, comparison = (summaries[key] for key in ("single_a", "equal_total"))
    delta_coverage_pp = 100 * (comparison["coverage_fraction"] - baseline["coverage_fraction"])
    delta_p5_db = comparison["p5_sinr_db"] - baseline["p5_sinr_db"]
    return {"schema_version": 1, "mode": "ray_traced", "scene_id": "west-oakland-osm-2016", **solver_metadata(),
            "input_sha256": sha256(source_bytes).hexdigest(), "stations_m": stations, "frequency_hz": FREQUENCY_HZ,
            "trace": TRACE_OPTIONS, "sample_spacing_m": SPACING_M, "speed_m_s": SPEED_M_S,
            "bandwidth_hz": BANDWIDTH_HZ, "temperature_k": TEMPERATURE_K, "noise_figure_db": NOISE_FIGURE_DB,
            "noise_mw": NOISE_MW, "transmit_powers_dbm": {"single_a": [POWER_DBM],
            "equal_total": [POWER_DBM - 10 * math.log10(2)] * 2, "equal_per_site": [POWER_DBM] * 2},
            "limits": {"coverage_sinr_db": MIN_SINR_DB, "minimum_improvement_pp": COVERAGE_IMPROVEMENT_PP,
                       "maximum_p5_loss_db": MAX_P5_LOSS_DB},
            "summary": summaries, "paired_equal_total_coverage_change_pp": delta_coverage_pp,
            "paired_equal_total_p5_change_db": delta_p5_db, "meets_improvement_criteria": (
                delta_coverage_pp >= COVERAGE_IMPROVEMENT_PP and delta_p5_db >= -MAX_P5_LOSS_DB), "samples": samples}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"summary": result["summary"], "improvement": result["meets_improvement_criteria"]}, indent=2))
