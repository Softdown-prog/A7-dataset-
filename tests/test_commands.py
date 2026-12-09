import unittest
import tempfile
from pathlib import Path
from copy import deepcopy

from a7_dataset.batch import recipe_for, generate
from a7_dataset.commands import encode, decode
from a7_dataset.render import render
from a7_dataset.baseline import RetrievalBaseline, corpus_rows, evaluate, compare_render
from a7_dataset.supervised import export_supervised

class CommandTests(unittest.TestCase):
    def test_lossless_roundtrip(self):
        for profile, count in (("extended", 10), ("objects", 6), ("objects-v2", 12)):
            for index in range(count):
                _, recipe = recipe_for(729, index, 96, profile, profile == "extended")
                program = encode(recipe)
                self.assertEqual(decode(program), recipe)
                self.assertEqual(render(decode(program))[0], render(recipe)[0])
                bad = deepcopy(program)
                bad["commands"][0]["op"] = "unknown"
                with self.assertRaises(ValueError):
                    decode(bad)

    def test_train_only_and_ood(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate(root/"batch", 30, 729, 64, recipes_only=True, profile="extended")
            export_supervised([root/"batch"], root/"corpus")
            model = RetrievalBaseline(corpus_rows(root/"corpus", "train"))
            first = next(corpus_rows(root/"corpus", "train"))
            program = model.predict(first["input"]["attributes"])
            self.assertIsNotNone(program)
            self.assertEqual(compare_render(first["target"]["recipe"], first["target"]["recipe"]),
                             {"mask_iou": 1., "rgba_mae": 0.})
            # Validation categories are entirely unseen in the current split.
            result = evaluate(root/"corpus")
            self.assertEqual(result["total"], 6)
            self.assertEqual(result["coverage"], 0)
            self.assertIsNone(result["render_metrics_covered"])
            with self.assertRaises(ValueError):
                evaluate(root/"corpus", "test")
            with self.assertRaises(ValueError):
                RetrievalBaseline(corpus_rows(root/"corpus", "validation"))
            # Validation must not read the test payload.
            (root/"corpus"/"test.jsonl").unlink()
            self.assertEqual(evaluate(root/"corpus"), result)
            train = root/"corpus"/"train.jsonl"
            train.write_bytes(train.read_bytes()+b"\n")
            with self.assertRaises(ValueError):
                evaluate(root/"corpus")
