import json
from collections import Counter
from pathlib import Path
import tempfile
import unittest

from a7_dataset import geometry_fantasy_staffs as staff
from a7_dataset import geometry_shards as shards
from a7_dataset import geometry_staff_edits as edits


def plan():
    return {"schema": shards.SCHEMA, "generator": "staff_edits", "shard_size": 2,
            "request": {"schema": edits.REQUEST, "train_seeds": [10],
                        "validation_seeds": [20], "test_seeds": [30],
                        "per_family_per_seed": 3}}


class StaffEditTests(unittest.TestCase):
    def test_each_recipe_replays_with_one_action_or_noop(self):
        for family in edits.FAMILIES:
            rows = [edits.make(family, 2, i) for i in range(6)]
            self.assertEqual(Counter(x["target"]["edit"]["operation"] for x in rows),
                             {"keep": 2, "translate": 2, "resize": 2})
            for i, row in enumerate(rows):
                left = row["input"]["recipe"]
                self.assertEqual(row, edits.make(family, 2, i))
                self.assertEqual(row["provenance"]["base_sample_id"], staff.make(family, 2, i)["sample_id"])
                self.assertEqual(edits.apply_edit(left["ornament_grid"], row["target"]["edit"]),
                                 row["target"]["ornament_grid"])
                sx, sy = left["shaft_grid"][0]
                ex, ey = left["shaft_grid"][2]
                cx, cy, rx, ry = edits.geometry(row["target"]["ornament_grid"])
                self.assertEqual((cx, cy), ((sx+ex)//2, sy+(ey-sy)//3))
                self.assertEqual([rx, ry], row["input"]["goal"]["half_extents_grid"])
                self.assertFalse(row["training_approved"])
                self.assertFalse(row["art_approved"])
                self.assertEqual(row["input"]["question"], edits.QUESTION)
            with self.assertRaises(ValueError):
                edits.apply_edit(rows[0]["input"]["recipe"]["ornament_grid"],
                                 {"part": "crown", "operation": "keep"})

    def test_complete_audit_and_real_resume(self):
        spec = plan()
        blocks = list(shards.descriptors(spec))
        self.assertEqual(len(blocks), 30)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"candidate"
            first = shards.generate(out, spec, 2)
            self.assertEqual(first["created"], 2)
            with self.assertRaises(FileNotFoundError):
                shards.audit(out, spec)
            second = shards.generate(out, spec, 40)
            self.assertEqual((second["created"], second["verified_existing"]), (28, 2))
            self.assertEqual(shards.generate(out, spec, 1)["verified_existing"], 30)
            full = shards.audit(out, spec)
            self.assertEqual(full["counts"],
                             {"train": 33, "validation": 6, "test": 6})
            self.assertEqual(full["integrity_splits_read"], ["train","validation","test"])
            self.assertTrue(full["official_test_accessed"])
            self.assertFalse(full["test_evaluated"])
            for split in ("train","validation","test"):
                check = shards.audit(out, spec, split)
                self.assertEqual(check["integrity_splits_read"], [split])
                self.assertEqual(check["official_test_accessed"], split == "test")
                self.assertFalse(check["test_evaluated"])
            target = next(shards.descriptors(spec, "test"))
            data = out/"shards"/target["id"]/"data.jsonl"
            data.write_bytes(data.read_bytes()+b"{}\n")
            self.assertEqual(shards.audit(out, spec, "train")["count"], 33)
            with self.assertRaises(ValueError):
                shards.audit(out, spec)

    def test_reserved_topologies_and_scale_plan(self):
        spec = plan()
        train = set(edits.shard_families("train"))
        self.assertFalse(train & set(edits.shard_families("validation")))
        self.assertFalse(train & set(edits.shard_families("test")))
        self.assertIsNotNone(shards.sample(spec, "test", "ember", 30, 0))
        with self.assertRaises(ValueError):
            shards.sample(spec, "train", "ember", 10, 0)
        with self.assertRaises(ValueError):
            shards.checked({**spec, "request": {**spec["request"], "test_seeds": [10]}})
        scale = json.loads((Path(__file__).resolve().parents[1]/
                            "workers/plans/staff-edits-100k.json").read_text())
        desc = list(shards.descriptors(scale))
        self.assertEqual(len(desc), 100)
        self.assertEqual(sum(x["stop"]-x["start"] for x in desc), 100000)
        self.assertEqual(len({x["id"] for x in desc}), 100)
