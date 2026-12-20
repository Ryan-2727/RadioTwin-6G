"""Time-domain OFDM ISAC echo operators with intra-symbol ICI, range walk, and two-path blockage.

Adapted from the independently verified 6G-ISAC-Lab Phase 5 models
(commit 02272eb: ofdm_isac_high_mobility.py, ofdm_isac_range_walk.py,
ofdm_isac_two_path.py, and ofdm_isac_los_nlos.py) to RadioTwin-6G's
(symbols, subcarriers) grid and 24 GHz / 120 kHz waveform convention.
"""

from math import isfinite

import numpy as np

from .isac import CARRIER_HZ, CYCLIC_PREFIX_S, SUBCARRIER_SPACING_HZ, SYMBOL_PERIOD_S
from .propagation import C_M_S


def diagonal_ici_coefficient(epsilon: float, n_subcarriers: int) -> complex:
    """Return the exact diagonal subcarrier attenuation c0(eps) under constant Doppler.

    c0(eps) = (1/N) * sum_{q=0}^{N-1} exp(j*2*pi*eps*q/N)
            = exp(j*pi*eps*(N-1)/N) * sinc(eps) / sinc(eps/N)
    where np.sinc(x) = sin(pi*x)/(pi*x).
    """
    if n_subcarriers < 1:
        raise ValueError("n_subcarriers must be positive.")
    return complex(
        np.exp(1j * np.pi * epsilon * (n_subcarriers - 1) / n_subcarriers)
        * np.sinc(epsilon)
        / np.sinc(epsilon / n_subcarriers)
    )


def analytic_ici_fraction(
    velocity_m_s: float,
    n_subcarriers: int,
    *,
    carrier_hz: float = CARRIER_HZ,
    subcarrier_spacing_hz: float = SUBCARRIER_SPACING_HZ,
    path_factor: int = 2,
) -> float:
    """Return theoretical intra-symbol ICI power fraction 1 - |c0(eps)|^2.

    path_factor=2 for monostatic sensing (f_D = 2*v/lambda); path_factor=1 for communication.
    """
    if path_factor not in (1, 2):
        raise ValueError("path_factor must be 1 or 2.")
    wavelength_m = C_M_S / carrier_hz
    epsilon = path_factor * velocity_m_s / (wavelength_m * subcarrier_spacing_hz)
    c0 = diagonal_ici_coefficient(epsilon, n_subcarriers)
    return float(max(0.0, 1.0 - abs(c0) ** 2))


def _retarded_useful_samples(
    tx: np.ndarray,
    delay_s: float,
    delay_rate: float,
    *,
    subcarrier_spacing_hz: float,
    symbol_period_s: float,
    cyclic_prefix_s: float,
) -> np.ndarray:
    """Evaluate CP-extended OFDM symbols at retarded sample times in (symbols, samples) layout."""
    m, n = tx.shape
    sample_rate_hz = n * subcarrier_spacing_hz
    cp_samples = cyclic_prefix_s * sample_rate_hz
    samples = np.arange(n, dtype=np.float64)
    symbol_starts = np.arange(m, dtype=np.float64) * symbol_period_s
    # For each symbol m, retarded time at local sample q is q*(1 - delay_rate)/fs - delay_s - delay_rate*t_m.
    fractional_start = (-delay_s - delay_rate * symbol_starts) * sample_rate_hz
    shifted_samples = samples[None, :] * (1.0 - delay_rate) + fractional_start[:, None]
    if shifted_samples.min() < -cp_samples - 1e-9 or shifted_samples.max() >= n + 1e-9:
        raise ValueError(
            "Target delay and frame-internal range walk exceed the cyclic prefix protection interval."
        )
    tones = np.arange(n, dtype=np.float64)
    # Factor exp(j*2*pi*k*(q*(1-delay_rate) + fractional_start[m])/N):
    # symbol_phase[m, k] * tx[m, k] projected onto basis[k, q].
    symbol_phase = np.exp(2j * np.pi * np.outer(fractional_start, tones) / n)
    basis = np.exp(2j * np.pi * np.outer(tones, samples * (1.0 - delay_rate)) / n)
    return ((tx * symbol_phase) @ basis) / np.sqrt(n)


