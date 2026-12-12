import base64
import copy
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_sessions as ds, drawing_worker as dw, drawing_material as mat, drawing_material_surface as surface


class DrawingMaterialTests(unittest.TestCase):
    def setUp(self):
        self.scene={"schema":dl.SCHEMA,"width":96,"height":96,"layers":[
            {"id":"source","kind":"ellipse","box":[16,16,64,64],"fill":"#887755","opacity":1,"visible":True,"group":"staff"},
            {"id":"top","kind":"rect","box":[42,42,12,12],"fill":"#ff0000","opacity":1,"visible":True}]}
        self.recipe={"schema":mat.SCHEMA,"source":"source","prefix":"grain","family":"wood","seed":42,"count":12,"strength":.8}

    def apply(self,recipe):
        scene=copy.deepcopy(self.scene)
        for op in mat.plan(scene,recipe):
            ds._apply(scene,op)
        return scene

    def test_all_families_deterministic_and_distinct(self):
        hashes=set()
        for family in mat.FAMILIES:
            with self.subTest(family=family):
                recipe={**self.recipe,"family":family}
                scene=self.apply(recipe)
                self.assertEqual(scene,self.apply(recipe))
                self.assertEqual(scene["layers"][0],self.scene["layers"][0])
                self.assertEqual(scene["layers"][-1],self.scene["layers"][-1])
                self.assertEqual(len(scene["layers"]),14)
                self.assertTrue(all(l["group"]=="staff" and l["clips"]==[{"id":"source","mode":"intersect"}] for l in scene["layers"][1:-1]))
                result=dl.preview({"scene":scene})
                hashes.add(result["image"]["sha256"])
                im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
                self.assertEqual(im.getpixel((17,17))[3],0)
                self.assertEqual(im.getpixel((48,48)),(255,0,0,255))
                self.assertIn('ctx.clip("evenodd")',result["typescript"])
        self.assertEqual(len(hashes),len(mat.FAMILIES))
        self.assertNotEqual(self.apply(self.recipe),self.apply({**self.recipe,"seed":43}))

    def test_validation(self):
        for changes in ({"family":"unknown"},{"seed":True},{"count":25},{"strength":0},{"source":"missing"},{"prefix":"x"*46}):
            with self.assertRaises(ValueError):
                mat.plan(self.scene,{**self.recipe,**changes})
        with self.assertRaises(ValueError):
            mat.plan(self.apply(self.recipe),self.recipe)
        self.scene["layers"][0]["opacity"]=.5
        with self.assertRaises(ValueError):
            mat.plan(self.scene,self.recipe)

    def test_worker_retry_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"staff","expected_revision":0,"scene":self.scene})
            payload={"id":"staff","expected_revision":1,"recipe":self.recipe,"note":"review material"}
            dw.enqueue(root,{"id":"material1","kind":"material_pass","payload":payload})
            first=dw.execute(root,"material1","material_pass",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"material1")["status"],"completed")
            self.assertEqual(dw.result(root,"material1")["result"],first)
            self.assertEqual(ds.read(root,"staff")["scene"],self.apply(self.recipe))
            ds.restore(root,{"id":"staff","expected_revision":2,"source_revision":1,"note":"restore"})
            self.assertEqual(ds.read(root,"staff")["scene"],self.scene)


    def v2(self, **changes):
        return {**self.recipe,"schema":mat.SCHEMA_V2,"angle_deg":0,"detail_scale":1,
                "contrast":1,"relief":0,"light":[-1,-1],**changes}

    def test_v2_neutral_keeps_v1_exactly(self):
        self.assertEqual(mat.plan(self.scene,self.v2()),mat.plan(self.scene,self.recipe))
        self.assertEqual(self.apply(self.v2()),self.apply(self.recipe))

    def test_v2_orientation_and_scale(self):
        for family in mat.FAMILIES:
            with self.subTest(family=family):
                neutral=self.apply(self.v2(family=family))
                turned=self.apply(self.v2(family=family,angle_deg=90))
                scaled=self.apply(self.v2(family=family,detail_scale=.5))
                self.assertNotEqual(neutral,turned)
                self.assertNotEqual(neutral,scaled)
                self.assertEqual(turned,self.apply(self.v2(family=family,angle_deg=90)))
                self.assertEqual(neutral["layers"][0],turned["layers"][0])
                self.assertEqual(neutral["layers"][-1],turned["layers"][-1])
                a=neutral["layers"][1]["points"]
                b=scaled["layers"][1]["points"]
                self.assertAlmostEqual(max(p[0] for p in b)-min(p[0] for p in b),
                                       .5*(max(p[0] for p in a)-min(p[0] for p in a)),places=5)

    def test_v2_relief_light_and_clip(self):
        scene=self.apply(self.v2(relief=.8,angle_deg=45,light=[1,0]))
        reverse=self.apply(self.v2(relief=.8,angle_deg=45,light=[-1,0]))
        first=scene["layers"][1]["gradient"]
        other=reverse["layers"][1]["gradient"]
        self.assertEqual(first["start"],other["end"])
        self.assertEqual(first["end"],other["start"])
        self.assertEqual(len(scene["layers"]),14)
        result=dl.preview({"scene":scene})
        im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
        self.assertEqual(im.getpixel((17,17))[3],0)
        self.assertEqual(im.getpixel((48,48)),(255,0,0,255))
        self.assertIn("createLinearGradient",result["typescript"])
        self.assertIn('ctx.clip("evenodd")',result["typescript"])

    def test_v2_limits_and_worker(self):
        for changes in ({"angle_deg":361},{"detail_scale":0},{"contrast":1.1},{"relief":-1},{"light":[0,0]}):
            with self.assertRaises(ValueError):
                mat.plan(self.scene,self.v2(**changes))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"staff","expected_revision":0,"scene":self.scene})
            recipe=self.v2(angle_deg=30,detail_scale=.8,relief=.5)
            payload={"id":"staff","expected_revision":1,"recipe":recipe,"note":"V2 review"}
            dw.enqueue(root,{"id":"material2","kind":"material_pass","payload":payload})
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"material2")["status"],"completed")
            self.assertEqual(ds.read(root,"staff")["scene"],self.apply(recipe))


    def v3(self, **changes):
        return {**self.recipe,"schema":mat.SCHEMA_V3,"axis":[[30,24],[55,40],[56,72]],
                "radii":[9,6],"detail_scale":1,"contrast":1,"relief":.4,"light":[-1,-1],**changes}

    def test_surface_projection_and_taper(self):
        spec=surface.frame([[48,20],[48,40],[48,60]],[12,6])
        self.assertEqual(surface.project(spec,.5,0),[48,20])
        self.assertEqual(surface.project(spec,.5,1),[48,60])
        self.assertEqual(surface.project(spec,0,0),[60,20])
        self.assertEqual(surface.project(spec,1,1),[42,60])
        self.assertLess(abs(surface.project(spec,.9,0)[0]-surface.project(spec,1,0)[0]),
                        abs(surface.project(spec,.5,0)[0]-surface.project(spec,.6,0)[0]))
        curved=surface.frame([[30,24],[55,40],[56,72]],[9,6])
        self.assertNotEqual(surface.project(curved,.5,.5),[43,48])

    def test_v3_all_families_and_render(self):
        for family in mat.FAMILIES:
            with self.subTest(family=family):
                recipe=self.v3(family=family)
                scene=self.apply(recipe)
                self.assertEqual(scene,self.apply(recipe))
                self.assertEqual(scene["layers"][0],self.scene["layers"][0])
                self.assertEqual(scene["layers"][-1],self.scene["layers"][-1])
                self.assertEqual(len(scene["layers"]),14)
                self.assertTrue(all(3<=len(l["points"])<=64 for l in scene["layers"][1:-1]))
                result=dl.preview({"scene":scene})
                im=Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"])))
                self.assertEqual(im.getpixel((17,17))[3],0)
                self.assertEqual(im.getpixel((48,48)),(255,0,0,255))
                self.assertIn("createLinearGradient",result["typescript"])

    def test_v3_invalid_axis_and_worker(self):
        for changes in ({"axis":[[0,0],[10,10]]},{"axis":[[0,0],[0,10],[0,0]]},
                        {"axis":[[10,10],[30,90],[50,10]],"radii":[20,20]},
                        {"radii":[0,6]}):
            with self.assertRaises(ValueError):
                mat.plan(self.scene,self.v3(**changes))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ds.write(root,{"id":"staff","expected_revision":0,"scene":self.scene})
            recipe=self.v3()
            payload={"id":"staff","expected_revision":1,"recipe":recipe,"note":"surface review"}
            dw.enqueue(root,{"id":"material3","kind":"material_pass","payload":payload})
            first=dw.execute(root,"material3","material_pass",payload)
            dw.serve(root,once=True)
            self.assertEqual(dw.status(root,"material3")["status"],"completed")
            self.assertEqual(dw.result(root,"material3")["result"],first)
            self.assertEqual(ds.read(root,"staff")["scene"],self.apply(recipe))
