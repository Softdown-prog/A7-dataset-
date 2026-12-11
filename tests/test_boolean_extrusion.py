"""Sampled curved cavities with explicit resolution and native mesh validation."""
import copy
import math
import unittest

from a7_dataset import foundation_authoring, foundation_extrusion as extrusion
from a7_dataset import foundation_extrusion_preview as preview
from a7_dataset.volume_engine.volumetric import mesh, render
from a7_dataset.volume_engine.volume_boolean_prism import boolean_prism
from test_foundation_extrusion import source


def program(family,parameters):
    return foundation_authoring.solve({"family":family,"parameters":parameters})["program"]


def request(op="difference",resolution=32):
    data=source("circle")
    data["program"]=program("circle",{"center":[.5,.5],"radius":.35})
    data["curve_segments"]=None
    data["mesh_resolution"]=resolution
    data["shape_boolean"]={"operation":op,"operand":{"family":"circle",
        "program":program("circle",{"center":[.5,.5],"radius":.18})}}
    return data


class BooleanExtrusionTests(unittest.TestCase):
    def test_ring_closed_topology_and_area(self):
        data=request(resolution=64)
        original=copy.deepcopy(data)
        r=extrusion.solve(data)
        self.assertEqual(data,original)
        m=r["metrics"]
        self.assertEqual(m["vertices"]-m["edges"]+m["triangles"],0)
        self.assertAlmostEqual(m["section_area"],math.pi*(.35**2-.18**2),delta=.02)
        self.assertAlmostEqual(m["volume"],m["section_area"]*data["thickness"])
        self.assertTrue(m["section_approximation"])
        self.assertEqual(m["mesh_resolution"],64)
        self.assertEqual(r["recipe"]["parts"][0]["kind"],"booleanPrism")

    def test_native_mesh_and_through_hole(self):
        data=request()
        data["camera"]["elevation"]=10
        r=extrusion.solve(data)
        recipe=r["recipe"]
        triangles=mesh(recipe)
        image=render(recipe,triangles,"south",96)
        self.assertEqual(image.getpixel((48,48))[3],0)
        self.assertIsNotNone(image.getchannel("A").getbbox())
        self.assertEqual(len(triangles),r["metrics"]["triangles"])

    def test_operations_and_affine_area(self):
        areas={op:extrusion.solve(request(op))["metrics"]["section_area"]
               for op in ("union","intersection","difference","xor")}
        self.assertAlmostEqual(areas["union"],areas["intersection"]+areas["difference"])
        self.assertEqual(areas["difference"],areas["xor"])
        data=request()
        data["transform"]=[-2,0,0,.75,1,0]
        self.assertAlmostEqual(extrusion.solve(data)["metrics"]["section_area"],1.5*areas["difference"])

    def test_invalid_and_empty_region(self):
        data=request()
        for bad in (dict(data,mesh_resolution=256),dict(data,mesh_resolution=True),
                    dict(data,curve_segments=32),dict(data,region={}),dict(data,shape_boolean=None)):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    extrusion.solve(bad)
        data["shape_boolean"]["operand"]["program"]=copy.deepcopy(data["program"])
        with self.assertRaises(ValueError):
            extrusion.solve(data)

    def test_preview_receipt_and_determinism(self):
        data={"source":request(resolution=16),"size":32,"supersample":1}
        original=copy.deepcopy(data)
        r=preview.preview(data)
        self.assertEqual(data,original)
        self.assertEqual(r,preview.preview(original))
        self.assertEqual(len(r["views"]),4)
        self.assertFalse(r["art_approved"])
        self.assertFalse(r["runtime_promotion"])

    def test_reject_mesh_rig_and_budget(self):
        from a7_dataset.volume_engine.volume_validation import validate_recipe
        recipe=extrusion.solve(request(resolution=16))["recipe"]
        recipe["parts"][0]["meshResolution"]=128
        second=copy.deepcopy(recipe["parts"][0])
        second["id"]="second"
        recipe["parts"].append(second)
        with self.assertRaisesRegex(ValueError,"budget"):
            validate_recipe(recipe)


    def test_authenticated_preview_capability_and_replay(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="boolean-extrusion-preview-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            cap=client.get("/api/v1/capabilities",headers=headers).json["geometry_authoring"]["foundation_extrusion"]
            self.assertTrue(cap["supportsSampledShapeBooleans"])
            self.assertEqual(cap["booleanMeshResolutions"],[16,32,64,128])
            data={"source":request(resolution=16),"size":32,"supersample":1}
            url="/api/v1/foundation-extrusion-preview"
            self.assertEqual(client.post(url,json=data).status_code,401)
            res=client.post(url,json=data,headers=headers)
            self.assertEqual(res.status_code,200)
            receipt=res.json
            self.assertEqual(receipt["request"],data)
            self.assertEqual(receipt["extrusion"]["recipe"]["parts"][0]["kind"],"booleanPrism")
            self.assertEqual(receipt["extrusion"]["metrics"]["mesh_resolution"],16)
            self.assertTrue(receipt["extrusion"]["metrics"]["section_approximation"])
            self.assertEqual(client.post(url,json=receipt["request"],headers=headers).json,receipt)
            data["source"]["mesh_resolution"]=17
            self.assertEqual(client.post(url,json=data,headers=headers).status_code,400)
            self.assertFalse(root.exists())
