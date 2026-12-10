import tempfile
import unittest
from pathlib import Path
from a7_dataset import manager,job_queue,panel

class AppearanceManagerTests(unittest.TestCase):
    def test_queue_and_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(panel.capabilities()["generation_profiles"]["appearance-v1"],"appearance")
            job_queue.enqueue(root,"appearance-job",{"operation":"generate","parameters":
                {"name":"clothes","kind":"appearance","count":15,"size":96,"recipes_only":True}})
            self.assertFalse((root/"datasets").exists())
            r=job_queue.run_next(root)
            self.assertEqual(r["status"],"completed",r)
            _,data,payload=manager.load_dataset(root,"clothes")
            self.assertEqual(data["kind"],"appearance")
            self.assertEqual(data["splits"]["train"]["count"],9)
            self.assertTrue((payload/"test.jsonl").is_file())
            self.assertEqual(manager.catalog(root)["runs"],[])
