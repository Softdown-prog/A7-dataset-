import tempfile
import unittest
from pathlib import Path

import numpy as np

from a7_dataset.batch import generate, recipe_for
from a7_dataset.supervised import condition, export_supervised
from a7_dataset.primitive_vector import normalize, reconstruct, normalized_batch
from a7_dataset.vector_export import export_vectors
from a7_dataset.render import render

class PrimitiveVectorTests(unittest.TestCase):
    def test_roundtrip_and_render(self):
        for materials, count in ((False, 10), (True, 50)):
            for i in range(count):
                _, recipe = recipe_for(729, i, 96, "extended", materials)
                attrs = condition(recipe)["attributes"]
                target = normalize(recipe)
                recovered = reconstruct(attrs, target["values"])
                self.assertEqual(condition(recovered)["attributes"], attrs)
                self.assertTrue(np.allclose(normalize(recovered)["values"], target["values"], atol=1e-12))
                _, a = render(recipe)
                _, b = render(recovered)
                self.assertTrue(np.array_equal(a[..., 3], b[..., 3]))
                self.assertLessEqual(np.abs(a.astype(int)-b.astype(int)).max(), 1)
                batch = normalized_batch([(attrs, target)])
                self.assertEqual(batch["values"].dtype, np.float32)
                self.assertEqual(batch["active_mask"].sum(), 11 if materials else 8)

    def test_reject_invalid_predictions(self):
        _, recipe = recipe_for(729, 0, 96)
        attrs = condition(recipe)["attributes"]
        values = normalize(recipe)["values"]
        for idx, bad in ((0, 1.01), (2, float("nan")), (8, .1), (5, -1)):
            trial = values.copy()
            trial[idx] = bad
            with self.assertRaises(ValueError):
                reconstruct(attrs, trial)
        wrong = dict(attrs, aspect="wide" if attrs["aspect"] != "wide" else "tall")
        with self.assertRaisesRegex(ValueError, "requested aspect"):
            reconstruct(wrong, values)

    def test_export_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root/"a", root/"b"
            generate(a, 10, 729, 96, recipes_only=True, profile="extended")
            generate(b, 12, 729, 96, recipes_only=True, profile="objects-v2")
            export_supervised([a,b], root/"corpus")
            (root/"corpus"/"validation.jsonl").unlink()
            (root/"corpus"/"test.jsonl").unlink()
            report = export_vectors(root/"corpus", root/"vectors")
            self.assertEqual(report["count"], 6)
            self.assertEqual(report["skipped_compositions"], 8)
            self.assertEqual(export_vectors(root/"corpus", root/"again"), report)
            with self.assertRaises(ValueError):
                export_vectors(root/"corpus", root/"test", "test")
