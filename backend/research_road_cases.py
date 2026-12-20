"""Scene inputs for the paired single-site road experiment."""

import json
from functools import partial
from hashlib import sha256
from math import dist, isfinite

from .mapped_corridor import MAPPED_ID, read_corridor, trace_corridor
from .propagation import free_space_link
from .urban_geometry import BUILDINGS, ROUTE, SCENE_FILES, check_outdoor, intersects_building
from .verify_oakland_map import FREQUENCY_HZ, POWER_DBM, ROOT, SOURCE, blockers, import_scene

OAKLAND_ID = "west-oakland-osm-2016"
URBAN_ID = ROUTE["id"]
FREE_SPACE_ID = "free-space-road"
AXES = "east,north,up in metres"
BANDWIDTH_HZ, TEMPERATURE_K, NOISE_FIGURE_DB = 20e6, 290, 7
MIN_SINR_DB = 5
NOISE_MW = 1000 * 1.380649e-23 * TEMPERATURE_K * BANDWIDTH_HZ * 10 ** (NOISE_FIGURE_DB / 10)
DEPLOYMENTS = {
    OAKLAND_ID: ROOT / "docs/research-v1.4-deployment.json",
    URBAN_ID: ROOT / "docs/research-v3.0-urban-deployment.json",
}


def urban_input_hashes():
    return {name: sha256((SCENE_FILES / name).read_bytes()).hexdigest()
            for name in ("urbanGeometry.json", "trafficRoute.json")}


def urban_blockers(tx, position):
    return [index for index, box in enumerate(BUILDINGS, 1) if intersects_building(tx, position, box)]


def target_inputs(config):
    if config["scene_id"] != URBAN_ID and "route_north_offset_m" in config:
        raise ValueError("A north offset is supported only for the procedural road.")
    if config["scene_id"] == OAKLAND_ID:
        source_bytes = SOURCE.read_bytes()
        source = json.loads(source_bytes)
        geometry = import_scene(source)
        road = next(road for road in geometry["roads"] if road["osm_way_id"] == config["parked_target_road_way_id"])
        parked = (*road["centerline_m"][config["parked_target_node_index"]], config["target_height_m"])
        return (sha256(source_bytes).hexdigest(), source["attribution"], parked,
                "blocking_osm_way_ids", partial(blockers, buildings=geometry["buildings"]))
    if config["scene_id"] == MAPPED_ID:
        scene = read_corridor(config)
        return (config["map_sha256"], scene["attribution"], scene["parked_target_m"],
                "blocking_osm_way_ids", partial(blockers, buildings=scene["buildings"]))
    if config["scene_id"] == URBAN_ID:
        stations = config["stations_m"]
        parked = config["parked_target_m"]
        if (len(stations) != 2 or stations[0] == stations[1]
                or any(len(point) != 3 or not all(map(isfinite, point)) for point in (*stations, parked))
                or parked in stations):
            raise ValueError("The procedural case requires two distinct stations and a separate parked target in ENU metres.")
        check_outdoor(parked, "Parked target")
        offset = config.get("route_north_offset_m", 0)
        if type(offset) not in (int, float) or not isfinite(offset):
            raise ValueError("Route north offset must be finite and expressed in metres.")
        inputs = urban_input_hashes()
        if offset:
            inputs["route_north_offset_m"] = offset
        digest = sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
        return digest, "RadioTwin-6G procedural intersection", parked, "blocking_building_ids", urban_blockers
    if config["scene_id"] == FREE_SPACE_ID:
        if config.get("axes") != AXES:
            raise ValueError(f"Free-space coordinates must be {AXES}.")
        geometry = {key: config[key] for key in ("axes", "stations_m", "parked_target_m", "route_m", "speed_m_s")}
        digest = sha256(json.dumps(geometry, sort_keys=True, allow_nan=False).encode()).hexdigest()
        return digest, "RadioTwin-6G analytic free-space case", config["parked_target_m"], "blocking_building_ids", empty_blockers
    raise ValueError(f"Unsupported road scene: {config['scene_id']}")


