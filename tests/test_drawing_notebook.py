import tempfile
import unittest
from pathlib import Path
from a7_dataset import drawing_lab, drawing_sessions as ds, panel


class DrawingNotebookTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"library"
        self.scene={"schema":drawing_lab.SCHEMA,"width":96,"height":96,"layers":[]}
        self.layer={"id":"cape","kind":"rect","box":[10,10,20,30],"fill":"#884433","visible":True,"opacity":1}

    def create(self):
        return ds.write(self.root,{"id":"orc","expected_revision":0,"scene":self.scene})

    def apply(self, rev, ops, note="next: hands"):
        return ds.apply_operations(self.root,{"id":"orc","expected_revision":rev,"operations":ops,"note":note})

    def test_resume_and_selective_edit(self):
        self.assertEqual(ds.list_sessions(self.root),{"sessions":[]})
        self.assertFalse(self.root.exists())
        self.create()
        self.apply(1,[{"op":"add","layer":self.layer}])
        receipt=self.apply(2,[{"op":"update","id":"cape","changes":{"fill":"#224466"}}])
        summary=ds.summary(self.root,"orc")
        self.assertEqual(summary["revision"],3)
        self.assertEqual(summary["layers"][0]["id"],"cape")
        self.assertNotIn("box",summary["layers"][0])
        self.assertTrue(summary["resume_note"]["current"])
        self.assertEqual(ds.get_layer(self.root,"orc","cape")["layer"]["box"],[10,10,20,30])
        self.assertEqual(ds.observe(self.root,"orc")["scene_sha256"],receipt["scene_sha256"])
        self.assertEqual(ds.steps(self.root,"orc")["steps"][-1]["operations"][0]["op"],"update")
        self.assertEqual(ds.list_sessions(self.root)["sessions"],[{"id":"orc","revision":3}])

    def test_atomicity_and_stale_revision(self):
        self.create()
        with self.assertRaises(ValueError):
            self.apply(1,[{"op":"add","layer":self.layer},{"op":"remove","id":"missing"}])
        self.assertEqual(ds.read(self.root,"orc")["revision"],1)
        self.assertEqual(ds.read(self.root,"orc")["scene"]["layers"],[])
        self.apply(1,[])
        with self.assertRaises(ds.RevisionConflict):
            self.apply(1,[])
        self.assertEqual(len(ds.steps(self.root,"orc")["steps"]),2)

    def test_http_resume(self):
        self.create()
        token="local-test-token-1234567890"
        client=panel.create_app(self.root,token).test_client()
        headers={"Authorization":"Bearer "+token}
        base="/api/v1/drawing-lab/"
        self.assertEqual(client.get(base+"sessions/orc/summary").status_code,401)
        result=client.post(base+"operations",headers=headers,json={"id":"orc","expected_revision":1,"operations":[{"op":"add","layer":self.layer}],"note":"cape"})
        self.assertEqual(result.status_code,200)
        self.assertEqual(client.get(base+"sessions/orc/layers/cape",headers=headers).json["layer"],self.layer)
        self.assertEqual(client.get(base+"sessions/orc/observe",headers=headers).status_code,200)
        self.assertEqual(client.get(base+"sessions/orc/layers/missing",headers=headers).status_code,404)
