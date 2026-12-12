"""Regression tests for the read-only catalog/CLI and private export contract."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from a7_dataset import job_queue, manager, observability as obs


class NeuralObservationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        ds = manager.generate_dataset(self.root, "ds", "appearance", count=15,
                                      recipes_only=True)
        self.splits = {s: ds["splits"][s]["sha256"] for s in ("train", "validation")}
        png = io.BytesIO()
        Image.new("RGBA", (2, 2), (0, 128, 255, 255)).save(png, format="PNG")
        self.png = png.getvalue()
        for name in ("run-a", "run-b"):
            model = self.root / "runs" / name / "model"
            model.mkdir(parents=True)
            (model / "prediction-00.png").write_bytes(self.png)
            (model / "weights.npz").write_bytes(b"opaque fixture, not exported")
            weights = manager.hash_file(model / "weights.npz")
            report = {"schema": manager.TRAINERS["appearance"][1],
                      "source_sha256": self.splits, "weights_sha256": weights,
                      "parameters": 123, "training_loss": [0.3, 0.2],
                      "neural": {"failure_reasons": {"private/path": 3}, "mae": .1},
                      "style_mean_baseline": {"mae": .2},
                      "predictions": [{"image": "prediction-00.png",
                                       "image_sha256": obs.hash_bytes(self.png)}]}
            manager.write_json(model / "report.json", report)
            manager.write_json(model.parent / "run.json",
                               {"schema": manager.RUN_SCHEMA, "id": name,
                                "kind": "appearance", "dataset_id": "ds",
                                "trainer": manager.TRAINERS["appearance"][0],
                                "trainer_version": "0.7.2",
                                "dataset_record_sha256": manager.hash_file(self.root / "datasets/ds/dataset.json"),
                                "status": "completed", "test_evaluated": False,
                                "completed_at": "2026-12-10T08:15:00+00:00",
                                "report_sha256": manager.hash_file(model / "report.json"),
                                "weights_sha256": weights, "source_sha256": self.splits,
                                "model_path": "model"})

    def test_code_revision_requires_a_clean_checkout(self):
        from unittest.mock import patch
        sha = "a"*40
        for outputs, expected in [([sha,""],sha), ([sha," M experiments/pilot.py"],None),
                                  (["invalid"],None), ([FileNotFoundError()],None)]:
            with patch.object(Path, "exists", return_value=True), \
                    patch.object(subprocess, "check_output", side_effect=outputs):
                self.assertEqual(manager.code_revision(), expected)

    def test_read_export_cli(self):
        cp = subprocess.run([sys.executable, "-m", "a7_dataset.observability", "--root",
                             str(self.root), "query", "get_latest_training_report",
                             "--args", '{"kind":"appearance"}'], capture_output=True, check=True)
        data = json.loads(cp.stdout)
        self.assertEqual(data["model"]["architecture"]["parameters"], 123)
        self.assertEqual(data["metrics"]["training_loss"], [0.3, 0.2])
        self.assertNotIn("failure_reasons", data["metrics"]["neural"])
        self.assertIsNone(data["model"]["code_revision"])
        self.assertEqual(len(obs.query(self.root, "list_models", version="0.7.2")["checkpoints"]), 2)
        self.assertTrue(obs.query(self.root, "compare_checkpoints", checkpoint="run-a",
                                  other="run-b")["comparable"])
        out = self.root / "private-staging"
        obs.export(self.root, "run-a", out)
        self.assertEqual({p.name for p in out.iterdir()}, {"index.json", "preview-0.png"})
        self.assertEqual((out / "preview-0.png").read_bytes(), self.png)

    def test_paths_and_tampering_fail_closed(self):
        with self.assertRaises(ValueError):
            obs.query(self.root, "get_model_metadata", checkpoint="../ds")
        model = self.root / "runs/run-a/model"
        (model / "prediction-00.png").write_bytes(b"corrupted")
        out = self.root / "not-published"
        with self.assertRaises(ValueError):
            obs.export(self.root, "run-a", out)
        self.assertFalse(out.exists())
        (model / "weights.npz").write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            obs.query(self.root, "get_model_metadata", checkpoint="run-a")
        self.assertEqual(obs.query(self.root, "list_models")["unverified_checkpoints"], ["run-a"])

    def test_queue_is_not_created_and_hides_details(self):
        self.assertEqual(obs.query(self.root, "get_training_status")["status"], "unavailable")
        queue = job_queue.queue_path(self.root)
        self.assertFalse(queue.exists())
        job_queue.enqueue(self.root, "train-a",
                          {"operation": "train", "parameters": {"dataset": "ds", "run": "run-c"}})
        status = obs.query(self.root, "get_training_status")
        self.assertEqual(status["jobs"][0]["id"], "train-a")
        self.assertNotIn("request", status["jobs"][0])


if __name__ == "__main__":
    unittest.main()
