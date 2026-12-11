import unittest
from a7_dataset import geometry_shards as s
from a7_dataset import geometry_fantasy_staffs as f
from a7_dataset import foundation_geometry as b
from pathlib import Path
import tempfile

class CatalogTests(unittest.TestCase):
    def test_catalog_and_foundation_contract(self):
        c=s.catalog()
        self.assertEqual(len(c["generators"]),18)
        self.assertEqual(sum(len(g["families"]) for g in c["generators"]),186)
        q={"schema":s.SCHEMA,"generator":"foundations","shard_size":2,
           "request":{"schema":b.REQUEST,"train_seeds":[1001],"validation_seeds":[1901],
                      "per_family_per_seed":2}}
        x=s.sample(q,"train","point",1001,0)["row"]
        self.assertEqual(x,{**b.make("point",1001,0),"split":"train"})
        with self.assertRaises(ValueError): s.sample(q,"validation","point",1001,0)
        with self.assertRaises(ValueError): s.sample(q,"train","point",1001,2)
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"out"
            self.assertEqual(s.generate(root,q,20)["created"],20)
            self.assertEqual(s.audit(root,q)["count"],40)

    def test_staff_profiles(self):
        self.assertEqual(len(f.FAMILIES),15)
        for family in f.FAMILIES:
            for j in range(10):
                row=f.make(family,18001,j);q=row["input"]
                self.assertEqual(row,f.make(family,18001,j))
                self.assertEqual(row["target"],f.construct(q["crown_grid"],q["shaft_grid"],q["ornament_grid"]))
                self.assertEqual(len(row["target"]["parts"]),3)
                self.assertEqual(len(row["target"]["contacts"]),2)
                bad=[p[:] for p in q["ornament_grid"]];bad[0][0]=0
                with self.assertRaises(ValueError): f.construct(q["crown_grid"],q["shaft_grid"],bad)
        q={"schema":s.SCHEMA,"generator":"fantasy_staffs","shard_size":2,
           "request":{"schema":f.REQUEST,"train_seeds":[18001],"validation_seeds":[18901],
                      "per_family_per_seed":2}}
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"out";s.generate(root,q,30)
            self.assertEqual(s.audit(root,q)["count"],60)
