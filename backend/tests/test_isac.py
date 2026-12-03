import math
import unittest

from backend.isac import OfdmConfig, run_ofdm


class OfdmTests(unittest.TestCase):
    def test_grid_target_and_signed_velocity(self):
        range_bin = 299792458 / (2 * 128 * 120000)
        speed_bin = 299792458 / (2 * 24e9 * 256 * (1.25 / 120000))
        for signed_bin in (-5, 0, 5):
            with self.subTest(signed_bin=signed_bin):
                result = run_ofdm(OfdmConfig(8 * range_bin, signed_bin * speed_bin))
                peak = result["peak"]
                self.assertEqual(peak["range_index"], 8)
                self.assertAlmostEqual(peak["range_m"], 8 * range_bin, places=10)
                self.assertAlmostEqual(peak["velocity_m_s"], signed_bin * speed_bin, places=10)
                row = result["relative_power_db"][peak["velocity_index"]]
                self.assertEqual(row[8], 0)
                self.assertLess(max(row[:8] + row[9:]), -110)

    def test_off_grid_estimate_and_independent_sidelobe_formula(self):
        range_bin = 299792458 / (2 * 128 * 120000)
        speed_bin = 299792458 / (2 * 24e9 * 256 * (1.25 / 120000))
        result = run_ofdm(OfdmConfig(8.27 * range_bin, -5.43 * speed_bin))
        peak = result["peak"]
        self.assertLess(abs(peak["range_error_m"]), range_bin / 2)
        self.assertLess(abs(peak["velocity_error_m_s"]), speed_bin / 2)
        # Closed form for the power ratio of two bins of a rectangular-window tone.
        expected_db = 20 * math.log10(math.sin(math.pi * 0.27 / 128) / math.sin(math.pi * 0.73 / 128))
        actual_db = result["relative_power_db"][peak["velocity_index"]][9]
        self.assertAlmostEqual(actual_db, expected_db, places=10)

    def test_noise_is_reproducible_and_changes_spectrum(self):
        config = OfdmConfig(snr_db=0)
        result = run_ofdm(config)
        self.assertEqual(result["relative_power_db"], run_ofdm(config)["relative_power_db"])
        self.assertNotEqual(result["relative_power_db"], run_ofdm(OfdmConfig())["relative_power_db"])
        self.assertLess(abs(result["peak"]["range_error_m"]), result["range_bin_m"] / 2)
        self.assertLess(abs(result["peak"]["velocity_error_m_s"]), result["velocity_bin_m_s"] / 2)

    def test_operating_limits(self):
        for config in (OfdmConfig(range_m=0), OfdmConfig(range_m=251), OfdmConfig(velocity_m_s=-31),
                       OfdmConfig(subcarriers=0), OfdmConfig(symbols=512), OfdmConfig(snr_db=float("nan"))):
            with self.subTest(config=config), self.assertRaises(ValueError):
                run_ofdm(config)
        for distance, speed in ((1, -30), (250, 30)):
            result = run_ofdm(OfdmConfig(distance, speed, subcarriers=64, symbols=64))
            self.assertLessEqual(abs(result["peak"]["range_error_m"]), result["range_bin_m"] / 2)
            self.assertLessEqual(abs(result["peak"]["velocity_error_m_s"]), result["velocity_bin_m_s"] / 2)


if __name__ == "__main__":
    unittest.main()
