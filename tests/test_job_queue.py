import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from a7_dataset import job_queue as q

class QueueTests(unittest.TestCase):
    def test_persistence_and_explicit_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            self.assertEqual(q.list_jobs(root),[])
            self.assertFalse(root.exists())
            request={"operation":"generate","parameters":{"name":"a","kind":"anatomy",
                      "size":64,"count":5,"recipes_only":True}}
            q.enqueue(root,"job-a",request)
            q.enqueue(root,"job-b",{**request,"parameters":{**request["parameters"],"name":"b"}})
            self.assertEqual(q.get(root,"job-a")["status"],"queued")
            self.assertFalse((root/"datasets").exists())
            self.assertEqual(q.cancel(root,"job-b")["status"],"cancelled")
            self.assertEqual(q.run_next(root)["status"],"completed")
            self.assertTrue((root/"datasets/a/dataset.json").is_file())
            self.assertFalse((root/"datasets/b").exists())
            self.assertIsNone(q.run_next(root))
            with self.assertRaises(ValueError):
                q.enqueue(root,"job-a",request)
            q.enqueue(root,"bad",request)
            result=q.run_next(root)
            self.assertEqual(result["status"],"failed")
            self.assertIn("FileExistsError",result["error"])
            self.assertTrue((root/"datasets/a/dataset.json").is_file())
    def test_progress_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            request={"operation":"train","parameters":{"dataset":"d","run":"r","epochs":3}}
            q.enqueue(root,"t",request)
            def train(root,**kw):
                kw["progress"]("training",1,3)
                state=q.get(root,"t")
                self.assertEqual((state["phase"],state["done"],state["total"]),("training",1,3))
                with self.assertRaisesRegex(ValueError,"active"):
                    q.recover(root,"t")
                kw["progress"]("training",3,3)
                return {"id":"r","kind":"anatomy"}
            with patch("a7_dataset.job_queue.manager.train_dataset",side_effect=train):
                self.assertEqual(q.run_next(root)["status"],"completed")
            q.enqueue(root,"crash",request)
            with q.connect(root,True) as c:
                c.execute("UPDATE jobs SET status='running' WHERE id='crash'")
            self.assertEqual(q.recover(root,"crash")["status"],"interrupted")
            self.assertIsNone(q.run_next(root))
            with self.assertRaises(ValueError):
                q.cancel(root,"crash")
    def test_reject_untrusted_request_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            for request in ({"operation":"shell","parameters":{}},
                            {"operation":"train","parameters":{"dataset":"d","run":"r","progress":"evil"}}):
                with self.assertRaises(ValueError):
                    q.enqueue(tmp,"bad",request)
