"""Frequency-domain OFDM sensing baseline, independent of the API and Sionna RT."""

import platform
from dataclasses import asdict, dataclass
from math import ceil, isfinite
from time import perf_counter
from typing import Literal

import numpy as np

from .propagation import C_M_S

CARRIER_HZ = 24e9
SUBCARRIER_SPACING_HZ = 120e3
CYCLIC_PREFIX_S = 0.25 / SUBCARRIER_SPACING_HZ
SYMBOL_PERIOD_S = 1 / SUBCARRIER_SPACING_HZ + CYCLIC_PREFIX_S
MAX_RANGE_M = 250
MAX_SPEED_M_S = 30
SEED = 20261203
Window = Literal["rect", "hann", "hamming"]
CfarMode = Literal["ca", "os", "go", "so"]
Modulation = Literal["bpsk", "qpsk", "16qam"]
ReceiverMode = Literal["zf", "mf"]
PROCESSING_DEFAULTS = {"window": "rect", "interpolate": False, "cfar_mode": "ca",
                       "modulation": "bpsk", "receiver_mode": "zf", "cfar_enabled": False}


@dataclass(frozen=True)
class OfdmConfig:
    range_m: float = 80
    velocity_m_s: float = -12
    subcarriers: int = 128
    symbols: int = 256
    snr_db: float | None = None
    window: Window = "rect"
    interpolate: bool = False
    cfar_mode: CfarMode = "ca"
    modulation: Modulation = "bpsk"
    receiver_mode: ReceiverMode = "zf"
    cfar_enabled: bool = False


def processing_configuration(config):
    values = asdict(config)
    return {key: value for key, value in values.items()
            if key not in PROCESSING_DEFAULTS or value != PROCESSING_DEFAULTS[key]}


BITS_PER_SYMBOL = {"bpsk": 1, "qpsk": 2, "16qam": 4}


def modulate(bits, modulation: Modulation):
    if modulation == "bpsk":
        return 1 - 2 * bits
    i, q = 1 - 2 * bits[..., 0], 1 - 2 * bits[..., 1]
    if modulation == "qpsk":
        return (i + 1j * q) / np.sqrt(2)
    return (i * (3 - 2 * bits[..., 2]) + 1j * q * (3 - 2 * bits[..., 3])) / np.sqrt(10)


def demodulate(received, modulation: Modulation):
    if modulation == "bpsk":
        return received.real < 0
    bits = [received.real < 0, received.imag < 0]
    if modulation == "16qam":
        bits.extend((abs(received.real) < 2 / np.sqrt(10), abs(received.imag) < 2 / np.sqrt(10)))
    return np.stack(bits, axis=-1)


def bit_shape(shape, modulation: Modulation):
    return shape if modulation == "bpsk" else (*shape, BITS_PER_SYMBOL[modulation])


def point_echo(tx, range_m, velocity_m_s):
    """Apply one unit-amplitude return to the known OFDM symbols."""
    m, n = tx.shape
    delay = 2 * range_m / C_M_S
    doppler = 2 * velocity_m_s / (C_M_S / CARRIER_HZ)
    range_phase = np.exp(-2j * np.pi * np.arange(n) * SUBCARRIER_SPACING_HZ * delay)
    doppler_phase = np.exp(2j * np.pi * np.arange(m) * SYMBOL_PERIOD_S * doppler)
    return tx * doppler_phase[:, None] * range_phase[None, :]


def complex_noise(rng, shape, ratio_db):
    sigma = (10 ** (-ratio_db / 10) / 2) ** 0.5
    return sigma * (rng.standard_normal(shape) + 1j * rng.standard_normal(shape))


def range_doppler_power(echo, tx, *, window: Window = "rect", receiver_mode: ReceiverMode = "zf",
                        subtract_dc: bool = False):
    channel = echo / tx if receiver_mode == "zf" else echo * np.conj(tx)
    if subtract_dc:
        channel = channel - channel.mean(axis=0, keepdims=True)
    if window != "rect":
        taper = np.hanning if window == "hann" else np.hamming
        slow, fast = (taper(length + 1)[:-1] for length in channel.shape)
        channel = channel * (slow / slow.mean())[:, None] * (fast / fast.mean())[None, :]
    delay_profile = np.fft.ifft(channel, axis=1)
    spectrum = np.fft.fftshift(np.fft.fft(delay_profile, axis=0) / tx.shape[0], axes=0)
    return np.abs(spectrum) ** 2


