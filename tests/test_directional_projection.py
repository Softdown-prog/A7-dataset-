import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from a7_dataset import directional_projection as p
from a7_dataset.anatomy import generate_recipe,FAMILIES
from a7_dataset.batch import digest,json_bytes
from a7_dataset.directional_batch import DIRECTIONS,inspect_job

class ProjectionTests(unittest.TestCase):
    def test_camera_and_projected_support(self):
        body=generate_recipe("balanced",729,96)
        world=p.world_parts(body)
        self.assertEqual(len(world),16)
        for d in DIRECTIONS:
            cam=p.camera(d)
            np.testing.assert_allclose(cam@cam.T,np.eye(3),atol=1e-12)
            self.assertAlmostEqual(float(np.linalg.det(cam)),1.)
            for part,center,pivot,cov in world:
                q=p.projected_primitive(part,center,pivot,cov,d)
                np.testing.assert_allclose(q["primitive"]["center"],(cam@center)[:2],atol=1e-12)
                self.assertEqual(q["primitive"]["color"],part["primitive"]["color"])
                self.assertEqual(q["primitive"].get("material"),part["primitive"].get("material"))
                a=q["primitive"]["angle"]
                c,s=np.cos(a),np.sin(a)
                basis=np.array([[c,-s],[s,c]])
                expected=(cam@cov@cam.T)[:2,:2]
                actual=(basis*np.array([q["primitive"]["rx"]**2,q["primitive"]["ry"]**2]))@basis.T
                np.testing.assert_allclose(actual,expected,atol=1e-12)
        np.testing.assert_allclose(p.camera("south")[0],-p.camera("north")[0])
        np.testing.assert_allclose(p.camera("east")[0],-p.camera("west")[0])

    def test_real_projection_diagnostics_and_repeatability(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a=p.generate(root/"a",5,729,96,previews=True)
            b=p.generate(root/"b",5,729,96,previews=True)
            self.assertEqual(a,b)
            self.assertEqual(a["attempted"],5)
            self.assertEqual(a["accepted"]+a["rejected"],5)
            self.assertEqual(set(a["attempted_by_family"]),set(FAMILIES))
            for name,key in (("jobs.jsonl","jobs_sha256"),("diagnostics.jsonl","diagnostics_sha256")):
                raw=(root/"a"/name).read_bytes()
                self.assertEqual(digest(raw),a[key])
                self.assertEqual(raw,(root/"b"/name).read_bytes())
            records=[json.loads(line) for line in (root/"a/diagnostics.jsonl").read_bytes().splitlines()]
            self.assertEqual(len(records),5)
            jobs=[json.loads(line) for line in (root/"a/jobs.jsonl").read_bytes().splitlines()]
            self.assertEqual(len(jobs),a["accepted"])
            for job in jobs:
                inspect_job(job)
                self.assertTrue(all(v["outfit"]["equipment"]==[] for v in job["views"].values()))
            for row in records:
                self.assertFalse(row["training_approved"])
                if row["status"]=="review_required":
                    self.assertEqual(set(row["views"]),set(DIRECTIONS))
                    raw=(root/"a"/row["preview"]["path"]).read_bytes()
                    self.assertEqual(digest(raw),row["preview"]["sha256"])
                else:
                    self.assertNotIn("preview",row)
            with self.assertRaises(FileExistsError):
                p.generate(root/"a",5,729)

    def test_failure_never_substitutes_a_view(self):
        original=p.project
        def fail(body,d):
            if d=="east":
                raise ValueError("fixture rejection")
            return original(body,d)
        with patch.object(p,"project",side_effect=fail):
            report,job,sheet=p.propose("balanced",729,96)
        self.assertIsNone(job)
        self.assertIsNone(sheet)
        self.assertEqual(report["views"]["east"]["reason"],"fixture rejection")
        self.assertEqual(report["status"],"rejected")
