import json
import unittest
from pathlib import Path

import numpy as np

from backend.isac import complex_noise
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
        archive = ROOT / "data/road-benchmarks"
        cb = (archive / "clutter/zurich-west-clutter-24g.json").read_bytes()
        ab = (archive / "arrays/zurich-west-arrays-baseline.json").read_bytes()
        ac = (archive / "arrays/zurich-west-arrays-comparison.json").read_bytes()
        clutter_doc = json.loads(cb)
        comparison = json.loads(ac)

        first = evaluate_clutter_beam(cfg, cb, ab, ac)
        second = evaluate_clutter_beam(cfg, cb, ab, ac)
        self.assertEqual(serialize_json(first), serialize_json(second))
        beam_comp = first["conditions"]["beam_codebook_mti_hann_os"]["comparison"]
        self.assertEqual(beam_comp["communication"]["covered"], 37)
        self.assertAlmostEqual(beam_comp["communication"]["median_paired_gain_db"], 7.040531565914208)
        self.assertEqual(first["conditions"]["clean_rect_ca"]["comparison"]["communication"]["covered"], 31)
        self.assertLess(first["conditions"]["rt_clutter_mti_ca"]["comparison"]["sensing"]["mean_zero_doppler_power_fraction"], 1e-20)
        self.assertLess(beam_comp["sensing"]["mean_zero_doppler_power_fraction"], 0.05)

        altered_coverage = {**comparison, "coverage": {**comparison["coverage"],
                            "best_codebook": {"covered": 0, "coverage_fraction": 0.0}}}
        altered_power = json.loads(ac)
        altered_power["samples"][0]["best_codebook_dbm"] += 10
        altered_cfr = json.loads(ac)
        altered_cfr["samples"][0]["h"][0][0][0][0] += 1
        altered_scale = json.loads(cb)
        altered_scale["sites"][0]["amplitude_scale"] *= 2
        # Reject inconsistent inputs even when the original time and positions are retained.
        for bad_cb, bad_ac in (
            (serialize_json({**clutter_doc, "map_sha256": "0" * 64}), ac),
            (serialize_json({**clutter_doc, "frequency_hz": 3e9}), ac),
            (serialize_json(altered_scale), ac),
            (cb, serialize_json({**comparison, "samples": comparison["samples"][::-1]})),
            (cb, serialize_json(altered_coverage)),
            (cb, serialize_json(altered_power)),
            (cb, serialize_json(altered_cfr)),
            (cb, serialize_json({**comparison, "median_paired_gain_db": 0.0})),
            (cb, serialize_json({**comparison, "carrier_hz": 24e9})),
        ):
            with self.assertRaises(ValueError):
                evaluate_clutter_beam(cfg, bad_cb, ab, bad_ac)
