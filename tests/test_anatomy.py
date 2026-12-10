import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
import numpy as np
from PIL import Image
from a7_dataset.anatomy import FAMILIES,PARENTS,generate_recipe,assemble
from a7_dataset.anatomy_batch import generate,recipe_for
from a7_dataset.batch import digest,json_bytes

class AnatomyTests(unittest.TestCase):
    def test_families_and_geometry(self):
        for size in (64,96,256):
            for family in FAMILIES:
                for seed in (1,729):
                    r=generate_recipe(family,seed,size)
                    self.assertEqual(r,generate_recipe(family,seed,size))
                    h,mask,norm,labels,rgba=assemble(r,shaded=True)
                    self.assertEqual(len(r["parts"]),16)
                    self.assertEqual(len(r["joints"]),15)
                    self.assertEqual(set(np.unique(labels)),set(range(17)))
                    self.assertTrue(np.array_equal(mask,rgba[...,3]>0))
                    self.assertTrue(np.all(rgba[~mask]==0))
    def test_invalid_joint_and_hierarchy(self):
        r=generate_recipe("balanced",729,96)
        bad=deepcopy(r)
        bad["joints"][0]["pixel"]=[0,0]
        with self.assertRaises(ValueError):
            assemble(bad)
        bad=deepcopy(r)
        bad["parts"][2]["parent"]="head"
        with self.assertRaises(ValueError):
            assemble(bad)
    def test_batch_split_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"batch"
            meta=generate(root,10,729,96)
            self.assertEqual([meta["splits"][s]["count"] for s in ("train","validation","test")],[6,2,2])
            seen=set()
            for split,info in meta["splits"].items():
                raw=(root/(split+".jsonl")).read_bytes()
                self.assertEqual(digest(raw),info["sha256"])
                for line in raw.splitlines():
                    row=json.loads(line)
                    r=row["target"]["recipe"]
                    self.assertEqual(FAMILIES[r["family"]],split)
                    self.assertEqual(digest(json_bytes(r)),row["sample_id"])
                    self.assertNotIn(row["sample_id"],seen)
                    seen.add(row["sample_id"])
                    self.assertEqual(recipe_for(729,row["provenance"]["index"],96)[1],r)
                    for asset in row["assets"].values():
                        self.assertEqual(digest((root/asset["path"]).read_bytes()),asset["sha256"])
                    with Image.open(root/row["assets"]["parts"]["path"]) as im:
                        self.assertEqual(im.mode,"L")
                        self.assertEqual(set(np.unique(np.array(im))),set(range(17)))
            with self.assertRaises(FileExistsError):
                generate(root,10,729)
