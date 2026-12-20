"""Import and check the versioned West Oakland research development scene."""

import argparse
import json
import math
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import quoteattr

from .propagation import C_M_S

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/west-oakland/source.json"
A, F = 6378137.0, 1 / 298.257223563
E2 = F * (2 - F)
FREQUENCY_HZ, POWER_DBM = 3e9, 30
STUDY_RADIUS_M, DEFAULT_HEIGHT_M = 200, 9
COORD_TOL_M, DELAY_TOL_NS = 0.1, 0.02


def prime_vertical(latitude):
    return A / math.sqrt(1 - E2 * math.sin(latitude) ** 2)


def project(origin, point):
    lon0, lat0 = map(math.radians, origin)
    lon, lat = map(math.radians, point)

    def ecef(longitude, latitude):
        n = prime_vertical(latitude)
        return (n * math.cos(latitude) * math.cos(longitude), n * math.cos(latitude) * math.sin(longitude),
                n * (1 - E2) * math.sin(latitude))

    dx, dy, dz = (end - start for start, end in zip(ecef(lon0, lat0), ecef(lon, lat)))
    return (-math.sin(lon0) * dx + math.cos(lon0) * dy,
            -math.sin(lat0) * (math.cos(lon0) * dx + math.sin(lon0) * dy) + math.cos(lat0) * dz)


def local_reference(origin, point):
    lon0, lat0 = map(math.radians, origin)
    lon, lat = map(math.radians, point)
    n = prime_vertical(lat0)
    m = n * (1 - E2) / (1 - E2 * math.sin(lat0) ** 2)
    return (lon - lon0) * n * math.cos(lat0), (lat - lat0) * m


def cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def hull(points):
    ordered = sorted(set(points))
    halves = []
    for direction in (ordered, reversed(ordered)):
        edge = []
        for point in direction:
            while len(edge) >= 2 and cross(edge[-2], edge[-1], point) <= 1e-6:
                edge.pop()
            edge.append(point)
        halves.extend(edge[:-1])
    return halves


def area(vertices):
    return abs(sum(cross((0, 0), a, b) for a, b in zip(vertices, vertices[1:] + vertices[:1]))) / 2


def import_scene(source):
    roads = {row["id"]: row for row in source["roads"]}
    route = roads[202455449]["lonlat_deg"][:4]
    origin = route[0]
    station = roads[250665456]["lonlat_deg"][0]
    controls = []
    for lonlat in (origin, station, route[2], route[3]):
        local, reference = project(origin, lonlat), local_reference(origin, lonlat)
        controls.append({"lonlat_deg": lonlat, "local_m": local, "reference_m": reference,
                         "delta_m": math.dist(local, reference)})
    assert abs(cross(*(control["local_m"] for control in controls[:3]))) > 1
    assert all(control["delta_m"] <= COORD_TOL_M for control in controls)

    buildings, excluded = project_buildings(source["buildings"], origin)
    return {"origin_lonlat_deg": origin, "controls": controls,
            "roads": [{"osm_way_id": row["id"], "name": row["name"],
                       "centerline_m": [project(origin, vertex) for vertex in row["lonlat_deg"]]}
                      for row in roads.values()],
            "buildings": buildings, "excluded_building_way_ids": excluded,
            "tx_m": (*project(origin, station), 6), "trajectory_m": [(*project(origin, point), 2) for point in route]}


def project_buildings(features, origin):
    buildings, excluded = [], []
    for item in features:
        ring = [project(origin, vertex) for vertex in item["lonlat_deg"]]
        footprint = hull(ring)
        footprint_area = area(footprint)
        if (not ring or ring[0] != ring[-1] or len(footprint) < 3 or footprint_area == 0
                or not all(math.hypot(*point) <= STUDY_RADIUS_M for point in ring)
                or area(ring) / footprint_area < 0.90):
            excluded.append(item["id"])
            continue
        height = item["height"] or ""
        levels = item["levels"] or ""
        if height.replace(".", "", 1).isdigit() and float(height) > 0:
            height_m, height_source = float(height), "osm_height_tag"
        elif levels.isdecimal() and int(levels) > 0:
            height_m, height_source = int(levels) * 3, "osm_levels_times_3m"
        else:
            height_m, height_source = DEFAULT_HEIGHT_M, "assumed_9m"
        buildings.append({"osm_way_id": item["id"], "footprint_m": footprint, "height_m": height_m,
                          "height_source": height_source, "original_to_hull_area": area(ring) / footprint_area})
    return buildings, excluded


def load_mesh_scene(path, buildings):
    import sionna.rt as rt

    vertices = [(-220, -220, 0), (220, -220, 0), (220, 220, 0), (-220, 220, 0)]
    faces = [(0, 1, 2), (0, 2, 3)]
    for building in buildings:
        footprint = building["footprint_m"]
        offset, count = len(vertices), len(footprint)
        vertices.extend((x, y, z) for z in (0, building["height_m"]) for x, y in footprint)
        for i in range(count):
            a, b = offset + i, offset + (i + 1) % count
            faces.extend(((a, b, b + count), (a, b + count, a + count)))
        roof = offset + count
        faces.extend((roof, roof + i, roof + i + 1) for i in range(1, count - 1))
    lines = ["ply", "format ascii 1.0", f"element vertex {len(vertices)}",
             "property float x", "property float y", "property float z", f"element face {len(faces)}",
             "property list uchar int vertex_indices", "end_header"]
    lines.extend(f"{x} {y} {z}" for x, y, z in vertices)
    lines.extend(f"3 {a} {b} {c}" for a, b, c in faces)
    path.write_text("\n".join(lines) + "\n", encoding="ascii")
    return rt.load_scene_from_string(f'''<scene version="3.0.0">
        <shape type="ply" id="oakland">
            <string name="filename" value={quoteattr(path.as_posix())}/>
            <bsdf type="itu-radio-material" id="itu-concrete">
                <string name="type" value="concrete"/>
                <float name="thickness" value="0.25"/>
            </bsdf>
        </shape>
    </scene>''', merge_shapes=False)


