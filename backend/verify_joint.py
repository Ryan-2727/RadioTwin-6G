"""Reproduce CA-CFAR and BPSK link validation using deterministic trials."""

import argparse
import json
import platform
from pathlib import Path
from statistics import NormalDist

import numpy as np

from .isac import search_grid, waveform_metadata
from .ofdm_joint import PointTarget, ca_cfar, communication_link, peak_mask, sensing_power


def verify_joint():
    shape = (128, 128)
    seed = 40317
    rng = np.random.default_rng(seed)
    tx = 1 - 2 * rng.integers(0, 2, size=shape)
    ranges, velocities, region = search_grid(*shape)
    bins = ((4, 8), (11, 16))
    targets = tuple(PointTarget(float(ranges[x]), float(velocities[y]), level)
                    for (y, x), level in zip(bins, (0, -16)))

    noise_frames = 400
    probabilities = (0.01, 0.001)
    false_alarms = np.zeros(len(probabilities), dtype=int)
    for _ in range(noise_frames):
        power = sensing_power(tx, (), -12, rng)
        for index, pfa in enumerate(probabilities):
            false_alarms[index] += np.count_nonzero(power[region] > ca_cfar(power, pfa)[region])
    cells = noise_frames * len(ranges) * len(velocities)
    false_alarm_cases = []
    for pfa, alarms in zip(probabilities, false_alarms):
        measured = int(alarms) / cells
        if abs(measured - pfa) > 0.25 * pfa:
            raise AssertionError("Noise-only CFAR rate exceeded the 25% relative tolerance")
        false_alarm_cases.append({"nominal_pfa": pfa, "false_alarms": int(alarms), "cells": cells, "rate": measured})

    detection_trials = 128
    detection_cases = []
    for snr_db in (-20, -16, -12, -8):
        hits = np.zeros(len(targets), dtype=int)
        for _ in range(detection_trials):
            power = sensing_power(tx, targets, snr_db, rng)
            peaks = peak_mask(power, ca_cfar(power, 0.001))[region]
            hits += [bool(peaks[index]) for index in bins]
        detection_cases.append({"echo_snr_db": snr_db, "hits": hits.tolist(),
                                "rate": (hits / detection_trials).tolist()})
    if detection_cases[-1]["rate"][1] < 0.95 or detection_cases[0]["rate"][1] >= 0.8:
        raise AssertionError("The weak-target low/high SNR contrast did not meet the experiment baseline")

    ber_cases = []
    link_trials = 32
    for eb_n0 in (None, 0, 2, 4, 6):
        errors = 0
        for _ in range(link_trials):
            frame = 1 - 2 * rng.integers(0, 2, size=shape)
            link = communication_link(frame, eb_n0, rng)
            errors += link["bit_errors"]
        count = link["bit_count"] * link_trials
        model_ber = link["theoretical_ber"]
        # Wilson interval remains defined when a finite run happens to have no errors.
        z = NormalDist().inv_cdf(0.9995)
        observed = errors / count
        scale = 1 + z * z / count
        center = (observed + z * z / (2 * count)) / scale
        radius = z * np.sqrt(observed * (1 - observed) / count + z * z / (4 * count * count)) / scale
        interval = [max(0.0, float(center - radius)), float(center + radius)]
        if eb_n0 is None and errors != 0 or eb_n0 is not None and not interval[0] <= model_ber <= interval[1]:
            raise AssertionError("Observed BPSK BER disagrees with the AWGN baseline")
        ber_cases.append({"eb_n0_db": eb_n0, "bits": count, "errors": errors, "ber": observed,
                          "theoretical_ber": model_ber, "wilson_99_9": interval})

    return {
        "source": "analytic simulation", "seed": seed, "python": platform.python_version(),
        "numpy": np.__version__, "platform": platform.platform(),
        "symbols": shape[0], "subcarriers": shape[1], "waveform": waveform_metadata(*shape),
        "noise_only": {"frames": noise_frames, "echo_snr_db": -12, "cases": false_alarm_cases},
        "detection": {"targets": [target.__dict__ for target in targets], "pfa": 0.001,
                      "frames_per_case": detection_trials, "cases": detection_cases},
        "communication": {"frames_per_case": link_trials, "cases": ber_cases},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    evidence = verify_joint()
    for section in ("noise_only", "detection", "communication"):
        print(section, json.dumps(evidence[section]["cases"], allow_nan=False))
    if options.output:
        options.output.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
