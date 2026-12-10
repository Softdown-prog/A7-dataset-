import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch
from a7_dataset import manager,panel
from a7_dataset.appearance_inference import AppearanceModel
from a7_dataset.appearance_vector import features
from a7_dataset.character_appearance import make_sample
from experiments.appearance_pilot import AppearanceModel as TorchModel

class PortableAppearanceTests(unittest.TestCase):
    def test_managed_train_and_numpy_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            manager.generate_dataset(root,"clothes","appearance",count=15,size=96,recipes_only=True)
            test=root/"datasets/clothes/batch/test.jsonl"
            test.unlink()
            r=manager.train_dataset(root,"clothes","m",epochs=2,batch_size=3,threads=1)
            run=root/"runs/m/model"
            m=AppearanceModel(run,r["report_sha256"],r["weights_sha256"])
            t=TorchModel()
            with np.load(run/"weights.npz",allow_pickle=False) as arrays:
                t.load_state_dict({k:torch.from_numpy(arrays[k].copy()) for k in arrays.files})
            t.eval()
            for family in ("balanced","slender","sturdy","compact"):
                for style in ("traveler","guard","mage"):
                    attrs={"kind":"anatomy","category":family,"canvas":96,"view":"front","style":style}
                    with torch.no_grad():
                        v,l=t(torch.from_numpy(features(attrs)).unsqueeze(0))
                    actual=m.forward(attrs)
                    np.testing.assert_allclose(actual[0],v[0].numpy(),rtol=1e-5,atol=2e-6)
                    np.testing.assert_allclose(actual[1],l[0].numpy(),rtol=1e-5,atol=2e-6)
            body,rig,_,_=make_sample("balanced","mage",729,96)
            attrs={**rig["condition"],"style":"mage"}
            pred=m.predict(attrs,rig)
            self.assertEqual(pred["status"],"predicted")
            self.assertFalse(pred["raster_evaluated"])
            result=panel.route(root,"POST","/api/v1/appearance-inference",
                {"body":body,"style":"mage","run":"m","report_sha256":r["report_sha256"],"weights_sha256":r["weights_sha256"]})
            self.assertEqual(result["outfit"],pred["outfit"])
            self.assertIn(result["preview"]["status"],("review_required","rejected"))
            _,other,_,_=make_sample("compact","mage",729,96)
            self.assertEqual(m.predict({**other["condition"],"style":"mage"},other)["status"],"rejected")
            with self.assertRaises(ValueError):
                AppearanceModel(run,"0"*64,r["weights_sha256"])
            self.assertFalse(test.exists())
