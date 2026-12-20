import json
import unittest
from pathlib import Path

import numpy as np

from backend.isac import complex_noise
from backend.research_road_cases import AXES
from backend.verify_road_clutter_beam import clutter_response, evaluate_clutter_beam, sensing_condition_snapshot
from backend.verify_road_joint import FRAME, serialize_json, target_state

ROOT = Path(__file__).resolve().parents[2]


class RoadClutterBeamTests(unittest.TestCase):
    def test_mti_suppresses_static_clutter_and_restores_moving_target(self):
        rng = np.random.default_rng(20261203)
        grid = 1 - 2 * rng.integers(0, 2, size=FRAME, dtype=np.int8)
        noise = complex_noise(np.random.default_rng(20261204), FRAME, -12.0)
        tx = [0.0, 0.0, 6.0]
        truth = [
            target_state("vehicle", tx, [35.0, 12.0, 2.0], [10.0, 0.0, 0.0], False, "blocking_osm_way_ids", 40.0),
            target_state("parked", tx, [48.0, 6.0, 2.0], [0.0, 0.0, 0.0], False, "blocking_osm_way_ids", 40.0),
        ]
        # Strong synthetic static building bounces at 24 GHz (zero Doppler).
        site_clutter = {
            "amplitude_scale": 1.0,
            "paths": [
                {"delay_ns": 120.0, "cir_real": 0.7, "cir_imag": -0.2},
                {"delay_ns": 265.0, "cir_real": -0.6, "cir_imag": 0.3},
            ],
        }
        vec = clutter_response(site_clutter, FRAME[1], boost_db=20.0)
        unmitigated = sensing_condition_snapshot(grid, noise, truth, 0.001, clutter_vec=vec, mti=False)
        mti_ca = sensing_condition_snapshot(grid, noise, truth, 0.001, clutter_vec=vec, mti=True)
        mti_hann_os = sensing_condition_snapshot(
            grid, noise, truth, 0.001, clutter_vec=vec, mti=True, window="hann", cfar_mode="os", interpolate=True
        )
        self.assertGreater(unmitigated["zero_doppler_power_fraction"], 0.8)
        self.assertLess(mti_ca["zero_doppler_power_fraction"], 1e-20)
        # Hann tapering leaks broadband noise into bin 0 (~1e-3) even after exact DC subtraction.
        self.assertLess(mti_hann_os["zero_doppler_power_fraction"], 0.05)
        # Moving vehicle is recovered by MTI; zero-Doppler parked target is suppressed by MTI.
        self.assertIsNotNone(mti_ca["targets"][0]["matched_candidate_index"])
        self.assertIsNone(mti_ca["targets"][1]["matched_candidate_index"])
        self.assertIsNotNone(mti_hann_os["targets"][0]["matched_candidate_index"])
        self.assertLess(abs(mti_hann_os["targets"][0]["range_error_m"]), abs(mti_ca["targets"][0]["range_error_m"]) + 1e-9)

    def test_evaluate_clutter_beam_cpu_replay_and_hash_guard(self):
        cfg = json.loads((ROOT / "examples/research-v4.0/zurich-west/joint.json").read_bytes())
        corridor = json.loads((ROOT / cfg["map_path"]).read_bytes())
        positions = corridor["positions_m"]
        times = corridor["times_s"]
        clutter_doc = {
            "kind": "research_road_clutter", "schema_version": 1, "mode": "ray_traced",
            "axes": AXES, "scene_id": cfg["scene_id"], "dataset_id": cfg["dataset_id"],
            "map_sha256": cfg["map_sha256"], "frequency_hz": 24e9,
            "sites": [
                {"site_index": i, "radar_m": corridor["stations_m"][i], "path_count": 1,
                 "incoherent_gain_db": -90.0, "amplitude_scale": 1.0,
                 "paths": [{"delay_ns": 150.0 + 30.0 * i, "cir_real": 0.8, "cir_imag": 0.6}]}
                for i in (0, 1)
            ],
        }

        def make_array(side, idx, fixed_cov, best_cov, gain, *, reverse=False):
            rows = [{"time_s": t, "position_m": p} for t, p in zip(times, positions, strict=True)]
            if reverse:
                rows.reverse()
            return {
                "kind": "research_road_arrays", "schema_version": 1, "mode": "ray_traced",
                "scene_id": cfg["scene_id"], "dataset_id": cfg["dataset_id"],
                "map_sha256": cfg["map_sha256"], "site": side, "site_index": idx,
                "tx_m": corridor["stations_m"][idx], "median_paired_gain_db": gain,
                "coverage": {
                    "fixed": {"covered": fixed_cov, "coverage_fraction": fixed_cov / len(positions)},
                    "best_codebook": {"covered": best_cov, "coverage_fraction": best_cov / len(positions)},
                },
                "samples": rows,
            }

        cb = serialize_json(clutter_doc)
        ab = serialize_json(make_array("baseline", 0, 37, 37, 1.2))
        ac = serialize_json(make_array("comparison", 1, 31, 37, 6.5))

        first = evaluate_clutter_beam(cfg, cb, ab, ac, clutter_boost_db=12.0)
        second = evaluate_clutter_beam(cfg, cb, ab, ac, clutter_boost_db=12.0)
        self.assertEqual(serialize_json(first), serialize_json(second))
        beam_comp = first["conditions"]["beam_codebook_mti_hann_os"]["comparison"]
        self.assertEqual(beam_comp["communication"]["covered"], 37)
        self.assertAlmostEqual(beam_comp["communication"]["median_paired_gain_db"], 6.5)
        self.assertLess(first["conditions"]["rt_clutter_mti_ca"]["comparison"]["sensing"]["mean_zero_doppler_power_fraction"], 1e-20)
        self.assertLess(beam_comp["sensing"]["mean_zero_doppler_power_fraction"], 0.05)

        # Reject hash mismatch, wrong clutter carrier (e.g. 3 GHz), and reversed comparison trajectory.
        for bad_cb, bad_ac in (
            (serialize_json({**clutter_doc, "map_sha256": "0" * 64}), ac),
            (serialize_json({**clutter_doc, "frequency_hz": 3e9}), ac),
            (cb, serialize_json(make_array("comparison", 1, 31, 37, 6.5, reverse=True))),
        ):
            with self.assertRaises(ValueError):
                evaluate_clutter_beam(cfg, bad_cb, ab, bad_ac)