def empty_blockers(tx, position):
    return []


def free_space_deployment(config):
    source_hash, _, parked, _, _ = target_inputs(config)
    stations, route, speed = config["stations_m"], config["route_m"], config["speed_m_s"]
    if (len(stations) != 2 or stations[0] == stations[1] or len(route) < 2 or not isfinite(speed) or speed <= 0
            or any(len(point) != 3 or not all(map(isfinite, point)) for point in (*stations, *route, parked))):
        raise ValueError("Free-space case requires two distinct stations and a moving route in ENU metres.")
    for tx in stations:
        free_space_link(tx, parked, FREQUENCY_HZ, POWER_DBM)
    elapsed = 0.0
    samples = []
    for index, rx in enumerate(route):
        if index:
            interval = dist(route[index - 1], rx) / speed
            if not interval > 0:
                raise ValueError("Consecutive route coordinates must differ.")
            elapsed += interval
        links = []
        for tx in stations:
            link = free_space_link(tx, rx, FREQUENCY_HZ, POWER_DBM)
            # Delay is absolute. The CIR uses a real amplitude at the carrier reference.
            amplitude = 10 ** (-link.fspl_db / 20)
            links.append({"paths": [{"kind": "Direct", "vertices_m": [tx, rx], "delay_ns": link.delay_ns,
                                    "gain_db": -link.fspl_db, "cir_real": amplitude, "cir_imag": 0.0}],
                          "rx_at_30_dbm_dbm": link.received_power_dbm})
        samples.append({"time_s": elapsed, "rx_m": rx, "links": links})
    return {"schema_version": 1, "mode": "analytic", "axes": AXES, "scene_id": FREE_SPACE_ID,
            "input_sha256": source_hash, "stations_m": stations, "frequency_hz": FREQUENCY_HZ,
            "engine": "free-space-link-v1", "variant": "analytic_cpu", "speed_m_s": speed,
            "noise_mw": NOISE_MW, "transmit_powers_dbm": {"single_a": [POWER_DBM]},
            "limits": {"coverage_sinr_db": MIN_SINR_DB}, "samples": samples}


def trace_deployment(config):
    if config["scene_id"] == MAPPED_ID:
        return trace_corridor(config)
    if config["scene_id"] == OAKLAND_ID:
        from .verify_road_deployment import verify

        return verify()

    from .ray_tracing import TRACE_OPTIONS
    from .traffic import trace_traffic

    source_hash, _, _, _, _ = target_inputs(config)
    stations = config["stations_m"]
    offset = config.get("route_north_offset_m", 0)
    runs = [trace_traffic(tuple(site), FREQUENCY_HZ, POWER_DBM, "iso", north_offset_m=offset) for site in stations]
    samples = []
    for left, right in zip(runs[0]["samples"], runs[1]["samples"], strict=True):
        samples.append({"time_s": left["time_s"], "rx_m": left["position_m"], "links": [
            {"paths": point["paths"], "rx_at_30_dbm_dbm": point["incoherent_power_dbm"]} for point in (left, right)
        ]})
    return {"schema_version": 1, "mode": "ray_traced", "scene_id": URBAN_ID, "input_sha256": source_hash,
            "input_files_sha256": urban_input_hashes(), "stations_m": stations, "frequency_hz": FREQUENCY_HZ,
            **({"route_north_offset_m": offset} if offset else {}),
            **{key: runs[0][key] for key in ("engine", "variant", "seed", "path_samples")},
            "trace": TRACE_OPTIONS, "speed_m_s": ROUTE["speed_m_s"], "sample_spacing_m": ROUTE["sample_spacing_m"],
            "noise_mw": NOISE_MW, "transmit_powers_dbm": {"single_a": [POWER_DBM]},
            "limits": {"coverage_sinr_db": MIN_SINR_DB}, "samples": samples}
