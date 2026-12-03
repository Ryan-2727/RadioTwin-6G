"""SISO line-of-sight and first-order specular tracing for the urban scene."""

import math
from functools import lru_cache
from importlib.metadata import version
from xml.sax.saxutils import escape

import mitsuba as mi
import numpy as np
import sionna.rt as rt
from sionna.rt.constants import InteractionType

from .propagation import GRID_STEP_M, MIN_DISTANCE_M, SCENE_HALF_M
from .rt_lock import rt_lock
from .urban_geometry import BUILDINGS, SCENE_FILES, Box, Point, check_outdoor

MATERIAL_THICKNESS_M = 0.25
PATH_SAMPLES = 32_768
MAP_SAMPLES = 1_000_000
TRACE_OPTIONS = dict(
    max_depth=1, seed=42, los=True, specular_reflection=True,
    diffuse_reflection=False, refraction=False, diffraction=False, edge_diffraction=False,
)


def box_scene(boxes: list[Box] | tuple[Box, ...], *, thickness_m: float = MATERIAL_THICKNESS_M,
              wedges: bool = False) -> rt.Scene:
    """Build boxes with (center x, center y, width, depth, bottom, height) in meters."""
    shape_type = "obj" if wedges else "cube"
    mesh_file = escape((SCENE_FILES / "rt-wedge-box.obj").as_posix(), {'"': "&quot;"})
    mesh_options = f'<string name="filename" value="{mesh_file}"/><boolean name="face_normals" value="true"/>' if wedges else ""
    shapes = "".join(
        f"""
        <shape type="{shape_type}" id="solid-{index}">
            {mesh_options}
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
                <float name="thickness" value="{thickness_m}"/>
            </bsdf>
            {shapes}
        </scene>""", merge_shapes=False)


def configure(scene: rt.Scene, tx: Point, rx: Point, frequency_hz: float,
              tx_power_dbm: float, tx_pattern: str = "iso") -> None:
    scene.frequency = frequency_hz
    scene.tx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern=tx_pattern, polarization="V")
    scene.rx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
    transmitter, receiver = scene.get("tx"), scene.get("rx")
    if transmitter is None:
        scene.add(rt.Transmitter("tx", position=tx, power_dbm=tx_power_dbm))
        scene.add(rt.Receiver("rx", position=rx))
    else:
        transmitter.position = tx
        transmitter.power_dbm = tx_power_dbm
        receiver.position = rx


def solve_paths(scene: rt.Scene, *, synthetic_array: bool = True, max_depth: int = 1,
                diffraction: bool = False, los: bool = True) -> rt.Paths:
    if not 1 <= max_depth <= 3:
        raise ValueError("max_depth must be between 1 and 3.")
    options = {**TRACE_OPTIONS, "max_depth": max_depth, "diffraction": diffraction, "los": los}
    return rt.PathSolver(deterministic=True)(
        scene, samples_per_src=PATH_SAMPLES, max_num_paths_per_src=PATH_SAMPLES,
        synthetic_array=synthetic_array, **options,
    )


def trace_paths(scene: rt.Scene, tx: Point, rx: Point, *, include_doppler: bool = False,
                max_depth: int = 1, diffraction: bool = False, los: bool = True) -> list[dict]:
    rays = solve_paths(scene, max_depth=max_depth, diffraction=diffraction, los=los)
    valid = np.flatnonzero(rays.valid.numpy())
    if not valid.size:
        return []
    coefficients, delays = rays.cir(normalize_delays=False, out_type="numpy")
    interactions = rays.interactions.numpy().reshape(max_depth, -1)
    vertices = rays.vertices.numpy().reshape(max_depth, -1, 3)
    doppler = rays.doppler.numpy().reshape(-1) if include_doppler else None
    paths = []
    for index in valid:
        active = interactions[:, index] != InteractionType.NONE
        if not active.any():
            kind = "Direct"
        else:
            kind = "Diffraction" if (interactions[:, index] == InteractionType.DIFFRACTION).any() else "Reflection"
        points = [tx, *(tuple(vertex.tolist()) for vertex in vertices[active, index]), rx]
        coefficient = complex(coefficients.flat[index])
        gain = abs(coefficient) ** 2
        paths.append({
            "kind": kind, "vertices_m": points, "delay_ns": float(delays.flat[index]) * 1e9,
            "gain_db": 10 * math.log10(gain) if gain > 0 else None,
            "cir_real": coefficient.real, "cir_imag": coefficient.imag,
        })
        if doppler is not None:
            paths[-1]["doppler_hz"] = float(doppler[index])
    return sorted(paths, key=lambda path: (path["delay_ns"], path["vertices_m"][1]))


