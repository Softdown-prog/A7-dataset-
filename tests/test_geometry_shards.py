import json
from pathlib import Path
import tempfile
import unittest
from a7_dataset import geometry_inventory_icons as i
from a7_dataset import geometry_shards as s

def spec():
    return {"schema":s.SCHEMA,"generator":"inventory_icons","shard_size":2,
            "request":{"schema":i.REQUEST,"train_seeds":[17001],"validation_seeds":[17901],
                       "per_family_per_seed":3}}

class ShardTests(unittest.TestCase):
    def test_icon_replay(self):
        for family in i.FAMILIES:
            row=i.make(family,17001,0)
            self.assertEqual(row,i.make(family,17001,0))
            self.assertEqual(row["target"],i.construct(row["input"]["vertices_grid"]))
            self.assertGreater(row["target"]["twice_area_grid_squared"],0)
        with self.assertRaises(ValueError):
            i.construct([[0,0],[10,10],[0,10],[10,0]])

    def test_resume_and_audit(self):
        q=spec()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"out"
            self.assertEqual(s.generate(root,q,1)["created"],1)
            with self.assertRaises(OSError): s.audit(root,q)
            self.assertEqual(s.generate(root,q,100)["created"],39)
            self.assertEqual(s.generate(root,q,100)["verified_existing"],40)
            self.assertEqual(s.audit(root,q)["counts"],{"train":30,"validation":30})
            d=next(s.descriptors(q,"validation"))
            p=root/"shards"/d["id"]/"data.jsonl"
            p.write_bytes(b"tampered\n")
            self.assertEqual(s.audit(root,q,"train")["count"],30)
            with self.assertRaises(ValueError): s.audit(root,q)
            with self.assertRaises(ValueError): s.generate(root,q,1)
            with self.assertRaises(ValueError): s.generate(root,{**q,"shard_size":3},1)

    def test_duplicate_index_and_bad_request(self):
        import sqlite3
        from unittest.mock import patch
        q=spec()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"out"
            s.generate(root,q,100)
            # Same descriptor twice: persistent index rejects repeated ID/input.
            d=next(s.descriptors(q))
            ident=s.identity(q)
            with sqlite3.connect(Path(tmp)/"audit.sqlite") as db:
                db.execute("CREATE TABLE identities(sample TEXT PRIMARY KEY,input TEXT UNIQUE)")
                s.verify_one(root,ident,i,d,db)
                with self.assertRaises(ValueError): s.verify_one(root,ident,i,d,db)
        for bad in ({**q,"generator":"os"},{**q,"shard_size":10001},
                    {**q,"request":{**q["request"],"validation_seeds":[17001]}}):
            with self.assertRaises(ValueError): s.checked(bad)

    def test_audit_rejects_extraneous_entries(self):
        q=spec()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"out"
            s.generate(root,q,100)
            extra=root/"shards"/"unexpected"
            extra.mkdir()
            # Complete audit must account for every entry. The isolated
            # split audit intentionally does not inspect unrelated directories.
            with self.assertRaisesRegex(ValueError,"unexpected entries"):
                s.audit(root,q)
            self.assertEqual(s.audit(root,q,"train")["count"],30)
            extra.rmdir()
            d=next(s.descriptors(q,"train"))
            extra=root/"shards"/d["id"]/"extra.jsonl"
            extra.write_text("{}")
            with self.assertRaisesRegex(ValueError,"unexpected shard contents"):
                s.audit(root,q,"train")
            extra.unlink()
            self.assertEqual(s.audit(root,q)["count"],60)
