import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch
from a7_dataset.batch import recipe_for,digest
from a7_dataset.object_inference import ObjectModel as NumpyModel,export_prediction
from a7_dataset.object_vector import contract,features
from a7_dataset.object_model_contract import MODEL_SCHEMA,HIDDEN,decode_heads
from a7_dataset.supervised import condition
from experiments.object_pilot import ObjectModel

class ObjectInferenceTests(unittest.TestCase):
    def test_parity_and_integrity(self):
        torch.manual_seed(729)
        model=ObjectModel().eval()
        _,recipe=recipe_for(729,0,96,"objects-v2")
        attrs=condition(recipe)["attributes"]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            np.savez_compressed(root/"weights.npz",**{k:v.detach().numpy() for k,v in model.state_dict().items()})
            report={"schema":MODEL_SCHEMA,"contract":contract(),"hidden":HIDDEN,
                    "evaluation":"seed_group_in_domain","training_support":[attrs],
                    "weights_sha256":digest((root/"weights.npz").read_bytes())}
            (root/"report.json").write_text(json.dumps(report))
            loaded=NumpyModel(root)
            with torch.no_grad():
                expected={k:v[0].numpy() for k,v in model(torch.from_numpy(features(attrs)).unsqueeze(0)).items()}
            actual=loaded.forward(attrs)
            for k in expected:
                np.testing.assert_allclose(actual[k],expected[k],atol=2e-6,rtol=1e-5)
            result=export_prediction(root,dict(attrs,variant="alternate"),root/"out")
            self.assertEqual(result["status"],"rejected")
            self.assertFalse((root/"out"/"prediction.png").exists())
            with (root/"weights.npz").open("ab") as stream:
                stream.write(b"bad")
            with self.assertRaisesRegex(ValueError,"hash"):
                NumpyModel(root)
