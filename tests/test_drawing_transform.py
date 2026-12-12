import tempfile
import unittest
from pathlib import Path
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_transform as tr

class DrawingTransformTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[
            {"id":"body","kind":"rect","box":[10,10,20,10],"fill":"#778844","opacity":1,"visible":True,"group":"arm",
             "stroke":{"color":"#112233","width":2},"gradient":{"start":[10,10],"end":[30,10],"stops":[{"offset":0,"color":"#ffffff"},{"offset":1,"color":"#000000"}]}},
            {"id":"joint","kind":"ellipse","box":[30,10,10,10],"fill":"#778844","opacity":1,"visible":True,"group":"arm"},
            {"id":"other","kind":"rect","box":[0,0,4,4],"fill":"#ffffff","opacity":1,"visible":True}]}
        self.op={"op":"transform","target":{"group":"arm"},"pivot":[10,10],"translation":[0,0],"rotation_deg":90,"scale":2}

    def test_transform(self):
        other=self.scene["layers"][2].copy()
        tr.apply(self.scene,self.op)
        body,joint,untouched=self.scene["layers"]
        self.assertEqual(body["kind"],"polygon")
        self.assertEqual(body["points"],[[10,10],[10,50],[-10,50],[-10,10]])
        self.assertEqual(body["gradient"]["end"],[10,50])
        self.assertEqual(body["stroke"]["width"],4)
        self.assertEqual(joint["kind"],"bezier")
        self.assertEqual(joint["start"],[0,70])
        self.assertEqual(untouched,other)
        self.assertIn("drawAsset",dl.preview({"scene":self.scene})["typescript"])

    def test_invalid_transform_atomic(self):
        import copy
        before=copy.deepcopy(self.scene)
        with self.assertRaises(ValueError):
            tr.apply(self.scene,{**self.op,"translation":[1024,1024]})
        self.assertEqual(self.scene,before)
        with self.assertRaises(ValueError):
            tr.apply(self.scene,{**self.op,"target":{"ids":["body","body"]}})

    def test_worker_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"orc","expected_revision":0,"scene":self.scene})
            job={"id":"transform1","kind":"apply_operations","payload":{"id":"orc","expected_revision":1,"operations":[self.op],"note":"arm posed"}}
            dw.enqueue(root,job)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"transform1")["status"],"completed")
            self.assertEqual(ds.summary(root,"orc")["layers"][0]["group"],"arm")
            self.assertEqual(ds.read(root,"orc")["scene"]["layers"][0]["kind"],"polygon")
            ds.restore(root,{"id":"orc","expected_revision":2,"source_revision":1,"note":"reset"})
            self.assertEqual(ds.read(root,"orc")["scene"],self.scene)
