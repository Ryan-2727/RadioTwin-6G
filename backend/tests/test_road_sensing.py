import math
import unittest

import numpy as np

from backend.ofdm_joint import ca_cfar
from backend.road_sensing import RADAR, RoadConfig, describe_echo, run_road_sensing
from backend.urban_geometry import intersects_building


class RoadSensingTests(unittest.TestCase):
    def test_building_segment_bounds(self):
        box = (0, 0, 2, 2, 0, 4)
        self.assertTrue(intersects_building((-3, 0, 1), (3, 0, 1), box))
        self.assertTrue(intersects_building((-3, 1, 1), (3, 1, 1), box))
        self.assertFalse(intersects_building((-3, 0, 5), (3, 0, 5), box))
        self.assertFalse(intersects_building((-3, 0, 1), (-2, 0, 1), box))

    def test_road_sample_range_velocity_and_echo(self):
        result = run_road_sensing(RoadConfig())
        vehicle = result["vehicle"]
        expected = math.sqrt(25**2 + 32**2 + 11**2)
        self.assertEqual(vehicle["position_m"], (18, 3, 2))
        self.assertAlmostEqual(vehicle["range_m"], expected)
        self.assertAlmostEqual(vehicle["radial_velocity_m_s"], -250 / expected)
        self.assertAlmostEqual(vehicle["round_trip_delay_s"], 2 * expected / 299792458)
        self.assertAlmostEqual(vehicle["echo_power_db_re_reference"], -40 * math.log10(expected / 40))
        self.assertGreater(describe_echo((-18, 3, 2), (10, 0, 0))["radial_velocity_m_s"], 0)
        self.assertEqual(RADAR, (-7, 35, 13))
        blocked = run_road_sensing(RoadConfig(15))
        self.assertEqual(blocked["vehicle"]["intersected_building"], 9)
        self.assertIsNone(blocked["vehicle"]["echo_power_db_re_reference"])

    def test_masked_cfar_recomputes_threshold_and_suppresses_only_zero_doppler(self):
        power = np.ones((8, 8))
        power[3] = 0
        self.assertAlmostEqual(ca_cfar(power, 0.001, 3)[4, 4], 36 * (0.001 ** (-1 / 36) - 1))
        result = run_road_sensing(RoadConfig())
        clean, clutter, suppressed = (result["comparisons"][key] for key in ("clean", "clutter", "suppressed"))
        self.assertTrue(clean["vehicle_truth_bin_hit"])
        self.assertFalse(clutter["vehicle_truth_bin_hit"])
        self.assertTrue(suppressed["vehicle_truth_bin_hit"])
        self.assertEqual(suppressed["zero_doppler_power_fraction"], 0)
        center = len(suppressed["velocity_m_s"]) // 2
        self.assertEqual(suppressed["relative_power_db"][:center], clutter["relative_power_db"][:center])
        self.assertEqual(suppressed["relative_power_db"][center + 1:], clutter["relative_power_db"][center + 1:])
        slow = run_road_sensing(RoadConfig(10))["comparisons"]
        self.assertTrue(slow["clean"]["vehicle_truth_bin_hit"])
        self.assertFalse(slow["suppressed"]["vehicle_truth_bin_hit"])
