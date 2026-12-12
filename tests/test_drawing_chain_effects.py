import tempfile
import unittest
from pathlib import Path
from a7_dataset import drawing_lab as dl, drawing_chain as chain, drawing_effects as fx, drawing_worker as dw, drawing_sessions as ds, panel

class ChainAndEffectsTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[]}
        self.recipe={"schema":chain.SCHEMA,"prefix":"arm","joints":[[20,20],[40,40],[60,20]],
                     "radii":[8,6,4],"fill":"#88aa66","light":[0,0,1],"ambient":0.3}

    def test_chain(self):
        ops=chain.plan(self.scene,self.recipe)
        self.assertEqual([o["layer"]["id"] for o in ops],["arm_segment_0","arm_segment_1"])
        specs=chain.recipes(self.recipe)
        self.assertEqual(specs[0]["end"],specs[1]["start"])
        self.assertEqual(specs[0]["radii"][1],specs[1]["radii"][0])
        with self.assertRaises(ValueError):
            chain.plan(self.scene,{**self.recipe,"radii":[1]})
        with self.assertRaises(ValueError):
            chain.plan({**self.scene,"layers":[ops[0]["layer"]]},self.recipe)

    def test_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"orc","expected_revision":0,"scene":self.scene})
            job={"id":"chain1","kind":"articulated_chain","payload":{"id":"orc","expected_revision":1,"recipe":self.recipe,"note":"next hands"}}
            dw.enqueue(root,job)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"chain1")["status"],"completed")
            self.assertEqual(len(ds.read(root,"orc")["scene"]["layers"]),2)
            self.assertEqual(dw.execute(root,"chain1",job["kind"],job["payload"])["revision"],2)

    def test_effects_catalog(self):
        cat=fx.catalog()
        self.assertEqual(len(cat["families"]),8)
        slime=next(f for f in cat["families"] if f["id"]=="slime")
        self.assertTrue(slime["executable"])
        self.assertEqual(slime["status"],"experimental_static")
        self.assertEqual(slime["job_kind"],"slime_static")
        self.assertTrue(cat["execution_available"])
        drip=next(f for f in cat["families"] if f["id"]=="drip")
        self.assertTrue(drip["executable"])
        self.assertEqual(drip["status"],"experimental_static")
        self.assertEqual(drip["job_kind"],"drip_static")
        water=next(f for f in cat["families"] if f["id"]=="water")
        self.assertTrue(water["executable"])
        self.assertEqual(water["status"],"experimental_static")
        self.assertEqual(water["job_kind"],"water_static")
        smoke=next(f for f in cat["families"] if f["id"]=="smoke")
        self.assertTrue(smoke["executable"])
        self.assertEqual(smoke["status"],"experimental_static")
        self.assertEqual(smoke["job_kind"],"smoke_static")
        fire=next(f for f in cat["families"] if f["id"]=="fire")
        self.assertTrue(fire["executable"])
        self.assertEqual(fire["status"],"experimental_static")
        self.assertEqual(fire["job_kind"],"fire_static")
        trail=next(f for f in cat["families"] if f["id"]=="sword_trail")
        self.assertTrue(trail["executable"])
        self.assertEqual(trail["status"],"experimental_static")
        self.assertEqual(trail["job_kind"],"sword_trail_static")
        projectile=next(f for f in cat["families"] if f["id"]=="projectile")
        self.assertTrue(projectile["executable"])
        self.assertEqual(projectile["status"],"experimental_static")
        self.assertEqual(projectile["job_kind"],"projectile_static")
        orb=next(f for f in cat["families"] if f["id"]=="orb")
        self.assertTrue(orb["executable"])
        self.assertEqual(orb["job_kind"],"orb_static")
        self.assertTrue(all(f["executable"] and f["status"]=="experimental_static" for f in cat["families"]))
        self.assertTrue(all(not f["animation_available"] and f["review_required"] for f in cat["families"]))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"unused"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            path="/api/v1/drawing-lab/effects/catalog"
            self.assertEqual(client.get(path).status_code,401)
            self.assertEqual(client.get(path,headers={"Authorization":"Bearer "+token}).json,cat)
            with self.assertRaises(ValueError):
                dw.enqueue(root,{"id":"fx1","kind":"slime","payload":{}})
            self.assertFalse(root.exists())
