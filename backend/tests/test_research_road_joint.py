import json
import sys
import unittest
from hashlib import sha256

import numpy as np

from backend.research_road_cases import DEPLOYMENTS, OAKLAND_ID
from backend.mapped_corridor import read_corridor
from backend.verify_arrays import CODEBOOK_DEG, weights
from backend.verify_oakland_map import ROOT
from backend.verify_road_arrays import beam_powers
from backend.verify_road_joint import verify


class RoadJointResearchTests(unittest.TestCase):
    def test_mapped_corridor_binds_configuration_to_frozen_data(self):
        config = json.loads((ROOT / "examples/research-v4.0/bern/joint.json").read_bytes())
        self.assertEqual(read_corridor(config)["dataset_id"], "bern")
        with self.assertRaisesRegex(ValueError, "frozen map checksum"):
            read_corridor({**config, "map_sha256": "0" * 64})

    def test_both_archived_deployments_use_one_solver(self):
        for config, archive in (
            ("west-oakland/joint.json", "research-v2.0-road-joint.json"),
            ("urban-eastbound-joint.json", "research-v3.0-urban-joint.json"),
        ):
            with self.subTest(config=config):
                result = verify(json.loads((ROOT / "examples" / config).read_bytes()))
                archive_bytes = (ROOT / "docs" / archive).read_bytes()
                expected = json.loads(archive_bytes)
                if sys.platform == "win32":  # The archived FFT and libm results were generated on Windows.
                    replay = (json.dumps(result, indent=2, allow_nan=False) + "\n").replace("\n", "\r\n").encode()
                    self.assertEqual(sha256(replay).hexdigest(), sha256(archive_bytes).hexdigest())
                self.assertEqual(result["id"], expected["id"])
                self.assertEqual(result["communication"], expected["communication"])
                for side in ("baseline", "comparison"):
                    for key in ("samples", "covered", "target_trials", "target_hits", "visible_target_trials"):
                        self.assertEqual(result[side][key], expected[side][key])
                    for key in ("total_outage_s", "range_mae_m", "radial_mae_m_s"):
                        self.assertAlmostEqual(result[side][key], expected[side][key], places=9)

    def test_replay_rejects_wrong_scene_and_stations(self):
        configuration = json.loads((ROOT / "examples/urban-eastbound-joint.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "does not match"):
            verify(configuration, DEPLOYMENTS[OAKLAND_ID])
        with self.assertRaisesRegex(ValueError, "does not match"):
            verify({**configuration, "route_north_offset_m": 1})
        configuration["stations_m"][1][1] += 1
        with self.assertRaisesRegex(ValueError, "does not match"):
            verify(configuration)

    def test_free_space_rejects_wrong_axes_and_exports_selected_spectrum(self):
        configuration = json.loads((ROOT / "examples/research-v3.1/free-space.json").read_bytes())
        result = verify(configuration, spectrum_sample=0)
        self.assertEqual(result["communication"]["mode"], "analytic")
        self.assertAlmostEqual(result["samples"][0]["baseline"]["received_power_dbm"], -51.9902083, places=6)
        self.assertIn("spectrum", result["samples"][0]["baseline"]["sensing"])
        self.assertNotIn("spectrum", result["samples"][1]["baseline"]["sensing"])
        configuration["axes"] = "north,east,up in centimetres"
        with self.assertRaisesRegex(ValueError, "coordinates must be"):
            verify(configuration)

    def test_processing_resolves_defaults_and_preserves_legacy_numerics(self):
        config = json.loads((ROOT / "examples/research-v3.1/free-space.json").read_bytes())
        legacy = verify(config)
        result = verify({**config, "processing": {}})
        self.assertNotIn("processing", legacy["sensing"])
        self.assertEqual(result["sensing"]["processing"], {
            "window": "rect", "cfar_mode": "ca", "interpolate": False, "modulation": "bpsk", "receiver_mode": "zf",
        })
        self.assertEqual(result["samples"], legacy["samples"])

    def test_processing_interpolates_matches_and_errors(self):
        config = json.loads((ROOT / "examples/research-v3.1/free-space.json").read_bytes())
        config["processing"] = {"window": "hann", "cfar_mode": "os", "interpolate": True,
                                "modulation": "16qam", "receiver_mode": "mf"}
        result = verify(config, spectrum_sample=0)
        self.assertEqual(result["sensing"]["processing"], config["processing"])
        snapshot = result["samples"][0]["baseline"]["sensing"]
        spectrum = snapshot["spectrum"]
        for target in snapshot["targets"]:
            with self.subTest(target=target["name"]):
                match = target["matched_candidate_index"]
                self.assertIsNotNone(match)
                peak = snapshot["detections"][match]
                grid_range = spectrum["range_m"][peak["range_index"]]
                self.assertNotEqual(peak["range_m"], grid_range)
                self.assertEqual(target["range_error_m"], peak["range_m"] - target["range_m"])
                self.assertEqual(target["velocity_error_m_s"], peak["velocity_m_s"] - target["radial_velocity_m_s"])
                self.assertLess(abs(target["range_error_m"]), abs(grid_range - target["range_m"]))

    def test_processing_rejects_invalid_keys_types_and_values(self):
        config = json.loads((ROOT / "examples/research-v3.1/free-space.json").read_bytes())
        for options in (None, [], {"cfar_enabled": True}, {"window": "triangle"}, {"cfar_mode": "median"},
                        {"interpolate": 1}, {"interpolate": "true"}, {"modulation": "qam"}, {"receiver_mode": ["zf"]}):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, "processing"):
                verify({**config, "processing": options})

    def test_array_beam_powers_against_two_element_steering(self):
        angle_deg = 45
        phase = np.pi * np.sin(np.deg2rad(angle_deg))
        h = np.ones((2, 2, 3), dtype=complex)
        h[:, 1, :] = np.exp(1j * phase)
        np.testing.assert_allclose(np.vdot(weights(angle_deg), weights(angle_deg)), 1)
        gains = beam_powers(h)
        expected = 4 * np.cos((phase - np.pi * np.sin(np.deg2rad(CODEBOOK_DEG))) / 2) ** 2
        np.testing.assert_allclose(gains, expected, rtol=0, atol=1e-12)
        self.assertEqual(CODEBOOK_DEG[int(np.argmax(gains))], angle_deg)
        self.assertGreater(gains.max(), gains[CODEBOOK_DEG.index(0)])
        np.testing.assert_array_equal(beam_powers(np.zeros_like(h)), np.zeros(len(CODEBOOK_DEG)))
