import csv
import json
import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.mapped_corridor import read_corridor
from backend.verify_oakland_map import ROOT
from tools.reproduce_road_study import GEOMETRY_ABS_TOL, compare

TOOLS_DIR = str(ROOT / "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import exchange_road_evidence  # noqa: E402
import review_research_result  # noqa: E402


class ReviewAndExchangeTests(unittest.TestCase):
    def test_geometry_comparison_tolerates_cross_platform_projection_roundoff(self):
        # Coordinates reported by the Ubuntu runner and the Windows reference.
        actual = {"footprint_m": [[0.24538388514039863, 4.0]], "osm_way_id": 37}
        reference = {"footprint_m": [[0.24538388582623694, 4.0]], "osm_way_id": 37}
        compare(actual, reference, "geometry", abs_tol=GEOMETRY_ABS_TOL)
        with self.assertRaises(ValueError):
            compare(actual, reference, "numerical result")
        with self.assertRaises(ValueError):
            compare({**actual, "footprint_m": [[0.24539, 4.0]]}, reference, "geometry", abs_tol=GEOMETRY_ABS_TOL)
        with self.assertRaises(ValueError):
            compare({**actual, "osm_way_id": 38}, reference, "geometry", abs_tol=GEOMETRY_ABS_TOL)

    def test_site_tx_power_rejects_mismatched_per_site_power(self):
        dep_path = ROOT / "docs/research-v1.4-deployment.json"
        raw = json.loads(dep_path.read_bytes())
        self.assertEqual(review_research_result.site_tx_power_dbm(raw, 0), 30.0)
        self.assertEqual(review_research_result.site_tx_power_dbm(raw, 1), 30.0)

        mismatched_equal = {**raw, "transmit_powers_dbm": {"single_a": [30], "equal_per_site": [30, 27]}}
        with self.assertRaisesRegex(ValueError, "Inconsistent per-site transmit power"):
            review_research_result.site_tx_power_dbm(mismatched_equal, 1)

        different_b = {**raw, "transmit_powers_dbm": {"single_a": [30], "single_b": [27]}}
        self.assertEqual(review_research_result.site_tx_power_dbm(different_b, 1), 27.0)

    def test_exchange_verifies_total_outage_and_rejects_unequal_site_power(self):
        joint = ROOT / "docs/research-v2.0-road-joint.json"
        deployment = ROOT / "docs/research-v1.4-deployment.json"
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "west-oakland-csv"
            exchange_road_evidence.export(joint, deployment, folder)
            summary = exchange_road_evidence.review(folder)
            self.assertAlmostEqual(summary["baseline"]["total_outage_s"], 1.6081666752908, places=9)
            self.assertEqual(summary["comparison"]["total_outage_s"], 0.0)

            # Shift the timestamp at the start of an outage block so total_outage_s changes cleanly.
            samples_csv = folder / "samples.csv"
            with samples_csv.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.reader(stream))
            baseline_indices = [i for i, r in enumerate(rows) if i > 0 and r[0] == "baseline"]
            target_row = next(
                idx
                for idx in baseline_indices[:-1]
                if not rows[idx][6] or float(rows[idx][6]) < 5.0
            )
            rows[target_row][2] = str(float(rows[target_row][2]) - 0.5)
            with samples_csv.open("w", newline="", encoding="utf-8") as stream:
                csv.writer(stream).writerows(rows)
            meta_path = folder / "metadata.json"
            meta = json.loads(meta_path.read_bytes())
            meta["tables"]["samples"] = sha256(samples_csv.read_bytes()).hexdigest()
            meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "CSV metrics differ from JSON"):
                exchange_road_evidence.review(folder)

            # Reject unequal site transmit power in exchange export.
            raw = json.loads(deployment.read_bytes())
            raw["transmit_powers_dbm"] = {"single_a": [30], "single_b": [25]}
            bad_dep = Path(tmp) / "bad-dep.json"
            bad_dep_bytes = json.dumps(raw, indent=2).encode()
            bad_dep.write_bytes(bad_dep_bytes)
            joint_doc = json.loads(joint.read_bytes())
            joint_doc["deployment_sha256"] = sha256(bad_dep_bytes).hexdigest()
            bad_joint = Path(tmp) / "bad-joint.json"
            bad_joint.write_text(json.dumps(joint_doc, indent=2), encoding="utf-8")
            with self.assertRaises(ValueError):
                exchange_road_evidence.export(bad_joint, bad_dep, Path(tmp) / "should-fail")

    def test_prepare_mapped_corridor_supports_output_outside_repo_root(self):
        source = ROOT / "examples/west-oakland/source.json"
        with TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "external-corridor"
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.prepare_mapped_corridor",
                    str(source),
                    str(out_dir),
                    "--dataset-id",
                    "external-oakland-test",
                    "--anchor",
                    "-122.3023871",
                    "37.807003",
                    "--source-url",
                    "https://example.invalid/oakland",
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            config = json.loads((out_dir / "joint.json").read_bytes())
            self.assertEqual(Path(config["map_path"]).resolve(), (out_dir / "map.json").resolve())
            scene = read_corridor(config)
            self.assertEqual(scene["dataset_id"], "external-oakland-test")
