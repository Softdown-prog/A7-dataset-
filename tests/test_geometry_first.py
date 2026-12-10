import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from a7_dataset import geometry_first as g
from a7_dataset.batch import digest

class GeometryFirstTests(unittest.TestCase):
    def test_no_rgb_and_split_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            with patch("a7_dataset.render.render",side_effect=AssertionError("RGB forbidden")), \
                 patch("a7_dataset.anatomy.render",side_effect=AssertionError("RGB forbidden")), \
                 patch("a7_dataset.organic_wood.render",side_effect=AssertionError("RGB forbidden")), \
                 patch("a7_dataset.organic_foliage.render",side_effect=AssertionError("RGB forbidden")), \
                 patch("a7_dataset.organic_rock.render",side_effect=AssertionError("RGB forbidden")):
                r=g.build(out,[729,730],[8101],size=96)
                self.assertEqual(r["count"],57)
                self.assertEqual(r["splits"]["train"]["count"],38)
                self.assertEqual(r["splits"]["validation"]["count"],19)
                self.assertEqual(set(p.name for p in out.iterdir()),{"corpus.json","train.jsonl","validation.jsonl"})
                rows={}
                for split in g.SPLITS:
                    raw=(out/(split+".jsonl")).read_bytes()
                    self.assertEqual(digest(raw),r["splits"][split]["sha256"])
                    rows[split]=[json.loads(x) for x in raw.splitlines()]
                    for row in rows[split]:
                        self.assertEqual(g.FAMILIES[row["input"]["profile"]][row["input"]["family"]],"train")
                        self.assertEqual(set(row["input"]),{"profile","family","canvas"})
                        self.assertNotIn('"color"',json.dumps(row["target"]))
                        self.assertNotIn('"light"',json.dumps(row["target"]))
                        self.assertNotIn('"seed"',json.dumps(row["target"]))
                        self.assertFalse(row["training_approved"])
                self.assertFalse({r["sample_id"] for r in rows["train"]}&{r["sample_id"] for r in rows["validation"]})
                self.assertEqual(g.verify(out,"validation")["count"],19)
                (out/"validation.jsonl").unlink()
                self.assertEqual(g.verify(out,"train")["count"],38)
    def test_reject_overlap_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            with self.assertRaises(ValueError):
                g.build(out,[1],[1],profiles=("extended",))
            with self.assertRaises(ValueError):
                g.build(out,[1],[2],profiles=("wood-v1","wood-v2"))
            g.build(out,[1],[2],profiles=("extended",))
            p=out/"train.jsonl";p.write_bytes(p.read_bytes().replace(b'"rx":',b'"changed":',1))
            with self.assertRaises(ValueError):
                g.verify(out,"train")
            with self.assertRaises(ValueError):
                g.verify(out,"test")
    def test_refined_profiles_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            r=g.build(out,[729],[8101],profiles=("wood-v2","foliage-v2"))
            self.assertEqual(r["count"],8)
            self.assertEqual(g.verify(out,"train")["count"],4)
