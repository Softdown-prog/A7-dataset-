"""Explicit extrusion into the existing native volume engine."""
import copy
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from a7_dataset import foundation_authoring, foundation_extrusion as extrusion
from a7_dataset import geometry_authoring, foundation_geometry
from a7_dataset.volume_engine.volumetric import mesh
from test_foundation_authoring import EXAMPLES


def source(family="rectangle"):
    return {"family":family,
            "program":foundation_authoring.solve({"family":family,"parameters":EXAMPLES[family]})["program"],
            "transform":[1,0,0,1,0,0],"offset":[0,0],"thickness":.2,
            "curve_segments":32 if family in ("circle","ellipse") else None,
            "color":[65,140,210],"camera":{"elevation":35,"span":2,"target":[0,0,0]}}


class FoundationExtrusionTests(unittest.TestCase):
    def test_five_families_closed_mesh_and_determinism(self):
        for family in extrusion.FAMILIES:
            with self.subTest(family=family):
                data=source(family)
                original=copy.deepcopy(data)
                result=extrusion.solve(data)
                self.assertEqual(data,original)
                self.assertEqual(result,extrusion.solve(data))
                metrics=result["metrics"]
                n=metrics["boundary_vertices"]
                self.assertEqual(metrics["vertices"],2*n)
                self.assertEqual(metrics["triangles"],4*n-4)
                self.assertEqual(metrics["vertices"]-metrics["edges"]+metrics["triangles"],2)
                self.assertEqual(len(mesh(result["recipe"])),metrics["triangles"])
                self.assertFalse(result["runtime_promotion"])

    def test_rectangle_dimensions_and_reflection(self):
        data=source()
        data["program"]=foundation_authoring.solve({"family":"rectangle","parameters":
            {"origin":[.2,.3],"width":.5,"height":.4}})["program"]
        data["transform"]=[-2,0,0,.5,1,0]
        data["offset"]=[.1,-.1]
        result=extrusion.solve(data)
        points=result["recipe"]["parts"][0]["points"]
        self.assertAlmostEqual(max(p[0] for p in points)-min(p[0] for p in points),1)
        self.assertAlmostEqual(max(p[2] for p in points)-min(p[2] for p in points),.2)
        self.assertAlmostEqual(result["metrics"]["section_area"],.2)
        self.assertAlmostEqual(result["metrics"]["volume"],.04)
        ys=[p[1] for _,_,face in mesh(result["recipe"]) for p in face]
        self.assertAlmostEqual(min(ys),-.1)
        self.assertAlmostEqual(max(ys),.1)

    def test_circle_approximation_explicit_segments(self):
        data=source("circle")
        data["program"]=foundation_authoring.solve({"family":"circle","parameters":
            {"center":[.5,.5],"radius":.2}})["program"]
        for n in (8,32,128):
            data["curve_segments"]=n
            result=extrusion.solve(data)
            self.assertEqual(result["metrics"]["boundary_vertices"],n)
            self.assertAlmostEqual(result["metrics"]["section_area"],
                                   n*.2**2*math.sin(math.tau/n)/2)
            self.assertTrue(result["metrics"]["curve_approximation"])

    def test_invalid_and_unsupported_inputs_rejected(self):
        valid=source()
        cases=[source("segment"),dict(valid,thickness=0),dict(valid,thickness=True),
               dict(valid,curve_segments=16),dict(source("ellipse"),curve_segments=129),
               dict(valid,transform=[1,0,0,0,0,0]),dict(valid,color=[256,1,2]),
               dict(valid,offset=[2,0]),dict(valid,shape_boolean={}),
               dict(valid,region={}),dict(valid,camera={"elevation":90,"span":2,"target":[0,0,0]})]
        for value in cases:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    extrusion.solve(value)

    def test_authenticated_operation_and_hashes(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-extrusion-test-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            data=source("ellipse")
            body={"schema":geometry_authoring.SCHEMA,"kernel":"foundation_extrusion","source":data}
            url="/api/v1/geometry-operation"
            self.assertEqual(client.post(url,json=body).status_code,401)
            response=client.post(url,json=body,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json,geometry_authoring.execute(body))
            self.assertFalse(response.json["art_approved"])
            self.assertFalse(response.json["training_approved"])
            result=response.json["result"]
            self.assertEqual(result["source_sha256"],foundation_geometry.digest(foundation_geometry.canonical(data)))
            self.assertEqual(result["recipe_sha256"],foundation_geometry.digest(foundation_geometry.canonical(result["recipe"])))
            self.assertFalse(root.exists())