def trace_coverage(scene: rt.Scene, tx: Point, rx: Point, *, samples_per_tx: int = MAP_SAMPLES,
                   max_depth: int = 1, diffraction: bool = False) -> dict | None:
    if abs(tx[2] - rx[2]) < 1e-4:
        return None
    radio_map = rt.RadioMapSolver()(
        scene, center=(0, 0, rx[2]), orientation=(0, 0, 0),
        size=(2 * SCENE_HALF_M, 2 * SCENE_HALF_M), cell_size=(GRID_STEP_M, GRID_STEP_M),
        samples_per_tx=samples_per_tx, **{**TRACE_OPTIONS, "max_depth": max_depth, "diffraction": diffraction},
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


def urban_scene() -> rt.Scene:
    extent = 2 * SCENE_HALF_M
    return box_scene([(0, 0, extent, extent, -2.9, 2.9), *BUILDINGS])


@lru_cache(maxsize=2)
def _cached_scene(boxes: tuple[Box, ...], thickness_m: float, _variant: str, wedges: bool) -> rt.Scene:
    return box_scene(boxes, thickness_m=thickness_m, wedges=wedges)


def cached_urban_scene(*, wedges: bool = False) -> rt.Scene:
    # The caller holds rt_lock through configuration and all solver calls.
    extent = 2 * SCENE_HALF_M
    return _cached_scene(((0, 0, extent, extent, -2.9, 2.9), *BUILDINGS), MATERIAL_THICKNESS_M, mi.variant(), wedges)


def incoherent_power_dbm(paths: list[dict], tx_power_dbm: float) -> float | None:
    linear_gain = sum(path["cir_real"] ** 2 + path["cir_imag"] ** 2 for path in paths)
    return tx_power_dbm + 10 * math.log10(linear_gain) if linear_gain > 0 else None


def channel_metrics(paths: list[dict], tx_power_dbm: float) -> dict:
    coefficients = [complex(path["cir_real"], path["cir_imag"]) for path in paths]
    coherent_gain = abs(sum(coefficients)) ** 2
    weights = [abs(coefficient) ** 2 for coefficient in coefficients]
    total = sum(weights)
    rms_delay = None
    if total > 0:
        average = sum(weight * path["delay_ns"] for weight, path in zip(weights, paths)) / total
        rms_delay = math.sqrt(sum(weight * (path["delay_ns"] - average) ** 2
                                  for weight, path in zip(weights, paths)) / total)
    return {"coherent_power_dbm": tx_power_dbm + 10 * math.log10(coherent_gain) if coherent_gain > 0 else None,
            "rms_delay_spread_ns": rms_delay}


def solver_metadata() -> dict:
    return {
        "engine": f"Sionna RT {version('sionna-rt')}", "variant": mi.variant(),
        "seed": TRACE_OPTIONS["seed"], "path_samples": PATH_SAMPLES,
    }


def trace_urban(tx: Point, rx: Point, frequency_hz: float, tx_power_dbm: float, tx_pattern: str,
                *, include_coverage: bool = True, max_depth: int = 1, diffraction: bool = False,
                include_channel_metrics: bool = False) -> dict:
    check_outdoor(tx, "TX")
    check_outdoor(rx, "RX")
    if math.dist(tx, rx) < MIN_DISTANCE_M:
        raise ValueError(f"TX and RX must be at least {MIN_DISTANCE_M:g} m apart.")
    with rt_lock:
        scene = cached_urban_scene(wedges=diffraction)
        configure(scene, tx, rx, frequency_hz, tx_power_dbm, tx_pattern)
        paths = trace_paths(scene, tx, rx, max_depth=max_depth, diffraction=diffraction)
        coverage = trace_coverage(scene, tx, rx, max_depth=max_depth, diffraction=diffraction) if include_coverage else None
        return {
            **solver_metadata(),
            "incoherent_power_dbm": incoherent_power_dbm(paths, tx_power_dbm),
            "paths": paths, "coverage": coverage,
            "map_samples": MAP_SAMPLES,
            **(channel_metrics(paths, tx_power_dbm) if include_channel_metrics or max_depth != 1 or diffraction else {}),
        }


def trace_static_clutter(radar: Point, frequency_hz: float) -> dict:
    """Trace monostatic reflection paths between co-located, isotropic ports."""
    check_outdoor(radar, "Radar")
    with rt_lock:
        scene = cached_urban_scene()
        configure(scene, radar, radar, frequency_hz, 0)
        paths = trace_paths(scene, radar, radar, los=False)
        return {**solver_metadata(), "paths": paths}
