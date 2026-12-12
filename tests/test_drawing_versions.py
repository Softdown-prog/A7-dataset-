import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from a7_dataset import drawing_lab, drawing_sessions as ds, panel


class DrawingVersionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"library"
        self.scene={"schema":drawing_lab.SCHEMA,"width":96,"height":96,"layers":[]}

    def save(self, rev, width):
        return ds.write(self.root,{"id":"orc","expected_revision":rev,
                                   "scene":dict(self.scene,width=width)})

    def restore(self, expected, source):
        return ds.restore(self.root,{"id":"orc","expected_revision":expected,
                                     "source_revision":source,"note":"resume from old scene"})

    def test_versions_and_restore_preserve_history(self):
        self.save(0,96)
        self.save(1,128)
        ds.apply_operations(self.root,{"id":"orc","expected_revision":2,"operations":[],"note":"next hands"})
        restored=self.restore(3,1)
        self.assertEqual(restored["revision"],4)
        self.assertEqual(ds.read(self.root,"orc")["scene"]["width"],96)
        self.assertEqual(ds.read_version(self.root,"orc",2)["scene"]["width"],128)
        self.assertEqual(restored["scene_sha256"],ds.read_version(self.root,"orc",1)["scene_sha256"])
        self.assertEqual([v["revision"] for v in ds.versions(self.root,"orc")["versions"]],[4,3,2,1])
        self.assertTrue(ds.summary(self.root,"orc")["resume_note"]["current"])
        self.assertEqual(ds.steps(self.root,"orc")["steps"][-1]["operations"],[{"op":"restore","source_revision":1}])
        with self.assertRaises(ds.RevisionConflict):
            self.restore(3,1)
        self.assertEqual(ds.read(self.root,"orc")["revision"],4)

    def test_legacy_current_is_preserved_not_invented(self):
        self.root.mkdir()
        with sqlite3.connect(ds.db_path(self.root)) as db:
            db.execute("CREATE TABLE drawing_sessions (id TEXT PRIMARY KEY,revision INTEGER NOT NULL,scene TEXT NOT NULL)")
            db.execute("INSERT INTO drawing_sessions VALUES(?,?,?)",("orc",5,json.dumps(self.scene)))
        self.assertEqual(ds.read_version(self.root,"orc",5)["scene"],self.scene)
        with self.assertRaises(ds.SessionMissing):
            ds.read_version(self.root,"orc",4)
        self.save(5,128)
        self.assertEqual(ds.read_version(self.root,"orc",5)["scene"],self.scene)
        self.assertEqual([v["revision"] for v in ds.versions(self.root,"orc")["versions"]],[6,5])

    def test_integrity_and_pagination(self):
        for rev in range(52):
            self.save(rev,96)
        page=ds.versions(self.root,"orc")
        self.assertEqual(len(page["versions"]),50)
        self.assertEqual([v["revision"] for v in ds.versions(self.root,"orc",page["next_before"])["versions"]],[2,1])
        with sqlite3.connect(ds.db_path(self.root)) as db:
            db.execute("UPDATE drawing_versions SET scene_sha256='bad' WHERE id='orc' AND revision=1")
        with self.assertRaises(ValueError):
            self.restore(52,1)
        self.assertEqual(ds.read(self.root,"orc")["revision"],52)

    def test_http_routes(self):
        self.save(0,96)
        self.save(1,128)
        token="local-test-token-1234567890"
        client=panel.create_app(self.root,token).test_client()
        headers={"Authorization":"Bearer "+token}
        base="/api/v1/drawing-lab/"
        path=base+"sessions/orc/versions"
        self.assertEqual(client.get(path).status_code,401)
        self.assertEqual(client.get(path+"/1",headers=headers).json["scene"]["width"],96)
        self.assertEqual(client.get(path+"/99",headers=headers).status_code,404)
        response=client.post(base+"restore",headers=headers,json={"id":"orc","expected_revision":2,"source_revision":1,"note":"resume"})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json["revision"],3)