def interpolate_peak(power, row, column, ranges, velocities):
    def offset(samples, center):
        if center == 0 or center == len(samples) - 1:
            return 0.0
        left, peak, right = np.log(np.maximum(samples[center - 1:center + 2], np.finfo(float).tiny))
        curvature = left - 2 * peak + right
        if curvature >= 0 or peak < max(left, right):
            return 0.0
        return float(np.clip(0.5 * (left - right) / curvature, -0.5, 0.5))

    return {
        "range_m": float(ranges[column] + offset(power[row, :], column) * (ranges[1] - ranges[0])),
        "velocity_m_s": float(velocities[row] + offset(power[:, column], row) * (velocities[1] - velocities[0])),
    }


def search_grid(m, n):
    range_bin = C_M_S / (2 * n * SUBCARRIER_SPACING_HZ)
    velocity_bin = (C_M_S / CARRIER_HZ) / (2 * m * SYMBOL_PERIOD_S)
    last_range = ceil(MAX_RANGE_M / range_bin)
    last_speed = ceil(MAX_SPEED_M_S / velocity_bin)
    return np.arange(last_range + 1) * range_bin, np.arange(-last_speed, last_speed + 1) * velocity_bin, (
        slice(m // 2 - last_speed, m // 2 + last_speed + 1), slice(0, last_range + 1))


def waveform_metadata(m, n):
    return {
        "carrier_hz": CARRIER_HZ,
        "subcarrier_spacing_hz": SUBCARRIER_SPACING_HZ,
        "occupied_bandwidth_hz": n * SUBCARRIER_SPACING_HZ,
        "cyclic_prefix_s": CYCLIC_PREFIX_S,
        "symbol_period_s": SYMBOL_PERIOD_S,
        "observation_s": m * SYMBOL_PERIOD_S,
    }


def run_ofdm(config: OfdmConfig) -> dict:
    """Estimate a single point target using physical range and signed radial velocity."""
    started = perf_counter()
    if not isfinite(config.range_m) or not 1 <= config.range_m <= MAX_RANGE_M:
        raise ValueError(f"Target range must be between 1 and {MAX_RANGE_M} m.")
    if not isfinite(config.velocity_m_s) or abs(config.velocity_m_s) > MAX_SPEED_M_S:
        raise ValueError(f"Radial velocity must be between −{MAX_SPEED_M_S} and {MAX_SPEED_M_S} m/s.")
    if config.subcarriers not in (64, 128, 256) or config.symbols not in (64, 128, 256):
        raise ValueError("Subcarriers and symbols must each be 64, 128, or 256.")
    if config.snr_db is not None and (not isfinite(config.snr_db) or not -20 <= config.snr_db <= 40):
        raise ValueError("Echo SNR must be between −20 and 40 dB, or omitted for a noiseless echo.")

    n, m = config.subcarriers, config.symbols
    rng = np.random.default_rng(SEED)
    tx = modulate(rng.integers(0, 2, size=bit_shape((m, n), config.modulation)), config.modulation)
    # Rows are OFDM symbols in slow time. Columns are consecutive occupied subcarriers.
    echo = point_echo(tx, config.range_m, config.velocity_m_s)
    if config.snr_db is not None:
        echo += complex_noise(rng, tx.shape, config.snr_db)
    ranges, velocities, region = search_grid(m, n)
    full_power = range_doppler_power(echo, tx, window=config.window, receiver_mode=config.receiver_mode)
    power = full_power[region]
    row, column = np.unravel_index(power.argmax(), power.shape)
    peak_range, peak_velocity = float(ranges[column]), float(velocities[row])
    relative_db = 10 * np.log10(np.maximum(power / power[row, column], 1e-12))

    result = {
        "mode": "analytic",
        "model": "ofdm-monostatic-point-target-v1",
        "configuration": processing_configuration(config),
        "metadata": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "seed": SEED,
            "elapsed_ms": (perf_counter() - started) * 1e3,
        },
        "waveform": waveform_metadata(m, n),
        "range_bin_m": float(ranges[1]),
        "velocity_bin_m_s": float(velocities[len(velocities) // 2 + 1]),
        "range_m": ranges.tolist(),
        "velocity_m_s": velocities.tolist(),
        "relative_power_db": relative_db.tolist(),
        "peak": {
            "range_index": int(column),
            "velocity_index": int(row),
            "range_m": peak_range,
            "velocity_m_s": peak_velocity,
            "range_error_m": peak_range - config.range_m,
            "velocity_error_m_s": peak_velocity - config.velocity_m_s,
        },
    }
    if config.interpolate:
        result["peak"]["interpolated"] = interpolate_peak(power, row, column, ranges, velocities)
    if config.cfar_enabled or config.cfar_mode != "ca":
        from .ofdm_joint import analyze_spectrum

        detected = analyze_spectrum(full_power, 0.001, cfar_mode=config.cfar_mode, interpolate=config.interpolate)
        detected["cfar"]["nominal_pfa"] = 0.001
        result.update(cfar=detected["cfar"], detections=detected["detections"])
    return result
