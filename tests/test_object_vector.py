from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
import numpy as np
from a7_dataset.batch import recipe_for,generate
from a7_dataset.supervised import condition,export_supervised
from a7_dataset.object_vector import normalize_object,reconstruct_object
from a7_dataset.object_export import export_graphs
from a7_dataset.render import render

class ObjectVectorTests(unittest.TestCase):
    def test_roundtrip_all_variants(self):
        for i in range(12):
            _,recipe=recipe_for(729,i,96,"objects-v2")
            attrs=condition(recipe)["attributes"]
            target=normalize_object(recipe)
            recovered=reconstruct_object(attrs,target)
            self.assertEqual(recovered["sockets"],recipe["sockets"])
            self.assertEqual([p["id"] for p in recovered["parts"]],[p["id"] for p in recipe["parts"]])
            _,a=render(recipe)
            _,b=render(recovered)
            self.assertTrue(np.array_equal(a[...,3],b[...,3]))
            self.assertLessEqual(np.abs(a.astype(int)-b.astype(int)).max(),1)
    def test_invalid_graph(self):
        _,recipe=recipe_for(729,0,96,"objects-v2")
        attrs=condition(recipe)["attributes"]
        target=normalize_object(recipe)
        for field,value in (("parent",2),("role",target["parts"][0]["role"]),("contact",[-1.,-1.])):
            invalid=deepcopy(target)
            invalid["parts"][1][field]=value
            with self.assertRaises(ValueError):
                reconstruct_object(attrs,invalid)
        invalid=deepcopy(target)
        invalid["parts"][1]["values"][0]=1.5
        with self.assertRaises(ValueError):
            reconstruct_object(attrs,invalid)
    def test_export_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            groups={}
            for split,seed in (("train",8101),("validation",8102),("test",8103)):
                p=root/split
                generate(p,12,seed,96,recipes_only=True,profile="objects-v2")
                groups[split]=[p]
            export_supervised([],root/"corpus",groups)
            (root/"corpus"/"test.jsonl").unlink()
            report=export_graphs(root/"corpus",root/"graphs")
            self.assertEqual(report["count"],8)
            with self.assertRaises(ValueError):
                export_graphs(root/"corpus",root/"test-graphs","test")
