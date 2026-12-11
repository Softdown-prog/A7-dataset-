import tempfile
import unittest
from pathlib import Path
from workers import pool

def job(id,task="index",params=None):
    return {"id":id,"task":task,"params":params or {}}

class PoolTests(unittest.TestCase):
    def test_parallel_receipts(self):
        spec={"schema":pool.SCHEMA,"jobs":[job("index"),job("foundation","foundations",{
            "schema":"A7_FOUNDATION_REQUEST_V1","train_seeds":[1001],
            "validation_seeds":[9001],"per_family_per_seed":1})]}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"run"
            r=pool.run(spec,out,2)
            self.assertEqual(r["status"],"completed")
            self.assertEqual(r["jobs"]["foundation"]["result"]["count"],20)
            self.assertEqual(pool.status(out,True),r)
            with self.assertRaises(FileExistsError):
                pool.run(spec,out,2)
            (out/"foundation"/"corpus"/"train.jsonl").write_text("tampered")
            with self.assertRaises(ValueError):
                pool.status(out,True)
    def test_allowlist(self):
        for jobs in ([job("../x")],[job("a","shell")],[job("a","train")],
                     [job("a"),job("a")],[job("a","index",{"cmd":"whoami"})]):
            with self.assertRaises(ValueError):
                pool.validate({"schema":pool.SCHEMA,"jobs":jobs})
