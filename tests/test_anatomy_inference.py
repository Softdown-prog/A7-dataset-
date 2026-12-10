import tempfile
import unittest
from pathlib import Path
import numpy as np
from a7_dataset.anatomy_inference import AnatomyModel,SHAPES,export_prediction
from a7_dataset.anatomy_vector import contract
from a7_dataset.batch import digest,json_bytes

def fixture(root,weights=None,changes=None):
    root.mkdir()
    weights=weights if weights is not None else {k:np.zeros(s,dtype=np.float32) for k,s in SHAPES.items()}
    np.savez_compressed(root/"weights.npz",**weights)
    w=digest((root/"weights.npz").read_bytes())
    report={"schema":"A7_ANATOMY_MLP_V1","vector_contract":contract(),"hidden":[128,128],
            "evaluation":"held_out_proportion_families","weights_sha256":w,
            "train_families":["balanced","slender","sturdy"],"validation_families":["compact"],
            "source_sha256":{"train":"a"*64,"validation":"b"*64},
            "test_evaluated":False,"raster_evaluated":False,"art_approved":False,"promotion_approved":False}
    report.update(changes or {})
    raw=json_bytes(report)+b"\n"
    (root/"report.json").write_bytes(raw)
    return digest(raw),w

def attrs(category="balanced"):
    return {"kind":"anatomy","category":category,"canvas":96,"view":"front"}

class AnatomyInferenceTests(unittest.TestCase):
    def test_candidate_and_abstention(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            report,weights=fixture(root/"model")
            m=AnatomyModel(root/"model",report,weights)
            result=m.predict(attrs())
            self.assertEqual(result["status"],"predicted")
            self.assertEqual(len(result["rig"]["bones"]),16)
            self.assertEqual(result["values"][0][2:4],[0.,0.])
            self.assertFalse(result["raster_evaluated"])
            self.assertEqual(m.predict(attrs("compact"))["status"],"rejected")
            self.assertEqual(m.predict(attrs("long_limbed"))["family_domain"],"held_out_test_family")
            self.assertEqual(m.predict(attrs("compact"),True)["status"],"predicted")
            out=export_prediction(root/"model",attrs(),root/"out",report,weights)
            self.assertEqual(out["rig_sha256"],digest(json_bytes(out["rig"])))
            self.assertFalse((root/"out"/"prediction.png").exists())
            self.assertEqual(export_prediction(root/"model",attrs("compact"),root/"reject",report,weights)["status"],"rejected")
            self.assertFalse((root/"reject"/"rig.json").exists())
            with self.assertRaises(FileExistsError):
                export_prediction(root/"model",attrs(),root/"out",report,weights)
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            report,weights=fixture(root/"valid")
            with self.assertRaisesRegex(ValueError,"hash mismatch"):
                AnatomyModel(root/"valid","0"*64,weights)
            tensors={k:np.zeros(s,dtype=np.float32) for k,s in SHAPES.items()}
            tensors["0.bias"][0]=np.nan
            r,w=fixture(root/"bad",tensors)
            with self.assertRaisesRegex(ValueError,"weight tensor"):
                AnatomyModel(root/"bad",r,w)
            r,w=fixture(root/"leak",changes={"train_families":["long_limbed"]})
            with self.assertRaisesRegex(ValueError,"family separation"):
                AnatomyModel(root/"leak",r,w)
            r,w=fixture(root/"test",changes={"test_evaluated":True})
            with self.assertRaisesRegex(ValueError,"incompatible"):
                AnatomyModel(root/"test",r,w)
