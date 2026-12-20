"""Prepare a fixed-policy corridor from OSM XML or the archived Oakland source."""

import argparse
from bisect import bisect_right
import json
import math
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

from backend.mapped_corridor import MAPPED_ID
from backend.research_road_cases import AXES
from backend.verify_oakland_map import ROOT, cross, project, project_buildings

PROTOCOL = ROOT / "examples/research-v4.0/protocol.json"
DRIVABLE = {"residential", "unclassified", "tertiary", "secondary", "primary"}


def osm_features(data):
    root = ElementTree.fromstring(data)
    if root.tag != "osm" or root.find("remark") is not None:
        raise ValueError("Expected complete OSM XML map data.")
    nodes = {node.get("id"): [float(node.get("lon")), float(node.get("lat"))] for node in root.findall("node")}
    roads, buildings = [], []
    for way in root.findall("way"):
        tags = {tag.get("k"): tag.get("v") for tag in way.findall("tag")}
        refs = [node.get("ref") for node in way.findall("nd")]
        if not all(ref in nodes for ref in refs) or len(refs) < 2:
            continue
        geometry = [nodes[ref] for ref in refs]
        feature = {"id": int(way.get("id")), "lonlat_deg": geometry}
        if tags.get("highway") in DRIVABLE and tags.get("tunnel", "no") == "no" and tags.get("bridge", "no") == "no":
            roads.append({**feature, "name": tags.get("name", "Unnamed road"),
                          "lonlat_deg": geometry[::-1] if tags.get("oneway") == "-1" else geometry})
        if tags.get("building") not in (None, "no"):
            buildings.append({**feature, "height": tags.get("height"), "levels": tags.get("building:levels")})
    meta = root.find("meta")
    return {"roads": roads, "buildings": buildings, "snapshot_label": meta.get("osm_base") if meta is not None else None}


def select_route(roads, origin, length, way_id):
    candidates = []
    for road in roads:
        if way_id is not None and road["id"] != way_id:
            continue
        points = list(dict.fromkeys(project(origin, point) for point in road["lonlat_deg"]))
        if len(points) < 2:
            continue
        arcs = [0.0]
        probes = []
        for a, b in zip(points, points[1:]):
            segment = math.dist(a, b)
            tangent = ((b[0] - a[0]) / segment, (b[1] - a[1]) / segment)
            along = min(segment, max(0.0, -sum(x * t for x, t in zip(a, tangent, strict=True))))
            distance = math.hypot(*(x + along * t for x, t in zip(a, tangent, strict=True)))
            probes.append((distance, arcs[-1] + along))
            arcs.append(arcs[-1] + segment)
        if arcs[-1] >= length:
            distance, anchor_arc = min(probes)
            start = min(arcs[-1] - length, max(0.0, anchor_arc - length / 2))
            candidates.append((distance, road["id"], road, points, arcs, start))
    if not candidates:
        raise ValueError("No eligible road way is long enough for the fixed route.")
    _, _, road, points, arcs, start = min(candidates, key=lambda item: item[:2])
    return road, points, arcs, start


def place(points, arcs, along, offset, height):
    index = min(bisect_right(arcs, along) - 1, len(arcs) - 2)
    x, y = points[index]
    xx, yy = points[index + 1]
    length = arcs[index + 1] - arcs[index]
    dx, dy = (xx - x) / length, (yy - y) / length
    step = along - arcs[index]
    return [round(x + step * dx - offset * dy, 6), round(y + step * dy + offset * dx, 6), height]


def outdoor(point, buildings):
    for building in buildings:
        if point[2] > building["height_m"]:
            continue
        ring = building["footprint_m"]
        if all(cross(a, b, point) >= 0 for a, b in zip(ring, ring[1:] + ring[:1])):
            return False
    return True


def prepare(source, origin, protocol, way_id):
    length = protocol["route_length_m"]
    road, points, arcs, start = select_route(source["roads"], origin, length, way_id)
    buildings, excluded = project_buildings(source["buildings"], origin)
    if not buildings:
        raise ValueError("No usable building footprints near the anchor.")
    stations = []
    for fraction, side in zip(protocol["station_along_fractions"], protocol["station_sides"], strict=True):
        candidates = [place(points, arcs, start + fraction * length, side * offset, protocol["station_height_m"])
                      for offset in protocol["station_offsets_m_in_preference_order"]]
        station = next((candidate for candidate in candidates if outdoor(candidate, buildings)), None)
        if station is None:
            raise ValueError("Frozen station rule abstained because all three offsets hit buildings.")
        stations.append(station)
    distances = list(range(0, length + 1, protocol["sample_spacing_m"]))
    positions = [place(points, arcs, start + distance, 0, protocol["vehicle_height_m"]) for distance in distances]
    parked = place(points, arcs, start + protocol["parked_along_fraction"] * length,
                   protocol["parked_offset_m"], protocol["vehicle_height_m"])
    if (not all(outdoor(point, buildings) for point in (*positions, parked))
            or any(math.hypot(*p[:2]) >= 195 for p in (*positions, *stations, parked))):
        raise ValueError("Route or target intersects a building or leaves the mapped window.")
    return {"origin_lonlat_deg": origin, "road_way_id": road["id"], "road_name": road["name"],
            "buildings": buildings, "excluded_building_way_ids": excluded, "stations_m": stations,
            "speed_m_s": protocol["speed_m_s"], "positions_m": positions, "parked_target_m": parked,
            "times_s": [distance / protocol["speed_m_s"] for distance in distances]}


def dump(path, record):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--anchor", nargs=2, type=float, required=True, metavar=("LON", "LAT"))
    parser.add_argument("--way-id", type=int)
    parser.add_argument("--source-url", required=True)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    source = json.loads(raw) if args.input.suffix == ".json" else osm_features(raw)
    protocol = json.loads(PROTOCOL.read_bytes())
    map_path = args.output / "map.json"
    scene = {"schema_version": 1, "dataset_id": args.dataset_id, "axes": AXES,
             "source_url": args.source_url, "raw_sha256": sha256(raw).hexdigest(),
             "snapshot_label": source.get("snapshot_label", source.get("latest_element_timestamp")),
             "attribution": "© OpenStreetMap contributors", "license": "ODbL-1.0",
             "protocol_sha256": sha256(PROTOCOL.read_bytes()).hexdigest(),
             **prepare(source, args.anchor, protocol, args.way_id)}
    args.output.mkdir(parents=True)
    dump(map_path, scene)
    resolved_map = map_path.resolve()
    try:
        stored_map_path = resolved_map.relative_to(ROOT).as_posix()
    except ValueError:
        stored_map_path = resolved_map.as_posix()
    config = {"schema_version": 1, "scene_id": MAPPED_ID, "dataset_id": args.dataset_id, "axes": AXES,
              "map_path": stored_map_path, "map_sha256": sha256(map_path.read_bytes()).hexdigest(),
              "stations_m": scene["stations_m"], "baseline_site_index": 0, "comparison_site_index": 1,
              "reference_range_m": 40, "reference_echo_snr_db": 0, "pfa": 0.001,
              **{key: protocol[key] for key in ("coverage_minimum_improvement_pp", "detection_maximum_loss_pp", "seed")}}
    dump(args.output / "joint.json", config)
    print(f"{args.dataset_id} | way {scene['road_way_id']} | {len(scene['buildings'])} footprint(s)")


if __name__ == "__main__":
    main()
