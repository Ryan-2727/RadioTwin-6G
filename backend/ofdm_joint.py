"""Monostatic CA-CFAR and a shared-frame BPSK OFDM link."""

import platform
from dataclasses import dataclass
from hashlib import sha256
from functools import lru_cache
from math import comb, erfc, expm1, log, prod, sqrt
from time import perf_counter

import numpy as np

from .isac import (
    BITS_PER_SYMBOL, CYCLIC_PREFIX_S, PROCESSING_DEFAULTS, SEED, SUBCARRIER_SPACING_HZ, CfarMode, Modulation, ReceiverMode, Window,
    bit_shape, complex_noise, demodulate, interpolate_peak, modulate, point_echo, processing_configuration,
    range_doppler_power, search_grid, waveform_metadata,
)

TRAINING_HALF_WIDTH = 3
TRAINING_OFFSETS = [(y, x) for y in range(-TRAINING_HALF_WIDTH, TRAINING_HALF_WIDTH + 1)
                    for x in range(-TRAINING_HALF_WIDTH, TRAINING_HALF_WIDTH + 1) if max(abs(y), abs(x)) > 1]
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
    window: Window = "rect"
    interpolate: bool = False
    cfar_mode: CfarMode = "ca"
    modulation: Modulation = "bpsk"
    receiver_mode: ReceiverMode = "zf"


def sensing_power(tx, targets, echo_snr_db, rng, *, window="rect", receiver_mode="zf"):
    echo = complex_noise(rng, tx.shape, echo_snr_db)
    for target in targets:
        echo += 10 ** (target.echo_db / 20) * point_echo(tx, target.range_m, target.velocity_m_s)
    return range_doppler_power(echo, tx, window=window, receiver_mode=receiver_mode)


def ca_cfar(power, pfa, excluded_row=None):
    """Estimate linear thresholds on the periodic, unpadded FFT grid."""
    count = len(TRAINING_OFFSETS)
    training_power = power
    if excluded_row is not None and np.any(power[excluded_row]):
        training_power = power.copy()
        training_power[excluded_row] = 0
    training = np.zeros_like(power)
    for offset in TRAINING_OFFSETS:
        training += np.roll(training_power, offset, axis=(0, 1))
    if excluded_row is None:
        scale = count * expm1(-log(pfa) / count)
        return training * (scale / count)
    # The excluded row contributes neither power nor cells.
    row_counts = np.full(power.shape[0], count)
    for row_offset, _ in TRAINING_OFFSETS:
        row_counts[(excluded_row + row_offset) % power.shape[0]] -= 1
    return training * np.expm1(-log(pfa) / row_counts[:, None])


@lru_cache(maxsize=32)
def cfar_scale(mode, pfa):
    half = len(TRAINING_OFFSETS) // 2
    rank = 3 * len(TRAINING_OFFSETS) // 4

    def false_alarm(alpha):
        if mode == "os":
            return prod(k / (k + alpha) for k in range(2 * half - rank + 1, 2 * half + 1))
        # Laplace transform of the smaller of two independent Gamma(half, 1) sums.
        so = 2 * sum(comb(half + j - 1, j) / (2 + alpha) ** (half + j) for j in range(half))
        return so if mode == "so" else 2 / (1 + alpha) ** half - so

    lo, hi = 0.0, 1.0
    while false_alarm(hi) > pfa:
        hi *= 2
    for _ in range(60):
        middle = (lo + hi) / 2
        if false_alarm(middle) > pfa:
            lo = middle
        else:
            hi = middle
    return (lo + hi) / 2


def cfar_threshold(power, pfa, mode, excluded_row=None):
    if mode == "ca":
        return ca_cfar(power, pfa, excluded_row)
    if excluded_row is not None:
        raise ValueError("Masked CFAR training is supported for CA only.")
    scale = cfar_scale(mode, pfa)
    if mode == "os":
        index = 3 * len(TRAINING_OFFSETS) // 4 - 1
        rows, columns = power.shape
        padded = np.pad(power, TRAINING_HALF_WIDTH, mode="wrap")
        # Partition each cell's contiguous training vector in place.
        training = np.empty((*power.shape, len(TRAINING_OFFSETS)), dtype=power.dtype)
        for slot, (dy, dx) in enumerate(TRAINING_OFFSETS):
            row, column = TRAINING_HALF_WIDTH - dy, TRAINING_HALF_WIDTH - dx
            training[..., slot] = padded[row:row + rows, column:column + columns]
        training.partition(index, axis=-1)
        return scale * training[..., index]
    first, second = np.zeros_like(power), np.zeros_like(power)
    for offset in TRAINING_OFFSETS:
        group = first if offset < (0, 0) else second
        group += np.roll(power, offset, axis=(0, 1))
    compare = np.maximum if mode == "go" else np.minimum
    return scale * compare(first, second)


def peak_mask(power, threshold):
    peaks = power > threshold
    for offset in NEIGHBORS:
        peaks &= power > np.roll(power, offset, axis=(0, 1))
    return peaks


