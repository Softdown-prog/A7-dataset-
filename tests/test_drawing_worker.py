import tempfile
import unittest
from pathlib import Path
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_volume as dv


class DrawingWorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[
            {"id":"armor","kind":"rect","box":[20,20,30,30],"fill":"#998877","opacity":1,"visible":True}]}
        ds.write(self.root,{"id":"orc","expected_revision":0,"scene":self.scene})
        self.job={"id":"volume1","kind":"extrude_layer","payload":{"id":"orc","expected_revision":1,
                  "layer_id":"armor","offset":[6,8],"light":[-1,-1],"prefix":"side","note":"review volume"}}

    def test_queue_and_volume(self):
        self.assertEqual(dw.enqueue(self.root,self.job)["status"],"queued")
        self.assertEqual(ds.read(self.root,"orc")["revision"],1)
        self.assertTrue(dw.serve(self.root,once=True))
        self.assertEqual(dw.status(self.root,"volume1")["status"],"completed")
        result=dw.result(self.root,"volume1")["result"]
        self.assertEqual(result["revision"],2)
        layers=ds.read(self.root,"orc")["scene"]["layers"]
        self.assertEqual(len(layers),3)
        self.assertEqual(layers[-1],self.scene["layers"][0])
        self.assertEqual(dw.enqueue(self.root,self.job)["status"],"completed")
        self.assertFalse(dw.serve(self.root,once=True))

    def test_recover_after_mutation_before_receipt(self):
        dw.enqueue(self.root,self.job)
        with dw.connect(self.root,write=True) as db:
            db.execute("UPDATE jobs SET status='running' WHERE id='volume1'")
        first=dw.execute(self.root,"volume1",self.job["kind"],self.job["payload"])
        dw.serve(self.root,once=True)
        self.assertEqual(dw.result(self.root,"volume1")["result"],first)
        self.assertEqual(ds.read(self.root,"orc")["revision"],2)

    def test_render_pinned_revision(self):
        dw.enqueue(self.root,{"id":"render1","kind":"render_preview","payload":{"id":"orc","revision":1}})
        dw.serve(self.root,once=True)
        result=dw.result(self.root,"render1")["result"]
        self.assertEqual(result["scene"],self.scene)
        self.assertIn("drawAsset",result["typescript"])

    def test_concavity_rejected(self):
        self.scene["layers"][0].pop("box")
        self.scene["layers"][0].update(kind="polygon",points=[[0,0],[20,0],[10,5],[20,20],[0,20]])
        with self.assertRaises(ValueError):
            dv.plan(self.scene,"armor",[6,8],[-1,-1],"side")
