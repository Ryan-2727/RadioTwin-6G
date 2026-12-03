"""Monostatic CA-CFAR and a shared-frame BPSK OFDM link."""

import platform
from dataclasses import asdict, dataclass
from hashlib import sha256
from math import erfc, expm1, log, sqrt
from time import perf_counter

import numpy as np

from .isac import SEED, complex_noise, point_echo, range_doppler_power, search_grid, waveform_metadata

TRAINING_OFFSETS = [(y, x) for y in range(-3, 4) for x in range(-3, 4) if max(abs(y), abs(x)) > 1]
NEIGHBORS = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if (y, x) != (0, 0)]


@dataclass(frozen=True)
class PointTarget:
    range_m: float
    velocity_m_s: float
    echo_db: float = 0


@dataclass(frozen=True)
class JointConfig:
    targets: tuple[PointTarget, ...]
    echo_snr_db: float = -12
    eb_n0_db: float | None = 4
    pfa: float = 0.001
    subcarriers: int = 128
    symbols: int = 256
    seed: int = SEED


def sensing_power(tx, targets, echo_snr_db, rng):
    echo = complex_noise(rng, tx.shape, echo_snr_db)
    for target in targets:
        echo += 10 ** (target.echo_db / 20) * point_echo(tx, target.range_m, target.velocity_m_s)
    return range_doppler_power(echo, tx)


def ca_cfar(power, pfa, excluded_row=None):
    """Estimate linear thresholds on the periodic, unpadded FFT grid."""
    count = len(TRAINING_OFFSETS)
    training = np.zeros_like(power)
    for offset in TRAINING_OFFSETS:
        training += np.roll(power, offset, axis=(0, 1))
    if excluded_row is None:
        scale = count * expm1(-log(pfa) / count)
        return training * (scale / count)
    # The caller zeroes the excluded row, so it contributes neither power nor cells.
    row_counts = np.full(power.shape[0], count)
    for row_offset, _ in TRAINING_OFFSETS:
        row_counts[(excluded_row + row_offset) % power.shape[0]] -= 1
    return training * np.expm1(-log(pfa) / row_counts[:, None])


def peak_mask(power, threshold):
    peaks = power > threshold
    for offset in NEIGHBORS:
        peaks &= power > np.roll(power, offset, axis=(0, 1))
    return peaks


def communication_link(tx, eb_n0_db, rng):
    """Send the shared data grid through unitary OFDM and a flat AWGN link."""
    n = tx.shape[1]
    prefix_samples = n // 4
    waveform = np.fft.ifft(tx, axis=1, norm="ortho")
    frame = np.concatenate((waveform[:, -prefix_samples:], waveform), axis=1)
    theory = 0.0
    if eb_n0_db is not None:
        frame += complex_noise(rng, frame.shape, eb_n0_db)
        theory = 0.5 * erfc(sqrt(10 ** (eb_n0_db / 10)))
    received = np.fft.fft(frame[:, prefix_samples:], axis=1, norm="ortho")
    errors = int(np.count_nonzero((received.real < 0) != (tx < 0)))
    return {
        "eb_n0_db": eb_n0_db, "bit_count": tx.size, "bit_errors": errors,
        "ber": errors / tx.size, "theoretical_ber": theory,
        "cp_samples": prefix_samples,
    }


def analyze_spectrum(power, pfa, excluded_row=None, reference=None):
    threshold = ca_cfar(power, pfa, excluded_row)
    ranges, velocities, region = search_grid(*power.shape)
    candidates = peak_mask(power, threshold)[region]
    search_power, search_threshold = power[region], threshold[region]
    if reference is None:
        reference = search_power.max()
    normalized_db = 10 * np.log10(np.maximum(search_power / reference, 1e-12))
    detections = [
        {
            "range_index": int(column), "velocity_index": int(row),
            "range_m": float(ranges[column]), "velocity_m_s": float(velocities[row]),
            "relative_power_db": float(normalized_db[row, column]),
            "above_threshold_db": float(10 * np.log10(search_power[row, column] / search_threshold[row, column])),
        }
        for row, column in np.argwhere(candidates)
    ]
    detections.sort(key=lambda peak: peak["relative_power_db"], reverse=True)
    return {
        "range_m": ranges.tolist(), "velocity_m_s": velocities.tolist(),
        "relative_power_db": normalized_db.tolist(),
        "cfar": {"training_cells": len(TRAINING_OFFSETS), "guard_half_width_bins": 1,
                 "threshold_crossings": int(np.count_nonzero(search_power > search_threshold))},
        "detections": detections,
    }


def run_joint(config: JointConfig) -> dict:
    started = perf_counter()
    frame_seed, echo_seed, link_seed = np.random.SeedSequence(config.seed).spawn(3)
    bits = np.random.default_rng(frame_seed).integers(0, 2, (config.symbols, config.subcarriers), dtype=np.int8)
    tx = 1 - 2 * bits
    power = sensing_power(tx, config.targets, config.echo_snr_db, np.random.default_rng(echo_seed))
    sensing = analyze_spectrum(power, config.pfa)
    communication = communication_link(tx, config.eb_n0_db, np.random.default_rng(link_seed))
    return {
        "mode": "analytic", "model": "ofdm-joint-ca-cfar-bpsk-v1",
        "configuration": asdict(config),
        "metadata": {"python": platform.python_version(), "numpy": np.__version__, "seed": config.seed,
                     "frame_bits_sha256": sha256(bits.tobytes()).hexdigest(), "elapsed_ms": (perf_counter() - started) * 1e3},
        "waveform": waveform_metadata(*tx.shape),
        **sensing,
        "communication": communication,
    }
