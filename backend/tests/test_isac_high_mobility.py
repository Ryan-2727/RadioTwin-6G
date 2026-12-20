import json
import unittest

import numpy as np

from backend.isac import CARRIER_HZ, SUBCARRIER_SPACING_HZ, SYMBOL_PERIOD_S, point_echo, range_doppler_power
from backend.isac_high_mobility import (
    analytic_ici_fraction,
    diagonal_ici_coefficient,
    point_echo_time_domain,
    two_path_echo_time_domain,
)
from backend.propagation import C_M_S
from backend.verify_oakland_map import ROOT
from backend.verify_road_high_mobility import corridor_high_mobility_benchmark, velocity_sweep_benchmark
from backend.verify_road_joint import serialize_json


class HighMobilityIsacTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(20261220)
        bits = rng.integers(0, 2, size=(64, 128), dtype=np.int8)
        cls.tx = (1 - 2 * bits).astype(np.complex128)

    def test_zero_speed_matches_frequency_domain_point_echo(self):
        legacy = point_echo(self.tx, 80.0, 0.0)
        ici_zero = point_echo_time_domain(self.tx, 80.0, 0.0, range_walk=False)
        walk_zero = point_echo_time_domain(self.tx, 80.0, 0.0, range_walk=True)
        np.testing.assert_allclose(ici_zero, legacy, atol=1e-12, rtol=0)
        np.testing.assert_allclose(walk_zero, legacy, atol=1e-12, rtol=0)

    def test_one_subcarrier_doppler_shifts_tone_by_exactly_one_bin(self):
        m, n = 4, 128
        tone = np.zeros((m, n), dtype=np.complex128)
        tone[:, 5] = 1.0
        # f_D = +delta_f => velocity = lambda * delta_f / 2
        wavelength = C_M_S / CARRIER_HZ
        velocity = 0.5 * wavelength * SUBCARRIER_SPACING_HZ
        out = point_echo_time_domain(tone, 0.0, velocity, range_walk=False)
        expected_slow = np.exp(2j * np.pi * SUBCARRIER_SPACING_HZ * SYMBOL_PERIOD_S * np.arange(m))
        expected = np.roll(tone, 1, axis=1) * expected_slow[:, None]
        np.testing.assert_allclose(out, expected, atol=1e-12, rtol=0)

    def test_parseval_power_and_analytic_ici_fraction_at_high_speed(self):
        speed = 120.0
        n = self.tx.shape[1]
        legacy = point_echo(self.tx, 80.0, speed)
        ici = point_echo_time_domain(self.tx, 80.0, speed, range_walk=False)
        np.testing.assert_allclose(np.mean(np.abs(ici) ** 2), np.mean(np.abs(legacy) ** 2), atol=1e-12, rtol=0)

        eps = 2.0 * speed / ((C_M_S / CARRIER_HZ) * SUBCARRIER_SPACING_HZ)
        c0 = diagonal_ici_coefficient(eps, n)
        measured = float(np.mean(np.abs(ici - c0 * legacy) ** 2) / np.mean(np.abs(legacy) ** 2))
        theory = analytic_ici_fraction(speed, n, path_factor=2)
        self.assertGreater(theory, 0.05)
        np.testing.assert_allclose(measured, theory, rtol=0.03, atol=1e-12)

    def test_retarded_time_range_walk_matches_direct_analytic_tone(self):
        m, n = 2, 128
        tone = np.zeros((m, n), dtype=np.complex128)
        k = n - 1
        tone[:, k] = 1.0
        fs = n * SUBCARRIER_SPACING_HZ
        local_t = np.arange(n)[None, :] / fs
        sym_t = np.arange(m)[:, None] * SYMBOL_PERIOD_S
        total_t = sym_t + local_t
        tone_hz = k * SUBCARRIER_SPACING_HZ
        delay_s = 2.0 * 80.0 / C_M_S

        for speed in (-120.0, 120.0):
            slope = -2.0 * speed / C_M_S
            expected_time = (
                np.exp(2j * np.pi * (tone_hz * (local_t - delay_s - slope * total_t) - CARRIER_HZ * slope * total_t))
                / np.sqrt(n)
            )
            out = point_echo_time_domain(tone, 80.0, speed, range_walk=True)
            np.testing.assert_allclose(np.fft.ifft(out, axis=1, norm="ortho"), expected_time, atol=1e-12, rtol=0)

    def test_cp_overflow_rejected_and_nlos_blockage_removes_only_direct_path(self):
        with self.assertRaisesRegex(ValueError, "cyclic prefix"):
            point_echo_time_domain(self.tx, 400.0, 10.0, range_walk=True)

        los = two_path_echo_time_domain(self.tx, 80.0, 35.0, direct_visible=True)
        nlos = two_path_echo_time_domain(self.tx, 80.0, 35.0, direct_visible=False)
        direct = point_echo_time_domain(self.tx, 80.0, 35.0, range_walk=True)
        np.testing.assert_allclose(los - nlos, direct, atol=1e-12, rtol=0)
        # In NLOS, power drops strictly below LOS and RD peak moves away from direct velocity.
        self.assertLess(np.mean(np.abs(nlos) ** 2), np.mean(np.abs(los) ** 2))
        self.assertGreater(range_doppler_power(nlos, self.tx).max(), 0.0)

    def test_velocity_sweep_and_osm_corridor_benchmark_are_deterministic(self):
        sweep_a = velocity_sweep_benchmark(trials=4, seed=20261220)
        sweep_b = velocity_sweep_benchmark(trials=4, seed=20261220)
        self.assertEqual(serialize_json(sweep_a), serialize_json(sweep_b))
        zero_row = sweep_a["sweep"][0]
        hi_row = sweep_a["sweep"][-1]
        self.assertEqual(zero_row["velocity_m_s"], 0.0)
        self.assertAlmostEqual(zero_row["measured_ici_fraction"], 0.0, places=12)
        self.assertGreater(hi_row["measured_ici_fraction"], 0.05)
        self.assertGreater(hi_row["clean_peak_loss_walk_db"], 0.3)

        cfg = json.loads((ROOT / "examples/research-v4.0/martigny/joint.json").read_bytes())
        corridor = corridor_high_mobility_benchmark(cfg)
        self.assertEqual(corridor["dataset_id"], "martigny")
        comp_60 = corridor["corridor_speeds"]["60m_s"]["comparison"]["two_path_nlos_aware"]
        self.assertEqual(comp_60["blocked_samples"], 29)
        self.assertEqual(comp_60["visible_samples"], 8)