def communication_link(tx, eb_n0_db, rng, *, modulation="bpsk", bits=None, cir=None):
    """Send the shared data grid through unitary OFDM and a flat AWGN link."""
    n = tx.shape[1]
    prefix_samples = n // 4
    response = None if cir is None else frequency_response(cir, n)
    waveform = np.fft.ifft(tx if response is None else tx * response, axis=1, norm="ortho")
    frame = np.concatenate((waveform[:, -prefix_samples:], waveform), axis=1)
    theory = 0.0
    gain = 1 if response is None else float(np.mean(abs(response) ** 2))
    noise_ratio = None if eb_n0_db is None else eb_n0_db + 10 * log(BITS_PER_SYMBOL[modulation], 10)
    if noise_ratio is not None:
        noise = complex_noise(rng, frame.shape, noise_ratio)
        frame += noise if response is None else sqrt(gain) * noise
        gamma = 10 ** (eb_n0_db / 10)
        theory = 0.5 * erfc(sqrt(gamma))
        if modulation == "16qam":
            argument = sqrt(0.4 * gamma)
            theory = (3 * erfc(argument) + 2 * erfc(3 * argument) - erfc(5 * argument)) / 8
    received = np.fft.fft(frame[:, prefix_samples:], axis=1, norm="ortho")
    if response is not None:
        # A separate full-band unit pilot is the LS observation for a static channel.
        pilot = response.copy()
        if noise_ratio is not None:
            pilot += sqrt(gain) * complex_noise(rng, pilot.shape, noise_ratio)
        received = np.divide(received, pilot, out=np.zeros_like(received), where=abs(pilot) > np.finfo(float).tiny)
    truth = tx < 0 if bits is None else bits
    errors = int(np.count_nonzero(demodulate(received, modulation) != truth))
    result = {
        "eb_n0_db": eb_n0_db, "bit_count": truth.size, "bit_errors": errors,
        "ber": errors / truth.size, "theoretical_ber": theory if response is None else None,
        "cp_samples": prefix_samples,
    }
    if response is not None:
        result["channel"] = {
            "estimator": "ls_full_band_unit_pilot", "eb_n0_reference": "mean_received_subcarrier_energy",
            "timing_reference_ns": min(path["delay_ns"] for path in cir),
            "mean_subcarrier_power_gain": gain,
            "ls_mse": float(np.mean(abs(pilot - response) ** 2)),
        }
    return result


def frequency_response(cir, subcarriers, *, synchronize=True):
    """Build baseband H[k] from absolute delays and carrier-referenced coefficients."""
    if not cir:
        raise ValueError("RT coupling requires at least one modeled propagation path.")
    delays = np.array([path["delay_ns"] for path in cir], dtype=float) * 1e-9
    if synchronize:
        delays -= delays.min()
        if delays.max() - CYCLIC_PREFIX_S > 1e-15:
            raise ValueError("RT excess delay exceeds the cyclic prefix.")
    coefficients = np.array([complex(path["cir_real"], path["cir_imag"]) for path in cir])
    frequencies = np.arange(subcarriers) * SUBCARRIER_SPACING_HZ
    return np.exp(-2j * np.pi * frequencies[:, None] * delays) @ coefficients


def analyze_spectrum(power, pfa, excluded_row=None, reference=None, *, cfar_mode="ca", interpolate=False):
    threshold = cfar_threshold(power, pfa, cfar_mode, excluded_row)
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
            "above_threshold_db": float(10 * np.log10(search_power[row, column] / search_threshold[row, column]))
            if search_threshold[row, column] > 0 else None,
        }
        for row, column in np.argwhere(candidates)
    ]
    detections.sort(key=lambda peak: peak["relative_power_db"], reverse=True)
    if interpolate:
        for peak in detections:
            peak["interpolated"] = interpolate_peak(
                search_power, peak["velocity_index"], peak["range_index"], ranges, velocities)
    result = {
        "range_m": ranges.tolist(), "velocity_m_s": velocities.tolist(),
        "relative_power_db": normalized_db.tolist(),
        "cfar": {"training_cells": len(TRAINING_OFFSETS), "guard_half_width_bins": 1,
                 "threshold_crossings": int(np.count_nonzero(search_power > search_threshold))},
        "detections": detections,
    }
    if cfar_mode != "ca":
        result["cfar"]["mode"] = cfar_mode
    return result


def run_joint(config: JointConfig, *, rt_channel=None) -> dict:
    started = perf_counter()
    frame_seed, echo_seed, link_seed = np.random.SeedSequence(config.seed).spawn(3)
    bits = np.random.default_rng(frame_seed).integers(
        0, 2, bit_shape((config.symbols, config.subcarriers), config.modulation), dtype=np.int8)
    tx = modulate(bits, config.modulation)
    power = sensing_power(tx, config.targets, config.echo_snr_db, np.random.default_rng(echo_seed),
                          window=config.window, receiver_mode=config.receiver_mode)
    sensing = analyze_spectrum(power, config.pfa, cfar_mode=config.cfar_mode, interpolate=config.interpolate)
    communication = communication_link(tx, config.eb_n0_db, np.random.default_rng(link_seed),
                                       modulation=config.modulation, bits=bits,
                                       cir=None if rt_channel is None else rt_channel["paths"])
    settings = processing_configuration(config)
    model = "ofdm-joint-processing-v7" if PROCESSING_DEFAULTS.keys() & settings.keys() else "ofdm-joint-ca-cfar-bpsk-v1"
    return {
        "mode": "analytic" if rt_channel is None else "ray_traced",
        "model": "ofdm-joint-rt-coupled-v7" if rt_channel is not None else model,
        "configuration": settings,
        "metadata": {"python": platform.python_version(), "numpy": np.__version__, "seed": config.seed,
                     "frame_bits_sha256": sha256(bits.tobytes()).hexdigest(), "elapsed_ms": (perf_counter() - started) * 1e3},
        "waveform": waveform_metadata(*tx.shape),
        **sensing,
        "communication": communication,
        **({"rt_channel": rt_channel} if rt_channel is not None else {}),
    }
