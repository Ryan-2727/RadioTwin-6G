import itertools
import unittest
from dataclasses import replace
from math import erfc, sqrt

import numpy as np

from backend.isac import (
    OfdmConfig, demodulate, modulate, point_echo, range_doppler_power, run_ofdm, search_grid,
)
from backend.ofdm_joint import (
    JointConfig, PointTarget, cfar_scale, cfar_threshold, communication_link, frequency_response, peak_mask, run_joint,
)
from backend.road_sensing import RoadConfig, run_road_sensing


def stable(result):
    result["metadata"].pop("elapsed_ms")
    return result


class ProcessingTests(unittest.TestCase):
    def test_explicit_defaults_preserve_previous_shape_and_results(self):
        options = dict(window="rect", interpolate=False, cfar_mode="ca", modulation="bpsk", receiver_mode="zf")
        single = OfdmConfig()
        joint = JointConfig((PointTarget(80, -12),))
        for run, config in ((run_ofdm, single), (run_joint, joint)):
            expected = stable(run(config))
            self.assertEqual(expected, stable(run(replace(config, **options))))
            self.assertFalse(options.keys() & expected["configuration"].keys())
        road = run_road_sensing(RoadConfig(include_mti=False, clutter_source="analytic"))
        self.assertEqual(set(road["comparisons"]), {"clean", "clutter", "suppressed"})

    def test_periodic_windows_preserve_coherent_gain_and_known_sidelobes(self):
        tx = np.ones((64, 64))
        ranges, velocities, _ = search_grid(*tx.shape)
        echo = point_echo(tx, 2 * ranges[1], velocities[len(velocities) // 2])
        for window, amplitude in (("rect", 0.0), ("hann", 0.5), ("hamming", 0.46 / 1.08)):
            power = range_doppler_power(echo, tx, window=window)
            self.assertAlmostEqual(power[32, 2], 1.0, places=12)
            self.assertAlmostEqual(power[32, 3], amplitude**2, places=12)
            self.assertAlmostEqual(power[33, 2], amplitude**2, places=12)
            self.assertAlmostEqual(power[32, 4], 0.0, places=12)

    def test_interpolation_keeps_axes_and_improves_an_off_grid_reference(self):
        config = OfdmConfig(range_m=82, velocity_m_s=-11, window="hann")
        plain = stable(run_ofdm(config))
        fitted = stable(run_ofdm(replace(config, interpolate=True)))
        for field in ("range_m", "velocity_m_s", "relative_power_db"):
            self.assertEqual(plain[field], fitted[field])
        for field, truth, bound in (("range_m", 82, 0.13), ("velocity_m_s", -11, 0.04)):
            self.assertLess(abs(fitted["peak"]["interpolated"][field] - truth), bound)
            self.assertGreater(abs(fitted["peak"][field] - truth), bound)

    def test_qpsk_gray_qam_and_zf_mf(self):
        for modulation, width in (("qpsk", 2), ("16qam", 4)):
            bits = np.array(list(itertools.product([0, 1], repeat=width)), dtype=np.int8)[None, :, :]
            tx = modulate(bits, modulation)
            with self.subTest(modulation=modulation):
                self.assertAlmostEqual(float(np.mean(abs(tx) ** 2)), 1.0)
                np.testing.assert_array_equal(demodulate(tx, modulation), bits)
                self.assertEqual(communication_link(tx, None, np.random.default_rng(1),
                                                    modulation=modulation, bits=bits)["bit_errors"], 0)
        bits = np.array([[[0, 0, 0, 0], [0, 0, 1, 1]]], dtype=np.int8)
        tx = modulate(bits, "16qam")
        zf = range_doppler_power(2 * tx, tx, receiver_mode="zf")
        mf = range_doppler_power(2 * tx, tx, receiver_mode="mf")
        np.testing.assert_allclose(zf, [[4, 0]], atol=1e-14)
        np.testing.assert_allclose(mf, [[4, 2.56]], atol=1e-14)
        rng = np.random.default_rng(88)
        for modulation, width in (("qpsk", 2), ("16qam", 4)):
            bits = rng.integers(0, 2, (2048, 64, width), dtype=np.int8)
            result = communication_link(modulate(bits, modulation), 2, rng, modulation=modulation, bits=bits)
            reference = 0.5 * erfc(sqrt(10**0.2)) if modulation == "qpsk" else 0.09774
            self.assertLess(abs(result["ber"] - reference), 0.002)

    def test_nearby_interferer_masks_ca_and_go_but_not_os_or_so(self):
        power = np.ones((16, 16))
        power[8, 8], power[8, 10] = 18, 100
        hits = {mode: bool(peak_mask(power, cfar_threshold(power, 0.001, mode))[8, 8])
                for mode in ("ca", "os", "go", "so")}
        self.assertEqual(hits, {"ca": False, "os": True, "go": False, "so": True})

    def test_noiseless_os_peak_has_a_json_safe_margin_at_zero_threshold(self):
        ranges, _, _ = search_grid(256, 128)
        result = run_ofdm(OfdmConfig(range_m=8 * ranges[1], velocity_m_s=0, cfar_mode="os"))
        self.assertTrue(result["detections"])
        self.assertIsNone(result["detections"][0]["above_threshold_db"])

    def test_os_cfar_matches_sorted_training_ring_at_all_periodic_boundaries(self):
        rng = np.random.default_rng(173)
        scale = cfar_scale("os", 0.001)
        for power in (rng.exponential(size=(9, 13)), rng.integers(0, 4, size=(4, 5)).astype(float)):
            rows, columns = power.shape
            expected = np.empty_like(power)
            original = power.copy()
            for row, column in np.ndindex(power.shape):
                ring = sorted(power[(row + dy) % rows, (column + dx) % columns]
                              for dy in range(-3, 4) for dx in range(-3, 4) if max(abs(dy), abs(dx)) > 1)
                expected[row, column] = scale * ring[29]
            np.testing.assert_array_equal(cfar_threshold(power, 0.001, "os"), expected)
            np.testing.assert_array_equal(power, original)

    def test_independent_exponential_noise_false_alarm_rates(self):
        rng = np.random.default_rng(173)
        counts = dict.fromkeys(("ca", "os", "go", "so"), 0)
        for _ in range(80):
            power = rng.exponential(size=(64, 64))
            for mode in counts:
                counts[mode] += np.count_nonzero(power > cfar_threshold(power, 0.001, mode))
        for mode, count in counts.items():
            with self.subTest(mode=mode):
                self.assertLess(abs(count / (80 * 64**2) - 0.001), 0.00025)

    def test_complex_mti_cancels_static_and_preserves_on_bin_motion(self):
        tx = np.ones((64, 64))
        ranges, velocities, _ = search_grid(*tx.shape)
        moving = point_echo(tx, 4 * ranges[1], 2 * velocities[len(velocities) // 2 + 1])
        static = 100j * point_echo(tx, 2 * ranges[1], 0)
        result = range_doppler_power(static + moving, tx, subtract_dc=True)
        np.testing.assert_allclose(result, range_doppler_power(moving, tx), atol=1e-13)
        slow = run_road_sensing(RoadConfig(sample_index=10, include_mti=True))["comparisons"]
        fast = run_road_sensing(RoadConfig(sample_index=14, include_mti=True))["comparisons"]
        self.assertTrue(slow["clean"]["vehicle_truth_bin_hit"])
        self.assertFalse(slow["mti"]["vehicle_truth_bin_hit"])
        self.assertTrue(fast["mti"]["vehicle_truth_bin_hit"])
        self.assertLess(fast["mti"]["zero_doppler_power_fraction"], 1e-25)

    def test_complex_cir_frequency_response_cp_and_ls_equalization(self):
        cir = [{"delay_ns": 100, "cir_real": 0.5, "cir_imag": 0.25},
               {"delay_ns": 100 + 1e9 / (4 * 120e3), "cir_real": 0.25, "cir_imag": 0}]
        base = 0.5 + 0.25j
        np.testing.assert_allclose(frequency_response(cir, 4),
                                   [base + 0.25, base - 0.25j, base - 0.25, base + 0.25j], atol=1e-14)
        bits = np.random.default_rng(42).integers(0, 2, size=(64, 64, 4), dtype=np.int8)
        tx = modulate(bits, "16qam")
        link = communication_link(tx, None, np.random.default_rng(19), bits=bits, modulation="16qam", cir=cir)
        self.assertEqual(link["bit_errors"], 0)
        self.assertEqual(link["channel"]["ls_mse"], 0)
        self.assertAlmostEqual(link["channel"]["mean_subcarrier_power_gain"], 0.375)
        with self.assertRaisesRegex(ValueError, "cyclic prefix"):
            frequency_response([cir[0], {**cir[1], "delay_ns": 3200}], 64)
