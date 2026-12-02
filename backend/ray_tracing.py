"""SISO line-of-sight and first-order specular tracing for the urban scene."""

import json
import math
from importlib.metadata import version
from pathlib import Path

import mitsuba as mi
import numpy as np
import sionna.rt as rt
from sionna.rt.constants import InteractionType

from .propagation import GRID_STEP_M, MIN_DISTANCE_M, SCENE_HALF_M

SOURCE = Path(__file__).resolve().parents[1] / "frontend/src/urbanGeometry.json"
URBAN = json.loads(SOURCE.read_text(encoding="utf-8"))
BUILDINGS = [(x, y, width, depth, URBAN["building_base_m"], height)
             for x, y, width, depth, height in URBAN["buildings"]]
MATERIAL_THICKNESS_M = 0.25
PATH_SAMPLES = 32_768
MAP_SAMPLES = 1_000_000
TRACE_OPTIONS = dict(
    max_depth=1, seed=42, los=True, specular_reflection=True,
    diffuse_reflection=False, refraction=False, diffraction=False, edge_diffraction=False,
)
Box = tuple[float, float, float, float, float, float]
Point = tuple[float, float, float]


def box_scene(boxes: list[Box]) -> rt.Scene:
    """Build boxes with (center x, center y, width, depth, bottom, height) in meters."""
    shapes = "".join(
        f"""
        <shape type="cube" id="solid-{index}">
            <transform name="to_world">
                <scale x="{width / 2}" y="{depth / 2}" z="{height / 2}"/>
                <translate x="{x}" y="{y}" z="{bottom + height / 2}"/>
            </transform>
            <ref id="concrete" name="bsdf"/>
        </shape>"""
        for index, (x, y, width, depth, bottom, height) in enumerate(boxes)
    )
    return rt.load_scene_from_string(f"""
        <scene version="3.0.0">
            <bsdf type="itu-radio-material" id="concrete">
                <string name="type" value="concrete"/>
                <float name="thickness" value="{MATERIAL_THICKNESS_M}"/>
            </bsdf>
            {shapes}
        </scene>""", merge_shapes=False)


def configure(scene: rt.Scene, tx: Point, rx: Point, frequency_hz: float,
              tx_power_dbm: float, tx_pattern: str = "iso") -> None:
    scene.frequency = frequency_hz
    scene.tx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern=tx_pattern, polarization="V")
    scene.rx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
    scene.add(rt.Transmitter("tx", position=tx, power_dbm=tx_power_dbm))
    scene.add(rt.Receiver("rx", position=rx))


def trace_paths(scene: rt.Scene, tx: Point, rx: Point) -> list[dict]:
    rays = rt.PathSolver(deterministic=True)(
        scene, samples_per_src=PATH_SAMPLES, max_num_paths_per_src=PATH_SAMPLES, **TRACE_OPTIONS,
    )
    valid = np.flatnonzero(rays.valid.numpy())
    if not valid.size:
        return []
    coefficients, delays = rays.cir(normalize_delays=False, out_type="numpy")
    interactions = rays.interactions.numpy().reshape(-1)
    vertices = rays.vertices.numpy().reshape(-1, 3)
    paths = []
    for index in valid:
        kind = "Direct" if interactions[index] == InteractionType.NONE else "Reflection"
        points = [tx, rx] if kind == "Direct" else [tx, tuple(vertices[index].tolist()), rx]
        coefficient = complex(coefficients.flat[index])
        gain = abs(coefficient) ** 2
        paths.append({
            "kind": kind, "vertices_m": points, "delay_ns": float(delays.flat[index]) * 1e9,
            "gain_db": 10 * math.log10(gain) if gain > 0 else None,
            "cir_real": coefficient.real, "cir_imag": coefficient.imag,
        })
    return sorted(paths, key=lambda path: (path["delay_ns"], path["vertices_m"][1]))


def trace_coverage(scene: rt.Scene, tx: Point, rx: Point) -> dict | None:
    if abs(tx[2] - rx[2]) < 1e-4:
        return None
    radio_map = rt.RadioMapSolver()(
        scene, center=(0, 0, rx[2]), orientation=(0, 0, 0),
        size=(2 * SCENE_HALF_M, 2 * SCENE_HALF_M), cell_size=(GRID_STEP_M, GRID_STEP_M),
        samples_per_tx=MAP_SAMPLES, **TRACE_OPTIONS,
    )
    # The solver starts at the southwest corner. The display starts at the northwest.
    rss = radio_map.rss.numpy()[0, ::-1]
    centers = radio_map.cell_centers.numpy()[::-1]
    sampled = (rss > 0) & (np.linalg.norm(centers - tx, axis=-1) >= MIN_DISTANCE_M)
    rows = np.full(rss.shape, None, dtype=object)
    rows[sampled] = 10 * np.log10(rss[sampled].astype(float)) + 30
    return {
        "height_m": rx[2], "half_extent_m": SCENE_HALF_M, "cell_size_m": GRID_STEP_M,
        "received_power_dbm": rows.tolist(),
    }


def check_outdoor(point: Point, name: str) -> None:
    px, py, pz = point
    if pz <= 0:
        raise ValueError(f"{name} must be above the ground (Z > 0 m).")
    if any(abs(px - x) <= w / 2 and abs(py - y) <= d / 2 and bottom <= pz <= bottom + h
           for x, y, w, d, bottom, h in BUILDINGS):
        raise ValueError(f"{name} must be outside the buildings.")


def urban_scene() -> rt.Scene:
    extent = 2 * SCENE_HALF_M
    return box_scene([(0, 0, extent, extent, -2.9, 2.9), *BUILDINGS])


def incoherent_power_dbm(paths: list[dict], tx_power_dbm: float) -> float | None:
    linear_gain = sum(path["cir_real"] ** 2 + path["cir_imag"] ** 2 for path in paths)
    return tx_power_dbm + 10 * math.log10(linear_gain) if linear_gain > 0 else None


def solver_metadata() -> dict:
    return {
        "engine": f"Sionna RT {version('sionna-rt')}", "variant": mi.variant(),
        "seed": TRACE_OPTIONS["seed"], "path_samples": PATH_SAMPLES,
    }


def trace_urban(tx: Point, rx: Point, frequency_hz: float, tx_power_dbm: float, tx_pattern: str,
                *, include_coverage: bool = True) -> dict:
    check_outdoor(tx, "TX")
    check_outdoor(rx, "RX")
    if math.dist(tx, rx) < MIN_DISTANCE_M:
        raise ValueError(f"TX and RX must be at least {MIN_DISTANCE_M:g} m apart.")
    scene = urban_scene()
    configure(scene, tx, rx, frequency_hz, tx_power_dbm, tx_pattern)
    paths = trace_paths(scene, tx, rx)
    return {
        **solver_metadata(),
        "incoherent_power_dbm": incoherent_power_dbm(paths, tx_power_dbm),
        "paths": paths, "coverage": trace_coverage(scene, tx, rx) if include_coverage else None,
        "map_samples": MAP_SAMPLES,
    }
