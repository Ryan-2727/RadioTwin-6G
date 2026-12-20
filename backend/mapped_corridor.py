"""Ray-trace a frozen, georeferenced ENU corridor using the existing road schema."""

import json
import math
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from .verify_oakland_map import FREQUENCY_HZ, POWER_DBM, ROOT, load_mesh_scene

MAPPED_ID = "osm-road-corridor"


def read_corridor(config):
    contents = (ROOT / config["map_path"]).read_bytes()
    if sha256(contents).hexdigest() != config["map_sha256"]:
        raise ValueError("Map bytes differ from the frozen map checksum.")
    scene = json.loads(contents)
    if (scene["schema_version"] != 1 or scene["dataset_id"] != config["dataset_id"]
            or scene["axes"] != config.get("axes") or scene["stations_m"] != config["stations_m"]):
        raise ValueError("Mapped corridor does not match scene, coordinates or station configuration.")
    return scene


def trace_corridor(config):
    from .ray_tracing import TRACE_OPTIONS, configure, incoherent_power_dbm, solver_metadata, trace_paths
    from .research_road_cases import MIN_SINR_DB, NOISE_MW

    scene = read_corridor(config)
    stations = [tuple(point) for point in scene["stations_m"]]
    positions = [tuple(point) for point in scene["positions_m"]]
    if any(math.dist(site, rx) < 1 for site in stations for rx in positions):
        raise ValueError("Mapped route approaches within one metre of a station.")
    samples = []
    with TemporaryDirectory() as folder:
        model = load_mesh_scene(Path(folder) / "corridor.ply", scene["buildings"])
        configure(model, stations[0], positions[0], FREQUENCY_HZ, POWER_DBM)
        for time_s, rx in zip(scene["times_s"], positions, strict=True):
            model.get("rx").position = rx
            links = []
            for tx in stations:
                model.get("tx").position = tx
                paths = trace_paths(model, tx, rx)
                links.append({"paths": paths, "rx_at_30_dbm_dbm": incoherent_power_dbm(paths, POWER_DBM)})
            samples.append({"time_s": time_s, "rx_m": rx, "links": links})
    return {"schema_version": 1, "mode": "ray_traced", "axes": scene["axes"], "scene_id": MAPPED_ID,
            "dataset_id": scene["dataset_id"], "input_sha256": config["map_sha256"], "stations_m": stations,
            "frequency_hz": FREQUENCY_HZ, **solver_metadata(), "trace": TRACE_OPTIONS,
            "speed_m_s": scene["speed_m_s"], "noise_mw": NOISE_MW, "transmit_powers_dbm": {"single_a": [POWER_DBM]},
            "limits": {"coverage_sinr_db": MIN_SINR_DB}, "samples": samples}


def trace_corridor_clutter(config, *, frequency_hz=24e9):
    """Trace 24 GHz monostatic static clutter paths at each corridor station."""
    from .ray_tracing import TRACE_OPTIONS, configure, incoherent_power_dbm, solver_metadata, trace_paths

    scene = read_corridor(config)
    stations = [tuple(point) for point in scene["stations_m"]]
    sites = []
    with TemporaryDirectory() as folder:
        model = load_mesh_scene(Path(folder) / "corridor.ply", scene["buildings"])
        for index, radar in enumerate(stations):
            configure(model, radar, radar, frequency_hz, 0)
            paths = trace_paths(model, radar, radar, los=False)
            gain_db = incoherent_power_dbm(paths, 0)
            amplitude_scale = 10 ** (-gain_db / 20) if gain_db is not None else 0.0
            sites.append({"site_index": index, "radar_m": list(radar), "path_count": len(paths),
                          "incoherent_gain_db": gain_db, "amplitude_scale": amplitude_scale, "paths": paths})
    return {"kind": "research_road_clutter", "schema_version": 1, "mode": "ray_traced", "axes": scene["axes"],
            "scene_id": MAPPED_ID, "dataset_id": scene["dataset_id"], "map_sha256": config["map_sha256"],
            "frequency_hz": frequency_hz, "normalization": "unit_vehicle_reference_power",
            **solver_metadata(), "trace": {**TRACE_OPTIONS, "los": False}, "sites": sites}
