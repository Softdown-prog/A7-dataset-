import tempfile
import unittest
from pathlib import Path
from a7_dataset.batch import recipe_for,generate,replay
from a7_dataset.audit import audit,rows
from a7_dataset.composition import assemble
from a7_dataset.object_vector import normalize_object,reconstruct_object
from a7_dataset.supervised import condition,export_supervised
from a7_dataset.object_export import export_graphs
from a7_dataset.diversity_report import report

class DiverseObjectTests(unittest.TestCase):
    def test_determinism_and_layout(self):
        for seed in (1,729):
            for size in (64,96,256):
                for i in range(12):
                    local,full=recipe_for(seed,i,size,"objects-diverse-v1")
                    self.assertEqual((local,full),recipe_for(seed,i,size,"objects-diverse-v1"))
                    _,small=recipe_for(seed,i+12,size,"objects-diverse-v1")
                    self.assertEqual(full["formula"],small["formula"])
                    self.assertEqual(full["variant"],small["variant"])
                    self.assertEqual(len(full["parts"]),len(small["parts"])+1)
                    for r in (full,small):
                        assemble(r)
                        reconstruct_object(condition(r)["attributes"],normalize_object(r))
    def test_batch_maps_audit_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            batch=root/"batch"
            meta=generate(batch,24,729,96,maps=True,profile="objects-diverse-v1")
            self.assertEqual(meta["splits"],{"train":16,"validation":4,"test":4})
            self.assertFalse(audit([batch])["exact_duplicates_found"])
            stats=report([batch])
            self.assertEqual(stats["total"],24)
            self.assertTrue(all(g["distinct_graphs"]==2 for g in stats["groups"]))
            sample=next(rows(batch))[0]
            replay(batch/"manifest.jsonl",0,root/"replay.png")
            self.assertEqual((root/"replay.png").read_bytes(),(batch/sample["image"]).read_bytes())
            export_supervised([batch],root/"corpus")
            self.assertEqual(export_graphs(root/"corpus",root/"graphs")["count"],16)
    def test_previous_profile_schedule(self):
        from hashlib import sha256
        from a7_dataset.structures import variant_recipe,VARIANTS
        from a7_dataset.geometry import OBJECT_SPLITS
        for i in range(24):
            family=tuple(OBJECT_SPLITS)[i%6]
            seed=int(sha256(f"objects-v2:729:{i}:{family}".encode()).hexdigest()[:16],16)
            self.assertEqual(recipe_for(729,i,96,"objects-v2"),
                             (seed,variant_recipe(family,seed,96,VARIANTS[(i//6)%2])))
