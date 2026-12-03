import unittest

import numpy as np

from backend.isac import search_grid
from backend.ofdm_joint import JointConfig, PointTarget, ca_cfar, communication_link, peak_mask, run_joint


class JointOfdmTests(unittest.TestCase):
    def test_cfar_threshold_and_wrap_match_independent_hand_calculation(self):
        power = np.ones((8, 8))
        power[0, 1] = 400  # Guard cell.
        power[0, 6] = 41   # Two bins away across the periodic boundary.
        power[0, 0] = 1000
        pfa = 0.001
        expected = 2 * 40 * (pfa ** (-1 / 40) - 1)
        threshold = ca_cfar(power, pfa)
        self.assertAlmostEqual(threshold[0, 0], expected, places=12)
        self.assertTrue(peak_mask(power, threshold)[0, 0])
        self.assertFalse(peak_mask(power, threshold)[0, 1])

    def test_two_targets_and_noiseless_bpsk_use_same_frame(self):
        m, n = 256, 128
        ranges, speeds, _ = search_grid(m, n)
        bins = {(8, 8), (20, 16)}
        targets = tuple(PointTarget(float(ranges[column]), float(speeds[row]), -3)
                        for row, column in sorted(bins))
        case = JointConfig(targets, echo_snr_db=-12, eb_n0_db=None, pfa=0.0001)
        result = run_joint(case)
        peaks = {(p["velocity_index"], p["range_index"]) for p in result["detections"]}
        self.assertTrue(bins <= peaks)
        self.assertEqual(result["communication"]["bit_errors"], 0)
        self.assertEqual(result["communication"]["bit_count"], m * n)
        self.assertEqual(result["communication"]["cp_samples"], n // 4)
        repeated = run_joint(case)
        self.assertEqual(result["metadata"]["frame_bits_sha256"], repeated["metadata"]["frame_bits_sha256"])
        self.assertEqual(result["relative_power_db"], repeated["relative_power_db"])
        empty = run_joint(JointConfig((), echo_snr_db=-12, eb_n0_db=None, pfa=0.0001))
        self.assertEqual(empty["metadata"]["frame_bits_sha256"], result["metadata"]["frame_bits_sha256"])
        self.assertEqual(empty["communication"], result["communication"])
        self.assertNotEqual(empty["relative_power_db"], result["relative_power_db"])

    def test_bpsk_noise_and_theoretical_reference(self):
        rng = np.random.default_rng(103)
        tx = 1 - 2 * rng.integers(0, 2, (512, 256))
        result = communication_link(tx, 0, rng)
        self.assertAlmostEqual(result["theoretical_ber"], 0.07864960352514256)
        self.assertAlmostEqual(result["ber"], result["theoretical_ber"], delta=0.003)