def blockers(tx, rx, buildings):
    crossed = []
    for building in buildings:
        ring = building["footprint_m"]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            side_a, side_b = cross(tx, rx, a), cross(tx, rx, b)
            side_tx, side_rx = cross(a, b, tx), cross(a, b, rx)
            if side_a * side_b < 0 and side_tx * side_rx < 0:
                fraction = side_tx / (side_tx - side_rx)
                if tx[2] + fraction * (rx[2] - tx[2]) < building["height_m"]:
                    crossed.append(building["osm_way_id"])
                    break
    return crossed


def verify_trace(geometry):
    from .ray_tracing import TRACE_OPTIONS, configure, incoherent_power_dbm, solver_metadata, trace_paths

    tx, trajectory = geometry["tx_m"], geometry["trajectory_m"]
    samples, travelled = [], 0.0
    with TemporaryDirectory() as folder:
        scene = load_mesh_scene(Path(folder) / "oakland.ply", geometry["buildings"])
        configure(scene, tx, trajectory[0], FREQUENCY_HZ, POWER_DBM)
        for i, rx in enumerate(trajectory):
            if i:
                travelled += math.dist(rx, trajectory[i - 1])
            scene.get("rx").position = rx
            paths = trace_paths(scene, tx, rx)
            blocking = blockers(tx, rx, geometry["buildings"])
            visible = any(path["kind"] == "Direct" for path in paths)
            assert visible == (not blocking), (i, blocking, paths)
            for path in paths:
                points = path["vertices_m"]
                length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
                assert abs(path["delay_ns"] - length / C_M_S * 1e9) <= DELAY_TOL_NS
            samples.append({"time_s": travelled / 10, "position_m": rx, "has_los": visible,
                            "blocking_osm_way_ids": blocking, "paths": paths,
                            "incoherent_power_dbm": incoherent_power_dbm(paths, POWER_DBM)})
    assert samples[0]["has_los"] and not samples[-1]["has_los"]
    return {**solver_metadata(), "mode": "ray_traced", "frequency_hz": FREQUENCY_HZ,
            "tx_power_dbm": POWER_DBM, "trace": TRACE_OPTIONS, "samples": samples}


def map_svg(geometry, samples):
    def points(positions):
        return " ".join(f"{p[0]:.5f},{-p[1]:.5f}" for p in positions)

    roads = "".join(f'<polyline points="{points(road["centerline_m"])}"/>' for road in geometry["roads"])
    buildings = "".join(f'<polygon points="{points(row["footprint_m"])}"/>' for row in geometry["buildings"])
    tx = geometry["tx_m"]
    links = "".join(f'<polyline points="{points((tx, row["position_m"]))}" '
                    f'stroke="{"#43d9ac" if row["has_los"] else "#f19574"}"/>' for row in (samples[0], samples[-1]))
    nodes = "".join(f'<circle id="sample-{i}" cx="{row["position_m"][0]:.5f}" '
                    f'cy="{-row["position_m"][1]:.5f}" r="2.5"/>' for i, row in enumerate(samples))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-105 -155 330 320" role="img"
 aria-label="West Oakland historical map, simulated eastbound vehicle and modeled visibility">
 <rect x="-105" y="-155" width="330" height="320" fill="#101b28"/>
 <g fill="#2e4656" stroke="#536b7a" stroke-width="0.6">{buildings}</g>
 <g fill="none" stroke="#7891a0" stroke-width="1">{roads}</g>
 <g fill="none" stroke-width="1.4" stroke-dasharray="4 3">{links}</g>
 <polyline points="{points(geometry["trajectory_m"])}" fill="none" stroke="#f3ca74" stroke-width="2.3"/>
 <g fill="#f3ca74">{nodes}</g>
 <circle id="station" cx="{tx[0]:.5f}" cy="{-tx[1]:.5f}" r="2.8" fill="#a0d2ff"/>
 <g font-family="sans-serif" font-size="8" fill="#edf2f5">
  <text x="-96" y="-138">West Oakland · historical map and simulated radio links</text>
  <text x="200" y="-138">↑ N</text>
  <text x="-96" y="138">Yellow: vehicle route · Green: LoS · Coral: blocked direction</text>
  <a href="https://www.openstreetmap.org/copyright"><text x="-96" y="152" fill="#a0d2ff">© OpenStreetMap contributors · ODbL 1.0</text></a>
 </g>
</svg>
'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--svg", type=Path, required=True)
    args = parser.parse_args()
    source_bytes = SOURCE.read_bytes()
    source = json.loads(source_bytes)
    geometry = import_scene(source)
    trace = verify_trace(geometry)
    evidence = {"schema_version": 1, "scene_id": "west-oakland-osm-2016", "axes": "east,north,up in metres",
                "source_file": SOURCE.relative_to(ROOT).as_posix(), "source_file_sha256": sha256(source_bytes).hexdigest(),
                "source_latest_element_timestamp": source["latest_element_timestamp"], "license": source["license"],
                "geometry": geometry, "trace": trace}
    args.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    args.svg.write_text(map_svg(geometry, trace["samples"]), encoding="utf-8")
    print(f'Buildings: {len(geometry["buildings"])}; max control error: '
          f'{max(row["delta_m"] for row in geometry["controls"]):.6f} m; '
          f'LoS: {[row["has_los"] for row in trace["samples"]]}')
