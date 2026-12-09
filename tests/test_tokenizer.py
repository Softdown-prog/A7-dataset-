import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from a7_dataset.batch import generate, recipe_for, digest
from a7_dataset.supervised import export_supervised
from a7_dataset.tokenizer import (pack, unpack, target_tokens, decode_target, padded_batch,
                                  Tokens, VOCAB, IDS, PAD, MAX_TOKENS)
from a7_dataset.token_export import export_tokens
from a7_dataset.render import render

class TokenTests(unittest.TestCase):
    def test_exact_recipe_roundtrip(self):
        self.assertEqual(len(VOCAB), len(set(VOCAB)))
        for profile, count, materials in (("classic", 5, False), ("extended", 50, True),
                                          ("objects", 6, False), ("objects-v2", 12, False)):
            for i in range(count):
                _, recipe = recipe_for(729, i, 96, profile, materials)
                tokens = target_tokens(recipe)
                recovered = decode_target(tokens)
                self.assertEqual(recovered, recipe)
                self.assertEqual(render(recovered)[0], render(recipe)[0])
        value = {"texto": "árvore 🌳", "a": [None, True, False, 96, .12345678901234567]}
        self.assertEqual(unpack(pack(value)), value)

    def test_invalid_streams_and_padding(self):
        a, b = pack([1, .5]), pack("árvore")
        batch = padded_batch([a, b])
        self.assertEqual(batch["ids"].dtype, np.int64)
        self.assertEqual(batch["numbers"].dtype, np.float64)
        self.assertEqual(batch["numeric_mask"].sum(), 2)
        self.assertEqual(batch["attention_mask"].sum(), len(a.ids)+len(b.ids))
        self.assertTrue(np.all(batch["ids"][~batch["attention_mask"]] == PAD))
        with self.assertRaises(ValueError):
            unpack(Tokens(a.ids, [float("nan")] + a.numbers[1:]))
        with self.assertRaises(ValueError):
            unpack(Tokens(a.ids[:-1], a.numbers[:-1]))
        with self.assertRaises(ValueError):
            pack("x" * MAX_TOKENS)
        with self.assertRaises(ValueError):
            pack(2**53+1)
        with self.assertRaises(ValueError):
            unpack(Tokens([IDS["BOS"], IDS["INT"], IDS["EOS"]], [0., 1.5, 0.]))

    def test_export_split_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate(root/"batch", 12, 729, 96, recipes_only=True, profile="objects-v2")
            export_supervised([root/"batch"], root/"corpus")
            (root/"corpus"/"test.jsonl").unlink()
            (root/"corpus"/"validation.jsonl").unlink()
            report = export_tokens(root/"corpus", root/"tokens")
            self.assertEqual(report["count"], 8)
            self.assertFalse(report["training_approved"])
            raw = (root/"tokens"/"tokens.jsonl").read_bytes()
            self.assertEqual(digest(raw), report["tokens_sha256"])
            for line in raw.splitlines():
                row = json.loads(line)
                self.assertEqual(row["split"], "train")
                self.assertNotIn("sample_id", unpack(Tokens(**row["input"])))
                self.assertTrue(decode_target(Tokens(**row["target"])))
            self.assertEqual(export_tokens(root/"corpus", root/"again"), report)
            text = export_tokens(root/"corpus", root/"text", input_mode="text")
            self.assertEqual(text["count"], 8)
            with self.assertRaises(ValueError):
                export_tokens(root/"corpus", root/"test", "test")
            with self.assertRaises(FileExistsError):
                export_tokens(root/"corpus", root/"tokens")
