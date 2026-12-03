"""Record the research V1.1 CUDA timing and radio-map sampling baseline."""

import argparse
import csv
import json
import platform
import re
import shutil
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
TX, RX = (-30, -12, 18), (3, 4, 2)
FREQUENCY_HZ, POWER_DBM = 3e9, 30
WARM_RUNS = 5
GPU_SAMPLE_MS = 100
P95_LIMIT_DB, VALID_CHANGE_LIMIT_PP = 1.0, 2.0


def measure_solver():
    started = perf_counter()
    import drjit as dr
    import numpy as np

    from .ray_tracing import MAP_SAMPLES, TRACE_OPTIONS, configure, trace_coverage, trace_urban, urban_scene

    link = trace_urban(TX, RX, FREQUENCY_HZ, POWER_DBM, "iso")
    dr.sync_thread()
    cold_s = perf_counter() - started
    if not link["variant"].startswith("cuda_"):
        raise RuntimeError(f'CUDA timing requires a CUDA variant, found {link["variant"]}')

    warm_s = []
    for _ in range(WARM_RUNS):
        started = perf_counter()
        trace_urban(TX, RX, FREQUENCY_HZ, POWER_DBM, "iso")
        dr.sync_thread()
        warm_s.append(perf_counter() - started)

    allocator = re.search(r"^\s*- CUDA\s+: (.+)$", dr.whos(as_string=True), flags=re.MULTILINE)
    if allocator is None:
        raise RuntimeError("Dr.Jit did not report CUDA allocator statistics")

    scene = urban_scene()
    configure(scene, TX, RX, FREQUENCY_HZ, POWER_DBM)
    doubled = trace_coverage(scene, TX, RX, samples_per_tx=2 * MAP_SAMPLES)
    baseline_map = np.asarray(link["coverage"]["received_power_dbm"], dtype=float)
    doubled_map = np.asarray(doubled["received_power_dbm"], dtype=float)
    baseline_valid, doubled_valid = np.isfinite(baseline_map), np.isfinite(doubled_map)
    common = baseline_valid & doubled_valid
    differences = np.abs(baseline_map[common] - doubled_map[common])
    if not differences.size:
        raise RuntimeError("No common valid coverage cells")
    p50, p95, p99 = np.quantile(differences, [0.50, 0.95, 0.99]).tolist()
    baseline_fraction = float(baseline_valid.mean())
    doubled_fraction = float(doubled_valid.mean())
    change_pp = 100 * (doubled_fraction - baseline_fraction)
    return {
        "mode": "ray_traced", "platform": platform.platform(), "python": platform.python_version(),
        "configuration": {"tx_m": TX, "rx_m": RX, "frequency_hz": FREQUENCY_HZ,
                          "power_dbm": POWER_DBM, "tx_pattern": "iso", "trace": TRACE_OPTIONS},
        "link": link, "doubled_coverage": doubled,
        "timing": {"coverage_samples_per_tx": MAP_SAMPLES, "cold_with_import_s": cold_s,
                   "warm_s": warm_s, "warm_median_s": median(warm_s),
                   "drjit_cuda_allocator_after_timing": allocator.group(1)},
        "sampling": {"samples_per_tx": [MAP_SAMPLES, 2 * MAP_SAMPLES], "total_cells": baseline_map.size,
                     "common_valid_cells": int(common.sum()), "baseline_valid_fraction": baseline_fraction,
                     "doubled_valid_fraction": doubled_fraction, "valid_fraction_change_pp": change_pp,
                     "newly_valid_cells": int((doubled_valid & ~baseline_valid).sum()),
                     "newly_missing_cells": int((baseline_valid & ~doubled_valid).sum()),
                     "p50_absolute_db": p50, "p95_absolute_db": p95, "p99_absolute_db": p99,
                     "max_absolute_db": float(differences.max()),
                     "baseline_missing_fraction": 1 - baseline_fraction,
                     "passed": p95 <= P95_LIMIT_DB and abs(change_pp) <= VALID_CHANGE_LIMIT_PP},
        "limits": {"p95_absolute_db": P95_LIMIT_DB, "absolute_valid_fraction_change_pp": VALID_CHANGE_LIMIT_PP},
    }


def run_benchmark():
    smi = shutil.which("nvidia-smi")
    if smi is None:
        raise RuntimeError("nvidia-smi is required to record device memory use")
    with tempfile.TemporaryFile() as samples:
        monitor = subprocess.Popen([
            smi, "--query-gpu=index,name,driver_version,memory.used", "--format=csv,noheader,nounits",
            "-lms", str(GPU_SAMPLE_MS),
        ], stdout=samples, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            evidence = measure_solver()
        finally:
            monitor.terminate()
            monitor.wait()
        samples.seek(0)
        rows = list(csv.reader(samples.read().decode("utf-8").splitlines(), skipinitialspace=True))
    devices = {}
    for index, name, driver, used_mib in (row for row in rows if len(row) == 4 and row[3].strip().isdigit()):
        device = devices.setdefault(index, {"name": name, "driver": driver, "used_mib": []})
        device["used_mib"].append(int(used_mib))
    if not devices:
        raise RuntimeError("No device-wide GPU memory samples were captured")
    for device in devices.values():
        device["sampled_peak_mib"] = max(device["used_mib"])
    evidence["device_memory"] = {"interval_ms": GPU_SAMPLE_MS, "devices": devices}

    from .verify_rt import verify

    reference = verify()
    evidence["reference_cases"] = {
        key: reference[key] for key in ("empty_link", "reflecting_wall", "occluding_wall")
    }
    evidence["versions"] = reference["versions"]
    evidence["tolerances"] = reference["tolerances"]
    evidence["input_sha256"] = {
        name: sha256((ROOT / inputs).read_bytes()).hexdigest()
        for name, inputs in (
            ("frontend/src/urbanGeometry.json", "shared/scenes/urbanGeometry.json"),
            ("backend/requirements-rt.txt", "backend/requirements-rt.txt"),
            ("backend/requirements.txt", "backend/requirements.txt"),
        )
    }
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evidence = run_benchmark()
    args.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: evidence[key] for key in ("sampling", "timing")}, indent=2))
    if not evidence["sampling"]["passed"]:
        raise SystemExit("Coverage sampling exceeded the locked limits")
