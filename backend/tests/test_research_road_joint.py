import json
import unittest

from backend.research_road_cases import DEPLOYMENTS, OAKLAND_ID
from backend.mapped_corridor import read_corridor
from backend.verify_oakland_map import ROOT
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
                expected = json.loads((ROOT / "docs" / archive).read_bytes())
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
