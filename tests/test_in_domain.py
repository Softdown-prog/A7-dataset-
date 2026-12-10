import json
import tempfile
import unittest
from pathlib import Path

from a7_dataset.batch import generate
from a7_dataset.supervised import export_supervised
from a7_dataset.baseline import evaluate, corpus_rows
from a7_dataset.token_export import export_tokens

class InDomainTests(unittest.TestCase):
    def test_grouped_known_categories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batches = {}
            for split, seed in (("train", 8101), ("validation", 8102), ("test", 8103)):
                batch = root / split
                generate(batch, 20, seed, 64, recipes_only=True, profile="extended")
                batches[split] = [batch]
            corpus = root / "corpus"
            meta = export_supervised([], corpus, batches)
            self.assertEqual(meta["evaluation"], "seed_group_in_domain")
            self.assertEqual(meta["count"], 36)
            self.assertEqual(meta["seed_groups"], {"train": [8101], "validation": [8102], "test": [8103]})
            ids = set()
            for split in batches:
                rows = list(corpus_rows(corpus, split))
                self.assertEqual(len(rows), 12)
                self.assertEqual({r["input"]["attributes"]["category"] for r in rows},
                                 {"ellipsoid", "capsule", "bevel", "diamond", "hexagon", "cross"})
                for row in rows:
                    self.assertNotIn(row["sample_id"], ids)
                    ids.add(row["sample_id"])
                    self.assertNotIn("generator_seed_group", row["input"]["attributes"])
            (corpus / "test.jsonl").unlink()
            report = evaluate(corpus)
            self.assertEqual(report["coverage"], 1.)
            self.assertEqual(report["covered"], 12)
            self.assertGreater(report["render_metrics_covered"]["mask_iou"], 0.)
            self.assertLessEqual(report["render_metrics_covered"]["mask_iou"], 1.)
            self.assertFalse(report["training_approved"])
            self.assertEqual(export_tokens(corpus, root / "tokens")["count"], 12)

    def test_repeated_group_rejected_across_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate(root/"a", 10, 9, 64, recipes_only=True, profile="extended")
            generate(root/"b", 10, 9, 96, recipes_only=True, profile="extended")
            generate(root/"c", 10, 10, 64, recipes_only=True, profile="extended")
            with self.assertRaisesRegex(ValueError, "seed group crosses"):
                export_supervised([], root/"bad", {"train": [root/"a"], "validation": [root/"b"], "test": [root/"c"]})
            self.assertFalse((root/"bad").exists())
