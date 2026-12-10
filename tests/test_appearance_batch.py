import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset.appearance_batch import generate,sample
from a7_dataset.anatomy import FAMILIES
from a7_dataset.character_appearance import STYLES
from a7_dataset.batch import digest,json_bytes

class AppearanceTests(unittest.TestCase):
    def test_compatible_contracts_and_raster(self):
        for i in range(15):
            row,maps=sample(729,i,96)
            target=row["target"]
            self.assertEqual(target["appearance"]["schema"],"A7_ANATOMY_APPEARANCE_V1")
            self.assertEqual(target["outfit"]["schema"],"A7_CHARACTER_OUTFIT_V1")
            self.assertEqual(len(target["appearance"]["parts"]),16)
            self.assertEqual(row["split"],FAMILIES[row["input"]["attributes"]["category"]])
            self.assertTrue(np.array_equal(maps["image"][:,:,3]>0,(maps["body_mask"]>0)|(maps["equipment_mask"]>0)))
            self.assertEqual(bool(maps["equipment_mask"].any()),row["input"]["attributes"]["style"]!="traveler")
            self.assertEqual(row["sample_id"],digest(json_bytes(target)))
    def test_batch_hashes_and_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"batch"
            report=generate(out,15,729,96,recipes_only=True)
            self.assertEqual([report["splits"][s]["count"] for s in ("train","validation","test")],[9,3,3])
            for s in ("train","validation","test"):
                raw=(out/(s+".jsonl")).read_bytes()
                self.assertEqual(digest(raw),report["splits"][s]["sha256"])
                rows=[json.loads(line) for line in raw.splitlines()]
                self.assertEqual({r["input"]["attributes"]["style"] for r in rows},set(STYLES))
                self.assertTrue(all(r["split"]==s and not r["assets"] for r in rows))
            self.assertFalse(report["training_approved"])
            with self.assertRaises(FileExistsError):
                generate(out,15,729,96,True)
