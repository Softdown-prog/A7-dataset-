import tempfile
import unittest
from pathlib import Path
from a7_dataset.asset_request import execute,validate
from a7_dataset.batch import digest
from copy import deepcopy

def request():
    return {"schema":"A7_ASSET_REQUEST_V1","id":"public-tree","operation":"render",
            "target":"github","visibility":"public_synthetic","source":"original_procedural",
            "input":{"preset":{"profile":"objects-v2","family":"tree","seed":729,"size":96}}}

class AssetRequestTests(unittest.TestCase):
    def test_real_render_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"out"
            r=execute(request(),out,"a"*40)
            self.assertEqual(r["status"],"review_required")
            self.assertFalse(r["trained_weights_used"])
            for name in ("candidate.png","recipe.json","commands.json","mask.png","normal.png","depth.png"):
                self.assertEqual(digest((out/name).read_bytes()),r["assets"][name]["sha256"])
            with self.assertRaises(FileExistsError):
                execute(request(),out,"a"*40)
    def test_reject_scope(self):
        for key,value in (("id","../x"),("operation","train"),("visibility","private"),("target","shell"),("source","external")):
            r=request()
            r[key]=value
            with self.assertRaises(ValueError):
                validate(r)
        r=request()
        r["input"]["path"]="/etc/passwd"
        with self.assertRaises(ValueError):
            validate(r)
        r=request()
        r["input"]["preset"]["family"]="tower"
        with self.assertRaises(ValueError):
            validate(r)
