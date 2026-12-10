"""Compare the trained CPU network with its portable NumPy executor."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch
from a7_dataset.anatomy_batch import generate
from a7_dataset.anatomy_inference import AnatomyModel
from a7_dataset.anatomy_vector import features,active_mask
from a7_dataset.batch import digest
from experiments.anatomy_pilot import train,build_model

class AnatomyParityTests(unittest.TestCase):
    def test_small_trained_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            generate(root/"batch",10,729,96,recipes_only=True)
            (root/"batch/test.jsonl").unlink()
            run=root/"run"
            report=train(root/"batch",run,epochs=2,batch_size=3,threads=1)
            portable=AnatomyModel(run,digest((run/"report.json").read_bytes()),report["weights_sha256"])
            torch_model=build_model()
            with np.load(run/"weights.npz",allow_pickle=False) as arrays:
                torch_model.load_state_dict({k:torch.from_numpy(arrays[k].copy()) for k in arrays.files})
            torch_model.eval()
            for category in ("balanced","slender","sturdy","compact"):
                for size in (64,96,256):
                    a={"kind":"anatomy","category":category,"canvas":size,"view":"front"}
                    with torch.no_grad():
                        target=torch_model(torch.from_numpy(features(a)).unsqueeze(0))[0].numpy().reshape(16,8)
                    target=np.where(active_mask(),target,0.)
                    np.testing.assert_allclose(portable.forward(a),target,rtol=1e-5,atol=2e-6)
            self.assertFalse((root/"batch/test.jsonl").exists())
