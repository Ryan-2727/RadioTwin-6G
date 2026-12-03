"""Verify and optionally write the two real V0.5 comparison runs."""

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from .api import ExperimentPoint, RayTracingRequest, experiment_link

REFERENCES = Path(__file__).resolve().parents[1] / "docs" / "experiments"
C = 299_792_458


def run_comparison(axis: str, start: float, end: float) -> dict:
    base = {
        "tx": {"x": -30, "y": -12, "z": 18}, "rx": {"x": 3, "y": 4, "z": 2},
        "frequency_hz": 3e9, "tx_power_dbm": 30, "tx_pattern": "iso",
    }
    scan = {"axis": axis, "start": start, "end": end, "points": 4}
    configuration = {"schema_version": 1, "kind": "experiment_config", "scene": "urban-intersection-v1",
                     "base": base, "scan": scan}
    started = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    started_timer = perf_counter()
    points = []
    for index in range(scan["points"]):
        value = start + (end - start) * index / (scan["points"] - 1)
        request = ({**base, "frequency_hz": value} if axis == "frequency_hz"
                   else {**base, "tx": {**base["tx"], "z": value}})
        result = ExperimentPoint.model_validate(experiment_link(RayTracingRequest.model_validate(request)))
        point = result.model_dump(mode="json", exclude_unset=True)
        tx = tuple(request["tx"].values())
        rx = tuple(request["rx"].values())
        distance = math.dist(tx, rx)
        direct, = [path for path in result.paths if path.kind == "Direct"]
        expected_gain = -20 * math.log10(4 * math.pi * distance * request["frequency_hz"] / C)
        assert abs(direct.delay_ns - 1e9 * distance / C) < 0.02
        assert abs(direct.gain_db - expected_gain) < 0.02
        for path in result.paths:
            assert path.vertices_m[0] == tx and path.vertices_m[-1] == rx
            length = math.fsum(math.dist(a, b) for a, b in zip(path.vertices_m, path.vertices_m[1:]))
            assert abs(path.delay_ns - 1e9 * length / C) < 0.02
        linear_gain = math.fsum(path.cir_real**2 + path.cir_imag**2 for path in result.paths)
        assert abs(result.incoherent_power_dbm - (request["tx_power_dbm"] + 10 * math.log10(linear_gain))) < 1e-9
        points.append({**point, "value": value})
    return {"schema_version": 1, "kind": "experiment_result", "mode": "ray_traced", "id": str(uuid4()),
            "started_at": started, "elapsed_ms": round((perf_counter() - started_timer) * 1e3),
            "configuration": configuration, "points": points}


def compare_reference(actual: dict, reference: dict) -> None:
    assert actual["configuration"] == reference["configuration"]
    for a, b in zip(actual["points"], reference["points"], strict=True):
        assert a["value"] == b["value"] and len(a["paths"]) == len(b["paths"])
        assert abs(a["incoherent_power_dbm"] - b["incoherent_power_dbm"]) < 0.02
        for path, expected in zip(a["paths"], b["paths"], strict=True):
            assert path["kind"] == expected["kind"]
            assert abs(path["delay_ns"] - expected["delay_ns"]) < 0.02
            assert abs(path["gain_db"] - expected["gain_db"]) < 0.02
            for vertex, expected_vertex in zip(path["vertices_m"], expected["vertices_m"], strict=True):
                assert math.dist(vertex, expected_vertex) < 0.005


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-reference", action="store_true")
    args = parser.parse_args()
    for name, axis, start, end in [("frequency", "frequency_hz", 3e9, 6e9), ("height", "tx_height_m", 12, 24)]:
        actual = run_comparison(axis, start, end)
        path = REFERENCES / f"{name}.json"
        if args.write_reference:
            REFERENCES.mkdir(exist_ok=True)
            path.write_text(json.dumps(actual, indent=2) + "\n", encoding="utf-8")
        else:
            compare_reference(actual, json.loads(path.read_text(encoding="utf-8")))
        print(f"{name}: " + ", ".join(f"{p['value']:g}: {p['incoherent_power_dbm']:.3f} dBm, "
                                      f"{p['paths'][0]['delay_ns']:.3f} ns" for p in actual["points"]))


if __name__ == "__main__":
    main()
