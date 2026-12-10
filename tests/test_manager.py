import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from a7_dataset.manager import generate_dataset, catalog, train_dataset, load_dataset

class ManagerTests(unittest.TestCase):
    def test_generate_three_kinds_and_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch("a7_dataset.manager.importlib.import_module") as trainer:
                p=generate_dataset(root,"p","primitive",size=64,train_count=10,
                                   validation_count=10,test_count=10,recipes_only=True)
                o=generate_dataset(root,"o","object",profile="objects-v2",size=64,
                                   train_count=12,validation_count=12,test_count=12,recipes_only=True)
                a=generate_dataset(root,"a","anatomy",size=64,count=5,recipes_only=True)
                trainer.assert_not_called()
            self.assertEqual(p["splits"]["train"]["count"],6)
            self.assertEqual(o["splits"]["train"]["count"],8)
            self.assertEqual(a["splits"]["train"]["count"],3)
            self.assertEqual(len(catalog(root)["datasets"]),3)
            self.assertEqual(catalog(root)["runs"],[])
            for name in ("p","o","a"):
                load_dataset(root,name)
            with self.assertRaises(FileExistsError):
                generate_dataset(root,"a","anatomy",count=5)
            with self.assertRaises(ValueError):
                generate_dataset(root,"../escape","anatomy",count=5)
            with self.assertRaises(ValueError):
                generate_dataset(root,"wrong","object",profile="extended",count=5)
    def test_corruption_before_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            generate_dataset(root,"a","anatomy",size=64,count=5,recipes_only=True)
            with (root/"datasets/a/batch/train.jsonl").open("ab") as f:
                f.write(b"{}\n")
            with patch("a7_dataset.manager.importlib.import_module") as trainer:
                with self.assertRaisesRegex(ValueError,"split hash"):
                    train_dataset(root,"a","run")
                trainer.assert_not_called()
            self.assertEqual(catalog(root)["runs"],[])
