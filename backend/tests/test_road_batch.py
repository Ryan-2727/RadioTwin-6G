import json
import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.research_road_cases import free_space_deployment
from backend.verify_road_joint import evaluate, serialize_json
from tools.run_road_batch import ROOT, run_batch


class RoadBatchTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.output = folder / "results"
        self.deployments = folder / "deployments"
        self.deployments.mkdir()
        self.study = folder / "study.json"
        self.state = self.output / "batch-state.json"
        self.ids = ("first", "second", "third")
        self.configs = {}
        template = json.loads((ROOT / "examples/research-v3.1/free-space.json").read_bytes())
        for index, name in enumerate(self.ids):
            config = {**template, "seed": template["seed"] + index}
            path = folder / f"{name}-config.json"
            path.write_bytes(serialize_json(config))
            self.configs[name] = path
            self.deployment(name).write_bytes(serialize_json(free_space_deployment(config)))
        self.study.write_bytes(serialize_json({"schema_version": 1, "scenes": [
            {"id": name, "case": str(path)} for name, path in self.configs.items()
        ]}))

    def deployment(self, name):
        return self.deployments / f"{name}-deployment.json"

    def result(self, name):
        return self.output / f"{name}-joint.json"

    def run_study(self):
        run_batch(self.study, self.deployments, self.output)

    def records(self):
        rows = json.loads(self.state.read_bytes())["scenes"]
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        return {row["id"]: row for row in rows}

    def assert_complete(self):
        records = self.records()
        self.assertEqual(tuple(records), self.ids)
        for name, row in records.items():
            self.assertEqual(row["status"], "completed")
            self.assertIsNone(row["error"])
            self.assertGreaterEqual(row["elapsed_ms"], 0)
            for key, path in (("config_sha256", self.configs[name]), ("deployment_sha256", self.deployment(name)),
                              ("output_sha256", self.result(name))):
                self.assertEqual(row[key], sha256(path.read_bytes()).hexdigest())

    def test_cli_outputs_match_single_run_byte_for_byte(self):
        subprocess.run([sys.executable, str(ROOT / "tools/run_road_batch.py"), "--study", str(self.study),
                        "--deployment-dir", str(self.deployments), "--output-dir", str(self.output)],
                       cwd=self.study.parent, check=True, capture_output=True)
        single = self.study.parent / "single.json"
        for name in self.ids:
            with self.subTest(scene=name):
                subprocess.run([sys.executable, "-m", "backend.verify_road_joint", "--config", str(self.configs[name]),
                                "--deployment", str(self.deployment(name)), "--output", str(single)],
                               cwd=ROOT, check=True, capture_output=True)
                self.assertEqual(self.result(name).read_bytes(), single.read_bytes())
        self.assert_complete()

    def test_resume_after_interruption_without_repeating_completed_scene(self):
        first = evaluate(json.loads(self.configs["first"].read_bytes()), self.deployment("first").read_bytes())
        with patch("backend.verify_road_joint.evaluate", side_effect=[first, KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                self.run_study()
        partial = self.records()
        self.assertEqual(tuple(partial), ("first", "second"))
        self.assertEqual(partial["first"]["status"], "completed")
        self.assertEqual(partial["second"]["status"], "failed")
        self.assertIn("KeyboardInterrupt", partial["second"]["error"])
        self.assertIsNone(partial["second"]["output_sha256"])
        self.assertFalse(self.result("second").exists())
        mtime = self.result("first").stat().st_mtime_ns

        with patch("backend.verify_road_joint.evaluate", wraps=evaluate) as solver:
            self.run_study()
            self.assertEqual(solver.call_count, 2)
        self.assert_complete()
        self.assertEqual(self.records()["first"], partial["first"])
        self.assertEqual(self.result("first").stat().st_mtime_ns, mtime)
        state = self.state.read_bytes()
        with patch("backend.verify_road_joint.evaluate", wraps=evaluate) as solver:
            self.run_study()
            solver.assert_not_called()
        self.assertEqual(self.state.read_bytes(), state)

    def test_repairs_output_and_detects_changed_deployment(self):
        self.run_study()
        expected = self.result("first").read_bytes()
        self.result("first").write_bytes(b"tampered")
        self.deployment("second").write_bytes(self.deployment("second").read_bytes() + b"\n")
        with patch("backend.verify_road_joint.evaluate", wraps=evaluate) as solver:
            self.run_study()
            self.assertEqual(solver.call_count, 2)
        self.assertEqual(self.result("first").read_bytes(), expected)
        self.assert_complete()

    def test_refuses_changed_study_or_config_without_writing(self):
        self.run_study()
        before = {path: path.read_bytes() for path in self.output.iterdir()}
        for path, field in ((self.study, "study_sha256"), (self.configs["third"], "config_sha256")):
            with self.subTest(field=field):
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                with patch("backend.verify_road_joint.evaluate", wraps=evaluate) as solver:
                    with self.assertRaisesRegex(ValueError, f"{field} changed"):
                        self.run_study()
                    solver.assert_not_called()
                self.assertEqual({path: path.read_bytes() for path in self.output.iterdir()}, before)
                path.write_bytes(original)