def point_echo_time_domain(
    tx: np.ndarray,
    range_m: float,
    velocity_m_s: float,
    *,
    range_walk: bool = True,
    carrier_hz: float = CARRIER_HZ,
    subcarrier_spacing_hz: float = SUBCARRIER_SPACING_HZ,
    symbol_period_s: float = SYMBOL_PERIOD_S,
    cyclic_prefix_s: float = CYCLIC_PREFIX_S,
) -> np.ndarray:
    """Apply a unit-amplitude monostatic point-target echo with exact time-domain ICI.

    When range_walk=False, evaluates fixed round-trip delay tau_0 = 2*R/c with sample-wise
    carrier Doppler exp(j*2*pi*f_D*(q/fs + m*T_sym)).
    When range_walk=True, also evaluates sample-varying retarded delay
    tau(t) = tau_0 - (2*v/c)*t (approaching v > 0 decreases range over the frame).
    """
    if tx.ndim != 2:
        raise ValueError("tx must be a 2D (symbols, subcarriers) array.")
    if not isfinite(range_m) or range_m < 0:
        raise ValueError("range_m must be finite and non-negative.")
    if not isfinite(velocity_m_s):
        raise ValueError("velocity_m_s must be finite.")

    m, n = tx.shape
    sample_rate_hz = n * subcarrier_spacing_hz
    delay_s = 2.0 * range_m / C_M_S
    delay_rate = (-2.0 * velocity_m_s / C_M_S) if range_walk else 0.0
    useful = _retarded_useful_samples(
        tx,
        delay_s,
        delay_rate,
        subcarrier_spacing_hz=subcarrier_spacing_hz,
        symbol_period_s=symbol_period_s,
        cyclic_prefix_s=cyclic_prefix_s,
    )
    sample_time = np.arange(n, dtype=np.float64) / sample_rate_hz
    symbol_time = np.arange(m, dtype=np.float64) * symbol_period_s
    doppler_hz = 2.0 * velocity_m_s / (C_M_S / carrier_hz)
    carrier_phase = np.exp(2j * np.pi * doppler_hz * (symbol_time[:, None] + sample_time[None, :]))
    return np.fft.fft(useful * carrier_phase, axis=1, norm="ortho")


def two_path_echo_time_domain(
    tx: np.ndarray,
    range_m: float,
    velocity_m_s: float,
    *,
    direct_visible: bool = True,
    secondary_excess_delay_samples: float = 3.0,
    secondary_tap: complex = 0.35 + 0.20j,
    secondary_velocity_m_s: float | None = None,
    range_walk: bool = True,
    carrier_hz: float = CARRIER_HZ,
    subcarrier_spacing_hz: float = SUBCARRIER_SPACING_HZ,
    symbol_period_s: float = SYMBOL_PERIOD_S,
    cyclic_prefix_s: float = CYCLIC_PREFIX_S,
) -> np.ndarray:
    """Return a time-domain two-path target echo supporting direct-path LOS/NLOS blockage.

    Follows 6G-ISAC-Lab Phase 5 two-path/LOS-NLOS convention:
    - Direct path: unit amplitude at (range_m, velocity_m_s), omitted when direct_visible=False.
    - Secondary reflected path: complex amplitude `secondary_tap` at excess round-trip delay
      `secondary_excess_delay_samples / (N * delta_f)` and radial velocity
      `secondary_velocity_m_s` (defaults to `-velocity_m_s`).
    """
    n = tx.shape[1]
    sample_rate_hz = n * subcarrier_spacing_hz
    excess_range_m = 0.5 * C_M_S * (secondary_excess_delay_samples / sample_rate_hz)
    sec_vel = (-velocity_m_s) if secondary_velocity_m_s is None else secondary_velocity_m_s

    total = np.zeros_like(tx, dtype=np.complex128)
    if direct_visible:
        total += point_echo_time_domain(
            tx,
            range_m,
            velocity_m_s,
            range_walk=range_walk,
            carrier_hz=carrier_hz,
            subcarrier_spacing_hz=subcarrier_spacing_hz,
            symbol_period_s=symbol_period_s,
            cyclic_prefix_s=cyclic_prefix_s,
        )
    if secondary_tap != 0:
        total += complex(secondary_tap) * point_echo_time_domain(
            tx,
            range_m + excess_range_m,
            sec_vel,
            range_walk=range_walk,
            carrier_hz=carrier_hz,
            subcarrier_spacing_hz=subcarrier_spacing_hz,
            symbol_period_s=symbol_period_s,
            cyclic_prefix_s=cyclic_prefix_s,
        )
    return total
