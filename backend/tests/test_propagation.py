import math
import unittest

from backend.propagation import coverage_grid, free_space_link


class FreeSpaceTests(unittest.TestCase):
    def test_reference_link_in_three_dimensions(self):
        result = free_space_link((0, 0, 0), (48, 64, 60), 3e9, 30)
        self.assertEqual(result.distance_m, 100)
        self.assertAlmostEqual(result.fspl_db, 81.99, delta=0.005)
        self.assertAlmostEqual(result.received_power_dbm, -51.99, delta=0.005)
        self.assertAlmostEqual(result.delay_ns, 333.56, delta=0.005)
        wavelength = 299_792_458 / 3e9
        attenuation = (wavelength / (4 * math.pi * 100)) ** 2
        self.assertAlmostEqual(result.received_power_dbm, 10 * math.log10(1000 * attenuation), places=10)

    def test_distance_frequency_and_power_scaling(self):
        tx, rx = (0, 0, 0), (100, 0, 0)
        baseline = free_space_link(tx, rx, 3e9, 30)
        farther = free_space_link(tx, (200, 0, 0), 3e9, 30)
        higher_frequency = free_space_link(tx, rx, 6e9, 30)
        stronger_tx = free_space_link(tx, rx, 3e9, 40)
        self.assertAlmostEqual(farther.fspl_db - baseline.fspl_db, 6.0205999133, places=9)
        self.assertAlmostEqual(higher_frequency.fspl_db, farther.fspl_db, places=9)
        self.assertAlmostEqual(farther.delay_ns, 2 * baseline.delay_ns, places=9)
        self.assertAlmostEqual(stronger_tx.received_power_dbm - baseline.received_power_dbm, 10, places=9)

    def test_invalid_parameters(self):
        tx = (0, 0, 0)
        for rx, frequency, power in [
            (tx, 3e9, 30), ((0, 0, 0.5), 3e9, 30), ((0, math.inf, 0), 3e9, 30),
            ((1, 0, 0), 0, 30), ((1, 0, 0), -1, 30),
            ((1, 0, 0), math.nan, 30), ((1, 0, 0), 3e9, math.inf),
        ]:
            with self.subTest(rx=rx, frequency=frequency, power=power):
                with self.assertRaises(ValueError):
                    free_space_link(tx, rx, frequency, power)
        self.assertEqual(free_space_link(tx, (1, 0, 0), 3e9, 30).distance_m, 1)

    def test_coverage_coordinates_and_exclusion(self):
        tx = (-70.5, 70.5, 2)
        grid = coverage_grid(tx, 2, 3e9, 30)
        self.assertEqual(len(grid), 48)
        self.assertTrue(all(len(row) == 48 for row in grid))
        self.assertIsNone(grid[0][0])
        self.assertEqual(sum(value is None for row in grid for value in row), 1)
        for row, column, x, y in [(0, 1, -67.5, 70.5), (2, 0, -70.5, 64.5), (47, 47, 70.5, -70.5)]:
            distance = math.hypot(x - tx[0], y - tx[1])
            expected = 30 - 20 * math.log10(4 * math.pi * distance * 3e9 / 299_792_458)
            self.assertAlmostEqual(grid[row][column], expected, places=10)
        elevated = coverage_grid(tx, 3, 3e9, 30)
        self.assertEqual(elevated[0][0], free_space_link(tx, (-70.5, 70.5, 3), 3e9, 30).received_power_dbm)


if __name__ == "__main__":
    unittest.main()
